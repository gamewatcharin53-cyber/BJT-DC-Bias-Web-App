"""Flask application — BJT Bias + CE Amplifier Simulator (Lab 03–04, ENG29 2121).

app.py รับ HTTP request แปลงหน่วย (kΩ → Ω, µF → F, mV → V, kHz → Hz)
แล้ว dispatch ไป dc_bias (analytical) หรือ spice_engine (ngspice จริง)
ตามโหมดที่เลือก — engineering modules ไม่รู้จัก HTML/HTTP
"""

from flask import Flask, render_template, request

import math

import charts
import spice_engine
from dc_bias import solve_dc_bias, solve_emitter_bias, solve_fixed_bias

app = Flask(__name__)

# (name, label, unit, placeholder) — ฟอร์มรับตัวต้านทานเป็น kΩ
FIELDS = [
    ("vcc", "VCC (Supply Voltage)", "V", "12"),
    ("r1", "R1 (Upper Bias)", "kΩ", "100"),
    ("r2", "R2 (Lower Bias)", "kΩ", "22"),
    ("rc", "RC (Collector)", "kΩ", "2.2"),
    ("re", "RE (Emitter)", "kΩ", "1"),
    ("beta", "β (Current Gain)", "—", "100"),
    ("vbe", "VBE (Base-Emitter)", "V", "0.70"),
]

RB_FIELD = ("rb", "RB (Base Bias)", "kΩ", "1000")
FIELD_LOOKUP = {field[0]: field for field in FIELDS + [RB_FIELD]}

MODE_LABELS = {
    "divider": "Voltage Divider Bias",
    "fixed": "Fixed Bias",
    "emitter": "Emitter Bias (single supply)",
    "spice": "CE Amplifier Simulator (ngspice) — Lab 04",
}

MODE_FIELDS = {
    "divider": ["vcc", "r1", "r2", "rc", "re", "beta", "vbe"],
    "fixed": ["vcc", "rb", "rc", "beta", "vbe"],
    "emitter": ["vcc", "rb", "rc", "re", "beta", "vbe"],
}

SOLVERS = {
    "divider": solve_dc_bias,
    "fixed": solve_fixed_bias,
    "emitter": solve_emitter_bias,
}

KOHM_FIELDS = {"r1", "r2", "rc", "re", "rb"}

# Lab 04 — ฟอร์มวงจร CE Voltage Divider อ้างอิง (หน่วยตามที่ผู้ใช้เห็น)
SIM_FIELDS = [
    ("vcc", "VCC (Supply)", "V", "12"),
    ("r1", "R1 (Upper Bias)", "kΩ", "100"),
    ("r2", "R2 (Lower Bias)", "kΩ", "22"),
    ("rc", "RC (Collector)", "kΩ", "2.2"),
    ("re", "RE (Emitter)", "kΩ", "1"),
    ("rl", "RL (Load)", "kΩ", "10"),
    ("cin", "Cin (Input Coupling)", "µF", "10"),
    ("cout", "Cout (Output Coupling)", "µF", "10"),
    ("amp", "Source Amplitude (peak)", "mV", "10"),
    ("freq", "Source Frequency", "kHz", "1"),
]
SIM_CONVERSIONS = {
    "r1": 1e3, "r2": 1e3, "rc": 1e3, "re": 1e3, "rl": 1e3,
    "cin": 1e-6, "cout": 1e-6,
    "amp": 1e-3, "freq": 1e3,
}
SIM_DEFAULTS = {name: placeholder for name, _l, _u, placeholder in SIM_FIELDS}
ANALYSIS_LABELS = {
    "dc": "DC · .op",
    "ac": "AC · .ac",
    "transient": "Transient · .tran",
}


def fields_for(mode):
    """คืน metadata ฟิลด์ (name, label, unit, placeholder) ตามลำดับของโหมด"""
    if mode == "spice":
        return SIM_FIELDS
    return [FIELD_LOOKUP[name] for name in MODE_FIELDS[mode]]


def parse_form(form, mode):
    """แปลงค่าจากฟอร์มเป็น float พร้อมหน่วย SI (ตัวต้านทาน kΩ → Ω)

    ตรวจเฉพาะฟิลด์ที่โหมดนั้นใช้
    Returns (values dict สำหรับส่งเข้า solver, errors list)
    """
    values = {}
    errors = []
    for name, label, _unit, _placeholder in fields_for(mode):
        raw = (form.get(name) or "").strip()
        if not raw:
            errors.append(f"{label.split(' ')[0]} ต้องกรอกเป็นตัวเลข")
            continue
        try:
            value = float(raw)
        except ValueError:
            errors.append(f"{label.split(' ')[0]} ต้องกรอกเป็นตัวเลข")
            continue
        if name in KOHM_FIELDS:
            value *= 1000.0
        # ตรวจหลังแปลงหน่วย — 2e305 kΩ × 1000 → inf (finite ก่อนคูณ)
        if not math.isfinite(value):
            errors.append(f"{label.split(' ')[0]} ต้องกรอกเป็นตัวเลข")
            continue
        values[name] = value
    return values, errors


def build_rows(results):
    """สร้างแถวผลลัพธ์ [{label, value}] พร้อมหน่วย — VTH/RTH เฉพาะ Divider"""
    rows = [
        ("VB (Base Voltage)", "%.3f V" % results["v_b"]),
        ("VE (Emitter Voltage)", "%.3f V" % results["v_e"]),
        ("VC (Collector Voltage)", "%.3f V" % results["v_c"]),
        ("VCE (Collector-Emitter)", "%.3f V" % results["v_ce"]),
        ("IC (Collector Current)", "%.3f mA" % (results["ic"] * 1e3)),
        ("IB (Base Current)", "%.3f µA" % (results["ib"] * 1e6)),
        ("IE (Emitter Current)", "%.3f mA" % (results["ie"] * 1e3)),
    ]
    if "v_th" in results:
        rows.append(("VTH (Thevenin Voltage)", "%.3f V" % results["v_th"]))
        rows.append(("RTH (Thevenin Resistance)", "%.3f kΩ" % (results["r_th"] / 1e3)))
    return rows


def _typed_number(form, name, positive=False):
    """คืนสตริงตัวเลขตามที่ผู้ใช้พิมพ์ ถ้าผ่านเงื่อนไข — None ถ้าว่าง/ขยะ/non-finite/ติดลบ(ถ้าบังคับ)"""
    raw = (form.get(name) or "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    if name in KOHM_FIELDS:
        value *= 1000.0
    if not math.isfinite(value):
        return None
    if positive and value <= 0:
        return None
    return raw


def build_circuit_labels(form, results):
    """สร้าง label ค่าบนแผนผังวงจร — input ตามที่พิมพ์ + แรงดันโหนดเมื่อคำนวณแล้ว"""
    circuit = {}
    vcc = _typed_number(form, "vcc", positive=True)
    circuit["vcc"] = "%s V" % vcc if vcc is not None else None
    for name in ("r1", "r2", "rc", "re"):
        raw = _typed_number(form, name, positive=True)
        circuit[name] = "%s kΩ" % raw if raw is not None else None
    beta = _typed_number(form, "beta", positive=True)
    vbe = _typed_number(form, "vbe")
    circuit["npn"] = "NPN (β = %s)" % beta if beta is not None else "NPN"
    circuit["vbe_note"] = "VBE = %s V" % vbe if vbe is not None else None
    if results is not None:
        circuit["v_b"] = "VB = %.3f V" % results["v_b"]
        circuit["v_e"] = "VE = %.3f V" % results["v_e"]
        circuit["v_c"] = "VC = %.3f V" % results["v_c"]
    else:
        circuit["v_b"] = circuit["v_e"] = circuit["v_c"] = None
    return circuit


def _form_context(fields, form=None):
    """context ร่วมสำหรับ index.html — คีย์ตรงกับฟิลด์ของโหมดที่เลือก"""
    if form is None:
        return {name: "" for name, _l, _u, _p in fields}
    return {name: form.get(name, "") for name, _l, _u, _p in fields}


# ---------------------------------------------------------------------------
# Lab 04 — unit conversion / simulation context (app.py เป็นชั้นแปลงหน่วย)
# ---------------------------------------------------------------------------

def parse_sim_form(form):
    """แปลงฟอร์ม CE เป็นหน่วย SI (Ω, F, V, Hz) สำหรับ spice_engine"""
    values = {}
    errors = []
    for name, label, _unit, _placeholder in SIM_FIELDS:
        raw = (form.get(name) or "").strip()
        if not raw:
            errors.append(f"{name.upper()} ต้องกรอกเป็นตัวเลข")
            continue
        try:
            number = float(raw)
        except ValueError:
            errors.append(f"{name.upper()} ต้องกรอกเป็นตัวเลข")
            continue
        number *= SIM_CONVERSIONS.get(name, 1.0)
        if not math.isfinite(number):
            errors.append(f"{name.upper()} ต้องกรอกเป็นตัวเลข")
            continue
        values[name] = number
    return values, errors


def sim_form_context(form=None):
    """ค่าในฟอร์ม CE — ใช้ default ตอน GET /?mode=spice"""
    return {
        name: (form.get(name, "") if form is not None else default)
        for name, _label, _unit, default in SIM_FIELDS
    }


def build_sim_circuit_labels(form):
    """ป้ายค่าบนวงจรอ้างอิง — แสดงเฉพาะค่าที่กรอกถูกต้อง"""
    circuit = {name: None for name in
               ("vcc", "r1", "r2", "rc", "re", "rl", "cin", "cout",
                "v_b", "v_e", "v_c", "vbe_note")}
    for name, unit, factor in (
        ("vcc", "V", 1.0),
        ("r1", "kΩ", 1.0), ("r2", "kΩ", 1.0), ("rc", "kΩ", 1.0),
        ("re", "kΩ", 1.0), ("rl", "kΩ", 1.0),
        ("cin", "µF", 1.0), ("cout", "µF", 1.0),
    ):
        raw = (form.get(name) or "").strip()
        try:
            value = float(raw) * factor
        except ValueError:
            continue
        if math.isfinite(value) and value > 0:
            circuit[name] = f"{raw} {unit}"
    circuit["npn"] = "NPN · QCE_NPN (model ใน netlist)"
    return circuit


def _format_hz(value):
    if value >= 1e6:
        return f"{value / 1e6:.3g} MHz"
    if value >= 1e3:
        return f"{value / 1e3:.3g} kHz"
    return f"{value:.3g} Hz"


def build_spice_dc_rows(data):
    return [
        ("VB (Base Voltage)", "%.4f V" % data["vb"]),
        ("VE (Emitter Voltage)", "%.4f V" % data["ve"]),
        ("VC (Collector Voltage)", "%.4f V" % data["vc"]),
        ("VCE (Collector-Emitter)", "%.4f V" % data["vce"]),
        ("IC (Collector Current)", "%.4f mA" % (data["ic"] * 1e3)),
        ("IB (Base Current)", "%.4f µA" % (data["ib"] * 1e6)),
        ("VBE (Base-Emitter)", "%.4f V" % data["vbe"]),
    ]


def build_analytical_rows(values):
    """ผล dc_bias.py แยกต่างหากจาก SPICE — สมมติฐาน β/VBE คงที่"""
    out = solve_dc_bias(
        values["vcc"], values["r1"], values["r2"], values["rc"],
        values["re"], 100.0, 0.7,
    )
    if out["results"] is None:
        return [], out["errors"] + out["warnings"]
    result = out["results"]
    return [
        ("VB (Base Voltage)", "%.4f V" % result["v_b"]),
        ("VE (Emitter Voltage)", "%.4f V" % result["v_e"]),
        ("VC (Collector Voltage)", "%.4f V" % result["v_c"]),
        ("VCE (Collector-Emitter)", "%.4f V" % result["v_ce"]),
        ("IC (Collector Current)", "%.4f mA" % (result["ic"] * 1e3)),
        ("IB (Base Current)", "%.4f µA" % (result["ib"] * 1e6)),
    ], out["warnings"]


def build_spice_ac_rows(data, source_freq_hz):
    points = data["points"]
    cutoff = data["cutoff"]
    peak_db = 20 * math.log10(cutoff["midband_gain"])
    closest = min(points, key=lambda p: abs(math.log10(
        p["frequency_hz"] / source_freq_hz
    )))
    low = (_format_hz(cutoff["low_hz"]) if cutoff["low_hz"] is not None
           else "not determined in sweep range")
    high = (_format_hz(cutoff["high_hz"]) if cutoff["high_hz"] is not None
            else "not determined in sweep range")
    return [
        ("Midband gain |Vout/Vin|", "%.3f dB (%.3f×)" % (peak_db, cutoff["midband_gain"])),
        ("Gain at source frequency", "%.3f dB (%.3f×) @ %s" % (
            closest["gain_db"], closest["gain"],
            _format_hz(closest["frequency_hz"]))),
        ("Phase at source frequency", "%.2f° @ %s" % (
            closest["phase_deg"], _format_hz(closest["frequency_hz"]))),
        ("fL (−3 dB)", low),
        ("fH (−3 dB)", high),
        ("AC sweep points", "%d points (1 Hz – 10 MHz)" % len(points)),
    ], [cutoff["note"]]


def build_spice_transient_rows(data):
    start, end = data["time_window_s"]
    return [
        ("Vin peak (steady state)", "%.2f mV" % (data["vin_peak_v"] * 1e3)),
        ("Vout peak (steady state)", "%.2f mV" % (data["vout_peak_v"] * 1e3)),
        ("Measured |Vout/Vin|", (
            "%.3f×" % data["measured_gain"]
            if data["measured_gain"] is not None else "n/a")),
        ("Phase relation", data["phase_relation"]),
        ("Time window", "%.3f – %.3f ms" % (start * 1e3, end * 1e3)),
        ("Transient samples", "%d points" % len(data["points"])),
    ]


def empty_sim_context(form=None, status="idle"):
    """context เริ่มต้นของหน้า simulator — ไม่มีผลจำลองใด ๆ"""
    return {
        "sim_form": sim_form_context(form),
        "circuit": build_sim_circuit_labels(form if form is not None else SIM_DEFAULTS),
        "analysis": "dc",
        "analysis_label": ANALYSIS_LABELS["dc"],
        "analysis_options": list(ANALYSIS_LABELS.items()),
        "sim_status": status,
        "sim_errors": [],
        "sim_warnings": [],
        "sim_rows": [],
        "analytical_rows": [],
        "analytical_warnings": [],
        "charts": {},
        "engine": None,
        "netlist": "",
        "log_excerpt": "",
    }


def prepare_sim_context(raw_form):
    """สร้าง context สำหรับหน้า simulator — ไม่คืนผลเก่าตอน error"""
    analysis = (raw_form.get("analysis") or "dc").strip()
    errors = []
    if analysis not in ANALYSIS_LABELS:
        errors.append(f"ไม่รู้จัก analysis mode: {analysis}")
        analysis = "dc"

    values, form_errors = parse_sim_form(raw_form)
    errors.extend(form_errors)
    context = empty_sim_context(raw_form, "error" if errors else "running")
    context["analysis"] = analysis
    context["analysis_label"] = ANALYSIS_LABELS.get(analysis, analysis)
    context["sim_errors"] = errors
    if errors:
        return context

    try:
        result = spice_engine.run_simulation(values, analysis)
    except spice_engine.InputError as exc:
        context["sim_status"] = "error"
        context["sim_errors"] = list(exc.errors)
        return context
    except spice_engine.SpiceError as exc:
        context["sim_status"] = "error"
        context["sim_errors"] = [str(exc)]
        context["log_excerpt"] = getattr(exc, "log", "")[:5000]
        return context

    context["sim_status"] = "success"
    context["engine"] = result["engine"]
    context["netlist"] = result["netlist"]
    context["log_excerpt"] = result["log_excerpt"]
    data = result["data"]

    if analysis == "dc":
        context["sim_rows"] = build_spice_dc_rows(data)
        context["analytical_rows"], context["analytical_warnings"] = (
            build_analytical_rows(values)
        )
    elif analysis == "ac":
        context["sim_rows"], context["sim_warnings"] = build_spice_ac_rows(
            data, values["freq"]
        )
        context["charts"]["gain"] = charts.bode_gain_svg(data["points"])
        context["charts"]["phase"] = charts.bode_phase_svg(data["points"])
    else:
        context["sim_rows"] = build_spice_transient_rows(data)
        context["charts"]["waveform"] = charts.waveform_svg(data["points"])
    return context


@app.route("/")
def index():
    mode = (request.args.get("mode") or "").strip() or "divider"
    valid = mode in MODE_LABELS
    fields = fields_for(mode) if valid else []
    base = {
        "mode": mode,
        "mode_label": MODE_LABELS.get(mode, mode),
        "mode_valid": valid,
        "mode_options": list(MODE_LABELS.items()),
        "fields": fields,
        "form": _form_context(fields),
        "circuit": build_circuit_labels({}, None) if mode == "divider" else None,
        "errors": [] if valid else [f"ไม่รู้จักโหมดวงจร: {mode}"],
        "warnings": [],
        "rows": [],
    }
    if mode == "spice":
        base["fields"] = SIM_FIELDS
        base["form"] = sim_form_context()
        base.update(empty_sim_context())
    return render_template("index.html", **base)


@app.route("/calculate", methods=["POST"])
def calculate():
    raw_form = request.form.to_dict()
    mode = (raw_form.get("mode") or "").strip() or "divider"
    valid = mode in MODE_LABELS
    fields = fields_for(mode) if valid else []

    errors = [] if valid else [f"ไม่รู้จักโหมดวงจร: {mode}"]
    warnings = []
    rows = []
    results = None
    circuit = None

    if valid:
        values, errors = parse_form(raw_form, mode)
        if not errors:
            out = SOLVERS[mode](**values)
            errors = out["errors"]
            warnings = out["warnings"]
            if out["results"] is not None:
                results = out["results"]
                rows = build_rows(results)
        if mode == "divider":
            circuit = build_circuit_labels(raw_form, results)

    return render_template(
        "index.html",
        mode=mode,
        mode_label=MODE_LABELS.get(mode, mode),
        mode_valid=valid,
        mode_options=list(MODE_LABELS.items()),
        fields=fields,
        form=_form_context(fields, raw_form),
        circuit=circuit,
        errors=errors,
        warnings=warnings,
        rows=rows,
    )


@app.route("/simulate", methods=["POST"])
def simulate():
    """Lab 04 — รับฟอร์ม CE, แปลงหน่วยแล้วรัน ngspice ผ่าน spice_engine"""
    context = prepare_sim_context(request.form.to_dict())
    return render_template(
        "index.html",
        mode="spice",
        mode_label=MODE_LABELS["spice"],
        mode_valid=True,
        mode_options=list(MODE_LABELS.items()),
        fields=SIM_FIELDS,
        form=context["sim_form"],
        errors=context["sim_errors"],
        warnings=context["sim_warnings"],
        rows=[],
        **context,
    )
