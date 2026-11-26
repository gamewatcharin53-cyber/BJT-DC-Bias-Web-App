"""ngspice adapter สำหรับ Lab 04 — CE Voltage Divider Amplifier (ENG29 2121).

โมดูลนี้เป็น engineering adapter ล้วน ๆ:
- ไม่ import Flask / Jinja / HTML
- สร้าง netlist จากค่าที่ตรวจแล้ว (SI units)
- เรียก ngspice ภายนอกด้วย subprocess.run([...], shell=False, timeout=...)
- อ่านผลจริงจาก log ที่ ngspice เขียน (.op / .ac / .tran)
- คืนข้อมูลพร้อมหน่วย + หลักฐาน (netlist, log, engine info)

ผลทุกตัวมาจากการรันจริง — ไม่มีค่า hard-code และไม่ซ่อน error
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Reference circuit — วงจร CE Voltage Divider อ้างอิง (ไม่ใช่ circuit editor)
# ---------------------------------------------------------------------------

MODEL_NAME = "QCE_NPN"
MODEL_CARD = (
    ".model QCE_NPN NPN(IS=2e-15 BF=100 VAF=100 RB=10 RC=1 RE=0 "
    "CJE=5p CJC=2p TF=0.4n TR=100n)"
)
MODEL_NOTE = (
    "NPN Gummel-Poon ที่กำหนดพารามิเตอร์ใน netlist เอง "
    "(IS=2e-15 A, BF=100, VAF=100 V) — รันซ้ำได้โดยไม่พึ่ง library ของเครื่อง"
)

SI_DEFAULTS = {
    "vcc": 12.0,      # V
    "r1": 100e3,      # Ω
    "r2": 22e3,       # Ω
    "rc": 2.2e3,      # Ω
    "re": 1e3,        # Ω
    "rl": 10e3,       # Ω
    "cin": 10e-6,     # F
    "cout": 10e-6,    # F
    "amp": 10e-3,     # V peak
    "freq": 1e3,      # Hz
}

ANALYSES = ("dc", "ac", "transient")

# (key, label, min, max, unit) — ตรวจหลังแปลงเป็น SI แล้ว
RANGES = {
    "vcc": ("VCC", 1.0, 24.0, "V"),
    "r1": ("R1", 1e3, 1e7, "Ω"),
    "r2": ("R2", 1e3, 1e7, "Ω"),
    "rc": ("RC", 1e2, 1e6, "Ω"),
    "re": ("RE", 1e0, 1e6, "Ω"),
    "rl": ("RL", 1e2, 1e7, "Ω"),
    "cin": ("Cin", 1e-8, 1e-3, "F"),
    "cout": ("Cout", 1e-8, 1e-3, "F"),
    "amp": ("Amplitude", 1e-4, 0.1, "V"),
    "freq": ("Frequency", 10.0, 100e3, "Hz"),
}

RUN_TIMEOUT_SECONDS = 45


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class SpiceError(Exception):
    """Base exception สำหรับ adapter"""


class EngineUnavailable(SpiceError):
    """ไม่พบ ngspice executable"""


class InputError(SpiceError):
    """อินพุตไม่ผ่านการตรวจ — มี .errors เป็น list"""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


class SimulationError(SpiceError):
    """ngspice รันแล้วล้มเหลว / return code ไม่เป็นศูนย์ / log ว่าง"""

    def __init__(self, message, log=""):
        self.log = log
        super().__init__(message)


class ParseError(SpiceError):
    """รันสำเร็จแต่ไม่พบข้อมูลที่คาดใน log"""

    def __init__(self, message, log=""):
        self.log = log
        super().__init__(message)


# ---------------------------------------------------------------------------
# Engine resolution
# ---------------------------------------------------------------------------

def _candidate_paths():
    candidates = []
    env = os.environ.get("NGSPICE_EXE")
    if env:
        candidates.append(Path(env))
    found = shutil.which("ngspice")
    if found:
        candidates.append(Path(found))
    # ติดตั้งแบบ portable บนเครื่องนี้ (บันทึกไว้ใน README ด้วย)
    for raw in (
        "%LOCALAPPDATA%\\ngspice-41\\Fusion360-Update\\ngspice\\bin\\ngspice.exe",
        "%LOCALAPPDATA%\\ngspice-47_64\\Spice64\\bin\\ngspice.exe",
        "C:\\Program Files\\ngspice\\bin\\ngspice.exe",
        "/usr/local/bin/ngspice",
        "/usr/bin/ngspice",
    ):
        candidates.append(Path(os.path.expandvars(raw)))
    return candidates


def resolve_ngspice():
    """คืน path ของ ngspice executable หรือ raise EngineUnavailable"""
    for path in _candidate_paths():
        if path.is_file():
            return str(path)
    raise EngineUnavailable(
        "ไม่พบ ngspice — ติดตั้งแล้วเพิ่มใน PATH หรือตั้ง NGSPICE_EXE "
        "ให้ชี้ไปที่ ngspice.exe (ดู README.md)"
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_inputs(values, analysis):
    """ตรวจค่าก่อนสร้าง netlist — คืน normalized SI dict หรือ raise InputError"""
    errors = []
    if analysis not in ANALYSES:
        raise InputError([f"ไม่รู้จัก analysis mode: {analysis}"])

    clean = {}
    for key, (label, low, high, unit) in RANGES.items():
        raw = values.get(key)
        try:
            number = float(raw)
        except (TypeError, ValueError):
            errors.append(f"{label} ต้องเป็นตัวเลข")
            continue
        if not math.isfinite(number):
            errors.append(f"{label} ต้องเป็นตัวเลขที่จำกัด")
            continue
        if not (low <= number <= high):
            errors.append(
                f"{label} ต้องอยู่ในช่วง {low:g}–{high:g} {unit} "
                f"({key})"
            )
            continue
        clean[key] = number

    if errors:
        raise InputError(errors)
    return clean


# ---------------------------------------------------------------------------
# Netlist
# ---------------------------------------------------------------------------

def _num(value):
    """รูปแบบตัวเลขที่ SPICE อ่านได้เสมอ (เช่น 1e5, 2.2e3, 1e-05)"""
    return f"{value:.10g}"


def build_netlist(values, analysis):
    """สร้าง netlist ของ CE voltage-divider อ้างอิงสำหรับ analysis ที่เลือก"""
    if analysis not in ANALYSES:
        raise InputError([f"ไม่รู้จัก analysis mode: {analysis}"])

    lines = [
        f"* ENG29 2121 Lab04 CE voltage-divider reference - {analysis}",
        f"VCC vcc 0 {_num(values['vcc'])}",
        f"R1 vcc b {_num(values['r1'])}",
        f"R2 b 0 {_num(values['r2'])}",
        f"RC vcc c {_num(values['rc'])}",
        f"RE e 0 {_num(values['re'])}",
        "Q1 c b e QCE_NPN",
        f"CIN in b {_num(values['cin'])}",
        f"COUT c out {_num(values['cout'])}",
        f"RL out 0 {_num(values['rl'])}",
        f"VSIG in 0 DC 0 AC 1 SIN(0 {_num(values['amp'])} {_num(values['freq'])})",
        MODEL_CARD,
    ]

    if analysis == "dc":
        lines += [".op"]
    elif analysis == "ac":
        lines += [
            ".ac dec 20 1 10Meg",
            ".print ac vdb(out) vp(out)",
            ".print ac vdb(in) vp(in)",
        ]
    else:  # transient — แสดง 5 รอบของสัญญาณ
        t_stop = 5.0 / values["freq"]
        t_step = t_stop / 200.0
        lines += [
            f".tran {_num(t_step)} {_num(t_stop)} 0 {_num(t_step)}",
            ".print tran v(in) v(out)",
        ]

    lines.append(".end")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _parse_tables(log):
    """อ่านตารางจาก .print ของ ngspice (อาจมีหลายตาราง/ซ้ำ header)"""
    tables = []
    lines = log.splitlines()
    i = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("Index"):
            i += 1
            continue
        columns = re.findall(r"\S+", lines[i])
        rows = []
        j = i + 1
        while j < len(lines):
            line = lines[j]
            if line.lstrip().startswith("Index"):
                break
            parts = line.split()
            if not parts:
                j += 1
                continue
            if re.fullmatch(r"-{3,}", parts[0]):
                j += 1
                continue
            if not re.fullmatch(r"\d+", parts[0]):
                break
            if len(parts) != len(columns):
                j += 1
                continue
            try:
                values = [float(part) for part in parts]
            except ValueError:
                j += 1
                continue
            rows.append(dict(zip(columns, values)))
            j += 1
        tables.append({"columns": columns, "rows": rows})
        i = j
    return tables


def _bjt_block(log):
    match = re.search(r"device\s+q1\b(.*?)(?=\n\s*\n|\Z)", log, re.I | re.S)
    if not match:
        raise ParseError("ไม่พบข้อมูล device q1 ใน ngspice log")
    return match.group(1)


def _block_param(block, name):
    match = re.search(r"\b" + re.escape(name) + r"\s+(" + _NUMBER + r")", block)
    if not match:
        raise ParseError(f"ไม่พบพารามิเตอร์ {name} ของ Q1 ใน ngspice log")
    return float(match.group(1))


def parse_dc(log):
    """แปผล .op — node voltages + BJT currents จาก log จริง"""
    nodes = {}
    for line in log.splitlines():
        match = re.match(r"^\s*([A-Za-z_][\w#]*)\s+(" + _NUMBER + r")\s*$", line)
        if match:
            nodes[match.group(1)] = float(match.group(2))

    for node in ("b", "e", "c"):
        if node not in nodes:
            raise ParseError(f"ไม่พบแรงดันโหนด {node} ใน ngspice log")

    block = _bjt_block(log)
    vb, ve, vc = nodes["b"], nodes["e"], nodes["c"]
    return {
        "vb": vb,
        "ve": ve,
        "vc": vc,
        "vce": vc - ve,
        "ic": _block_param(block, "ic"),
        "ib": _block_param(block, "ib"),
        "vbe": _block_param(block, "vbe"),
    }


def _find_cutoff(points):
    """หา -3 dB relative to midband gain; คืน None เมื่ออยู่นอก sweep"""
    if len(points) < 3:
        return {"low_hz": None, "high_hz": None,
                "note": "not determined in sweep range (points < 3)"}

    freqs = [p["frequency_hz"] for p in points]
    gains = [p["gain"] for p in points]
    peak_i = max(range(len(gains)), key=lambda i: gains[i])
    threshold = gains[peak_i] / math.sqrt(2.0)

    low = None
    for i in range(peak_i - 1, -1, -1):
        if gains[i] < threshold <= gains[i + 1]:
            frac = (threshold - gains[i]) / (gains[i + 1] - gains[i])
            logf = math.log10(freqs[i]) + frac * (math.log10(freqs[i + 1]) - math.log10(freqs[i]))
            low = 10 ** logf
            break

    high = None
    for i in range(peak_i, len(gains) - 1):
        if gains[i] >= threshold > gains[i + 1]:
            frac = (gains[i] - threshold) / (gains[i] - gains[i + 1])
            logf = math.log10(freqs[i]) + frac * (math.log10(freqs[i + 1]) - math.log10(freqs[i]))
            high = 10 ** logf
            break

    missing = []
    if low is None:
        missing.append("fL")
    if high is None:
        missing.append("fH")
    note = (
        "not determined in sweep range: " + ", ".join(missing)
        if missing else "determined at -3 dB relative to midband"
    )
    return {
        "low_hz": low,
        "high_hz": high,
        "midband_gain": gains[peak_i],
        "threshold_gain": threshold,
        "note": note,
    }


def parse_ac(log):
    """แปลงผล .ac เป็น frequency / gain / phase (Vin = node 'in' ก่อน Cin)"""
    tables = _parse_tables(log)
    out_rows = []
    in_rows = []
    for table in tables:
        cols = set(table["columns"])
        if {"vdb(out)", "vp(out)"}.issubset(cols):
            out_rows.extend(table["rows"])
        if {"vdb(in)", "vp(in)"}.issubset(cols):
            in_rows.extend(table["rows"])

    if not out_rows or not in_rows:
        raise ParseError("ไม่พบตาราง vdb/vp ของ out และ in ใน ngspice log")

    in_by_freq = {round(row["frequency"], 9): row for row in in_rows}
    points = []
    for row in out_rows:
        ref = in_by_freq.get(round(row["frequency"], 9))
        if ref is None:
            continue
        gain_db = row["vdb(out)"] - ref["vdb(in)"]
        # ngspice .print ac vp() outputs radians in batch mode;
        # at midband the CE stage shows vp(out) ≈ -3.14 (≈ -180°).
        phase = math.degrees(row["vp(out)"] - ref["vp(in)"])
        phase = ((phase + 180.0) % 360.0) - 180.0
        points.append({
            "frequency_hz": row["frequency"],
            "gain_db": gain_db,
            "gain": 10 ** (gain_db / 20.0),
            "phase_deg": phase,
        })

    if not points:
        raise ParseError("ตาราง AC ไม่มีจุดข้อมูลที่จับคู่ได้")
    return {"points": points, "cutoff": _find_cutoff(points)}


def parse_transient(log):
    """แปลงผล .tran เป็น time / vin / vout + amplitude + ทิศทางเฟส"""
    tables = _parse_tables(log)
    by_index = {}
    needed = {"Index", "time", "v(in)", "v(out)"}
    for table in tables:
        if not needed.issubset(set(table["columns"])):
            continue
        for row in table["rows"]:
            by_index[int(row["Index"])] = row

    points = [
        {
            "time_s": by_index[idx]["time"],
            "vin_v": by_index[idx]["v(in)"],
            "vout_v": by_index[idx]["v(out)"],
        }
        for idx in sorted(by_index)
    ]
    if len(points) < 10:
        raise ParseError("ตาราง Transient มีข้อมูลน้อยเกินไป")

    steady = points[int(len(points) * 0.4):]
    vin = [p["vin_v"] for p in steady]
    vout = [p["vout_v"] for p in steady]
    vin_peak = (max(vin) - min(vin)) / 2.0
    vout_peak = (max(vout) - min(vout)) / 2.0
    correlation = sum(a * b for a, b in zip(vin, vout))

    return {
        "points": points,
        "vin_peak_v": vin_peak,
        "vout_peak_v": vout_peak,
        "measured_gain": (vout_peak / vin_peak) if vin_peak > 0 else None,
        "phase_relation": (
            "inverted (~180°) — สัญญาณกลับเฟสตาม Common-Emitter"
            if correlation < 0 else
            "in-phase (~0°) — ไม่ตรงตามข้อสมมติ CE ที่ใช้ตรวจสอบ"
        ),
        "time_window_s": (points[0]["time_s"], points[-1]["time_s"]),
    }


PARSERS = {
    "dc": parse_dc,
    "ac": parse_ac,
    "transient": parse_transient,
}

EXPECTED_MARKERS = {
    "dc": ("Node", "Voltage", "device                    q1"),
    "ac": ("Index   frequency", "vdb(out)", "vdb(in)"),
    "transient": ("Index   time", "v(in)", "v(out)"),
}


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_simulation(values, analysis):
    """รัน ngspice จริงและคืนผลพร้อมหลักฐาน

    Returns dict: status, analysis, data, engine, netlist, log_excerpt, warnings
    Raises SpiceError subclass เมื่อใดก็ตามที่ไม่ได้ผลจริง
    """
    clean = validate_inputs(values, analysis)
    executable = resolve_ngspice()
    netlist = build_netlist(clean, analysis)

    with tempfile.TemporaryDirectory(prefix="lab04_ngspice_") as workdir:
        circuit_path = Path(workdir) / "circuit.cir"
        log_path = Path(workdir) / "run.log"
        circuit_path.write_text(netlist, encoding="utf-8")

        command = [executable, "-b", "-o", str(log_path), str(circuit_path)]
        try:
            completed = subprocess.run(
                command,
                cwd=workdir,
                capture_output=True,
                timeout=RUN_TIMEOUT_SECONDS,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SimulationError(
                f"ngspice timeout หลัง {RUN_TIMEOUT_SECONDS} วินาที"
            ) from exc
        except OSError as exc:
            raise SimulationError(f"เรียก ngspice ไม่ได้: {exc}") from exc

        log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""

        if completed.returncode != 0:
            tail = "\n".join(log.splitlines()[-25:])
            raise SimulationError(
                f"ngspice return code = {completed.returncode}\n{tail}", log=log
            )
        if not log.strip():
            raise SimulationError("ngspice log ว่าง — ไม่มีผลให้แสดง", log=log)

        for marker in EXPECTED_MARKERS[analysis]:
            if marker not in log:
                raise ParseError(
                    f"ไม่พบตัวบ่งชี้ '{marker}' ใน log — analysis อาจไม่ได้รันจริง"
                )

        try:
            data = PARSERS[analysis](log)
        except ParseError as exc:
            exc.log = log
            raise

    stdout_text = completed.stdout
    if isinstance(stdout_text, bytes):
        stdout_text = stdout_text.decode("utf-8", errors="replace")
    version_match = re.search(
        r"ngspice-(\d+(?:\.\d+)?)", (stdout_text or "") + "\n" + log
    )
    engine = {
        "name": "ngspice",
        "version": version_match.group(1) if version_match else "unknown",
        "executable": os.path.basename(executable),
        "model": MODEL_NAME,
        "model_note": MODEL_NOTE,
        "directive": {
            "dc": ".op",
            "ac": ".ac dec 20 1 10Meg",
            "transient": ".tran (5 cycles, 200 steps/cycle)",
        }[analysis],
        "vin_reference": (
            "node 'in' (ก่อน Cin) — AC amplitude = 1 V, phase = 0° "
            "(.print ac vp() เป็น radian จึงแปลงเป็น degree ตอน parse)"
        ),
    }

    return {
        "status": "success",
        "analysis": analysis,
        "data": data,
        "engine": engine,
        "netlist": netlist,
        "log": log,
        "log_excerpt": log[:5000],
    }
