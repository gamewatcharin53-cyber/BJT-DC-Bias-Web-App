"""SVG chart builders สำหรับ Lab 04 — รับข้อมูลที่ parse จาก ngspice เท่านั้น

โมดูลนี้ไม่คำนวณสมการไฟฟ้าเพิ่ม และไม่มีตัวเลขผลลัพธ์แบบ hard-code
หน้าที่คือแปลง array ของผลจริง (frequency/gain/phase/time/vin/vout)
เป็น SVG ที่มีแกน หน่วย และ legend สำหรับ Jinja แสดงผล
"""

from __future__ import annotations

import math

WIDTH = 760
HEIGHT = 250
PAD_LEFT = 64
PAD_RIGHT = 20
PAD_TOP = 18
PAD_BOTTOM = 46
PLOT_W = WIDTH - PAD_LEFT - PAD_RIGHT
PLOT_H = HEIGHT - PAD_TOP - PAD_BOTTOM

COLORS = {
    "axis": "#7f97a8",
    "grid": "#e3ecf2",
    "gain": "#116b8e",
    "phase": "#a65a2c",
    "vin": "#0c8078",
    "vout": "#c77a35",
    "text": "#3c5a6e",
}


def _downsample(items, limit=180):
    """ลดจำนวนจุดสำหรับวาดโดยยังครอบช่วงข้อมูลเดิม"""
    if len(items) <= limit:
        return list(items)
    step = (len(items) - 1) / (limit - 1)
    picked = []
    for index in range(limit):
        picked.append(items[int(round(index * step))])
    return picked


def _fmt_tick(value):
    if value == 0:
        return "0"
    magnitude = abs(value)
    if magnitude >= 1000 or magnitude < 0.01:
        return f"{value:.2g}"
    return f"{value:g}"


def _fmt_hz(value):
    if value >= 1e6:
        return f"{value / 1e6:g}M"
    if value >= 1e3:
        return f"{value / 1e3:g}k"
    return f"{value:g}"


def _nice_step(span, count=5):
    if span <= 0:
        return 1.0
    rough = span / count
    power = 10 ** math.floor(math.log10(rough))
    normalized = rough / power
    for factor in (1, 2, 2.5, 5, 10):
        if normalized <= factor:
            return factor * power
    return 10 * power


def _frame(x_label, y_label, title):
    parts = [
        f'<svg class="chart" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        f'aria-label="{title}">',
        f'<rect x="{PAD_LEFT}" y="{PAD_TOP}" width="{PLOT_W}" height="{PLOT_H}" '
        f'fill="#fbfdfe" stroke="{COLORS["axis"]}" stroke-width="1"/>',
        f'<text x="{PAD_LEFT + PLOT_W / 2:.1f}" y="{HEIGHT - 8}" '
        f'text-anchor="middle" font-size="12" fill="{COLORS["text"]}">{x_label}</text>',
        f'<text x="16" y="{PAD_TOP + PLOT_H / 2:.1f}" text-anchor="middle" '
        f'font-size="12" fill="{COLORS["text"]}" '
        f'transform="rotate(-90 16 {PAD_TOP + PLOT_H / 2:.1f})">{y_label}</text>',
    ]
    return parts


def _polyline_marker(xs, ys, x_map, y_map, color):
    coords = " ".join(
        f"{x_map(x):.1f},{y_map(y):.1f}" for x, y in zip(xs, ys)
    )
    return (
        f'<polyline points="{coords}" fill="none" stroke="{color}" '
        f'stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
    )


def _y_grid(y_min, y_max, y_map, suffix=""):
    step = _nice_step(y_max - y_min, 4)
    first = math.ceil(y_min / step) * step
    parts = []
    value = first
    while value <= y_max + step * 0.01:
        y = y_map(value)
        parts.append(
            f'<line x1="{PAD_LEFT}" y1="{y:.1f}" x2="{PAD_LEFT + PLOT_W}" '
            f'y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{PAD_LEFT - 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="{COLORS["text"]}">{_fmt_tick(value)}{suffix}</text>'
        )
        value += step
    return parts


def bode_gain_svg(points):
    """Gain |Vout/Vin| (dB) vs Frequency (Hz) —ข้อมูลจาก run จริง"""
    points = _downsample(points)
    freqs = [p["frequency_hz"] for p in points]
    gains = [p["gain_db"] for p in points]
    if len(freqs) < 2:
        return '<p class="hint">ไม่มีข้อมูลพอสำหรับกราฟ Gain</p>'

    log_min = math.log10(min(freqs))
    log_max = math.log10(max(freqs))
    y_min = math.floor(min(gains) - 1.0)
    y_max = math.ceil(max(gains) + 1.0)
    if y_max <= y_min:
        y_max = y_min + 1

    def x_map(value):
        if log_max == log_min:
            return PAD_LEFT + PLOT_W / 2
        return PAD_LEFT + (math.log10(value) - log_min) / (log_max - log_min) * PLOT_W

    def y_map(value):
        return PAD_TOP + (y_max - value) / (y_max - y_min) * PLOT_H

    parts = _frame("Frequency (Hz, log scale)", "|Vout/Vin| (dB)",
                   "Bode gain magnitude from ngspice AC analysis")
    parts += _y_grid(y_min, y_max, y_map)
    for tick in (1, 10, 100, 1000, 10000, 100000, 1000000, 10000000):
        if min(freqs) <= tick <= max(freqs):
            x = x_map(tick)
            parts.append(
                f'<line x1="{x:.1f}" y1="{PAD_TOP}" x2="{x:.1f}" '
                f'y2="{PAD_TOP + PLOT_H}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{x:.1f}" y="{PAD_TOP + PLOT_H + 18}" '
                f'text-anchor="middle" font-size="11" '
                f'fill="{COLORS["text"]}">{_fmt_hz(tick)}</text>'
            )
    parts.append(_polyline_marker(freqs, gains, x_map, y_map, COLORS["gain"]))
    parts.append(
        f'<text x="{PAD_LEFT + 10}" y="{PAD_TOP + 16}" font-size="11" '
        f'fill="{COLORS["gain"]}">Gain (dB)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def bode_phase_svg(points):
    """Phase(Vout/Vin) (degree) vs Frequency (Hz) —ข้อมูลจาก run จริง"""
    points = _downsample(points)
    freqs = [p["frequency_hz"] for p in points]
    phases = [p["phase_deg"] for p in points]
    if len(freqs) < 2:
        return '<p class="hint">ไม่มีข้อมูลพอสำหรับกราฟ Phase</p>'

    log_min = math.log10(min(freqs))
    log_max = math.log10(max(freqs))
    y_min = math.floor(min(min(phases), -175) / 10) * 10
    y_max = math.ceil(max(max(phases), 5) / 10) * 10

    def x_map(value):
        if log_max == log_min:
            return PAD_LEFT + PLOT_W / 2
        return PAD_LEFT + (math.log10(value) - log_min) / (log_max - log_min) * PLOT_W

    def y_map(value):
        return PAD_TOP + (y_max - value) / (y_max - y_min) * PLOT_H

    parts = _frame("Frequency (Hz, log scale)", "Phase (degree)",
                   "Bode phase from ngspice AC analysis")
    parts += _y_grid(y_min, y_max, y_map, "°")
    for tick in (1, 10, 100, 1000, 10000, 100000, 1000000, 10000000):
        if min(freqs) <= tick <= max(freqs):
            x = x_map(tick)
            parts.append(
                f'<line x1="{x:.1f}" y1="{PAD_TOP}" x2="{x:.1f}" '
                f'y2="{PAD_TOP + PLOT_H}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{x:.1f}" y="{PAD_TOP + PLOT_H + 18}" '
                f'text-anchor="middle" font-size="11" '
                f'fill="{COLORS["text"]}">{_fmt_hz(tick)}</text>'
            )
    parts.append(_polyline_marker(freqs, phases, x_map, y_map, COLORS["phase"]))
    parts.append(
        f'<text x="{PAD_LEFT + 10}" y="{PAD_TOP + 16}" font-size="11" '
        f'fill="{COLORS["phase"]}">Phase (°)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def waveform_svg(points):
    """Vin / Vout (V) vs Time (ms) —ข้อมูลจาก .tran จริง"""
    points = _downsample(points, 220)
    times = [p["time_s"] * 1e3 for p in points]  # s → ms
    vin = [p["vin_v"] for p in points]
    vout = [p["vout_v"] for p in points]
    if len(times) < 2:
        return '<p class="hint">ไม่มีข้อมูลพอสำหรับกราฟ Waveform</p>'

    x_min, x_max = min(times), max(times)
    all_y = vin + vout
    y_low, y_high = min(all_y), max(all_y)
    padding = max((y_high - y_low) * 0.1, 1e-4)
    y_min, y_max = y_low - padding, y_high + padding
    if x_max == x_min:
        x_max = x_min + 1e-9

    def x_map(value):
        return PAD_LEFT + (value - x_min) / (x_max - x_min) * PLOT_W

    def y_map(value):
        return PAD_TOP + (y_max - value) / (y_max - y_min) * PLOT_H

    parts = _frame("Time (ms)", "Voltage (V)",
                   "Transient Vin and Vout from ngspice")
    parts += _y_grid(y_min, y_max, y_map, " V")
    for index in range(5):
        value = x_min + (x_max - x_min) * index / 4
        x = x_map(value)
        parts.append(
            f'<line x1="{x:.1f}" y1="{PAD_TOP}" x2="{x:.1f}" '
            f'y2="{PAD_TOP + PLOT_H}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{PAD_TOP + PLOT_H + 18}" '
            f'text-anchor="middle" font-size="11" '
            f'fill="{COLORS["text"]}">{_fmt_tick(value)}</text>'
        )
    zero_y = y_map(0.0)
    if PAD_TOP <= zero_y <= PAD_TOP + PLOT_H:
        parts.append(
            f'<line x1="{PAD_LEFT}" y1="{zero_y:.1f}" '
            f'x2="{PAD_LEFT + PLOT_W}" y2="{zero_y:.1f}" '
            f'stroke="{COLORS["axis"]}" stroke-width="1" stroke-dasharray="4 3"/>'
        )
    parts.append(_polyline_marker(times, vin, x_map, y_map, COLORS["vin"]))
    parts.append(_polyline_marker(times, vout, x_map, y_map, COLORS["vout"]))
    legend_y = PAD_TOP + 16
    parts.append(
        f'<line x1="{PAD_LEFT + 12}" y1="{legend_y - 4}" '
        f'x2="{PAD_LEFT + 38}" y2="{legend_y - 4}" '
        f'stroke="{COLORS["vin"]}" stroke-width="2.6"/>'
        f'<text x="{PAD_LEFT + 44}" y="{legend_y}" font-size="11" '
        f'fill="{COLORS["vin"]}">Vin (V)</text>'
    )
    parts.append(
        f'<line x1="{PAD_LEFT + 120}" y1="{legend_y - 4}" '
        f'x2="{PAD_LEFT + 146}" y2="{legend_y - 4}" '
        f'stroke="{COLORS["vout"]}" stroke-width="2.6"/>'
        f'<text x="{PAD_LEFT + 152}" y="{legend_y}" font-size="11" '
        f'fill="{COLORS["vout"]}">Vout (V)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)
