# Validation — BJT DC Bias Web App (Lab 02–03)

วันที่ตรวจ: 10 พฤศจิกายน 2026 (Lab 02) · 17 พฤศจิกายน 2026 (Lab 03)
ตรวจบนเครื่อง Windows + Python 3.15.2 (`py`)

> หมายเหตุเรื่องรหัส: `Lab 02 · เกณฑ์ A1–A7` คือ **เกณฑ์ตรวจรับ** ของ Lab 02
> ส่วน `Lab 03 · กรณีตรวจ A1–A5` คือ **กรณีทดสอบ** ตามใบงาน Lab 03 —
> เป็นคนละ rubric จึงแยกหัวข้อไว้

## Lab 02 · เกณฑ์ A1–A7

### 1. เทียบผลเว็บกับการคำนวณอิสระ (เกณฑ์ A3)

อินพุต: VCC=12 V, R1=100 kΩ, R2=22 kΩ, RC=2.2 kΩ, RE=1 kΩ, β=100, VBE=0.70 V

| ปริมาณ | คำนวณอิสระ (สมการแบบจำลองเดียวกัน) | แสดงบนหน้าเว็บ | ผล |
|---|---|---|---|
| VTH | 2.163934 V | 2.164 V | ✓ |
| RTH | 18.032787 kΩ | 18.033 kΩ | ✓ |
| IB | 12.298581 µA | 12.299 µA | ✓ |
| IC | 1.229858 mA | 1.230 mA | ✓ |
| IE | 1.242157 mA | 1.242 mA | ✓ |
| VE | 1.242157 V | 1.242 V | ✓ |
| VB | 1.942157 V | 1.942 V | ✓ |
| VC | 9.294312 V | 9.294 V | ✓ |
| VCE | 8.052155 V | 8.052 V | ✓ |

VCE = 8.052 V > 0.3 V และ VTH > VBE → **Active region** ไม่มีคำเตือน ✓

### 2. Automated Tests (เกณฑ์ A6)

คำสั่ง: `python -m unittest discover -s tests -v` (จาก root ของ repo, ใน venv)

ผล: **Ran 25 tests — OK**

- `tests/test_dc_bias.py` — 9 tests วิศวกรรม: ค่าอ้างอิง, validation (R1=0,
  β=0, VCC ติดลบ), Cutoff warning, Saturation warning, ขอบเขต VTH=VBE,
  ค่าสุดขั้ว (β=10¹², VBE ติดลบ)
- `tests/test_web.py` — 16 tests ผ่าน Flask test client: GET / (200 + ฟอร์ม),
  POST ค่าถูกต้อง, กรอกไม่ใช่ตัวเลข (`abc`, `2,2`), ฟิลด์ขาด, R ติดลบ,
  ค่าไม่จำกัด (`inf`), คำเตือน Cutoff/Saturation แสดงบนหน้าเว็บ,
  GET /calculate → 405, และแผนผังวงจร (GET / ยังไม่มีค่า, POST valid
  ค่า input + VB/VE/VC ขึ้นบนรูป, ค่า invalid ไม่ถูก echo — รวม `nan`,
  VBE/β ไม่ถูกต้อง → แสดงแค่ "NPN" ไม่มีหมายเหตุ VBE, Cutoff/Saturation
  ยังแสดงค่า input และแรงดันโหนด, ค่า overflow `2e305` kΩ ถูกปฏิเสธ
  ไม่แสดง `nan` ทั้งตารางและรูป)

### 3. ตรวจ HTTP จริงผ่าน Flask Server (เกณฑ์ A1, A2, A4, A5)

รัน: `flask --app app run --port 5001` → `http://127.0.0.1:5001/`

| เกณฑ์ | การทดสอบ | ผล |
|---|---|---|
| A1 · GET / | เปิดหน้าแรก | HTTP 200 + ฟอร์มครบ 7 ช่อง + ปุ่ม Calculate DC Bias ✓ |
| A2 · POST /calculate | กรอกชุดข้อมูลอ้างอิง | HTTP 200 + ค่า VCE=8.052 V, IC=1.230 mA จาก backend จริง ✓ |
| A4 · Validation | กรอก R1 = "abc" | HTTP 200 + ข้อความ "R1 ต้องกรอกเป็นตัวเลข" หน้าไม่ล้ม ✓ |
| A4 · Non-finite | กรอก VCC = "inf" | HTTP 200 + ข้อความ "VCC ต้องกรอกเป็นตัวเลข" ไม่แสดงตารางผล ✓ |
| วงจร · GET / | เปิดหน้าแรก | HTTP 200 + การ์ด "Circuit: Common-Emitter Amplifier" โครงวงจรไม่มีค่า ✓ |
| วงจร · POST valid | กรอกชุดข้อมูลอ้างอิง | HTTP 200 + "VCC = 12 V", "100 kΩ", "VB = 1.942 V" บนรูป ✓ |
| วงจร · POST invalid | กรอก R1 = "abc" | HTTP 200 + ไม่มี "abc kΩ" บนรูป แต่ "22 kΩ" ยังแสดง ✓ |
| A5 · Region warning | วงจร saturation (VCC=2 V, RC=390 Ω, RE=10 Ω) | HTTP 200 + คำเตือน Saturation ✓ |

### 4. Reproducibility (เกณฑ์ A7)

ลบ `.venv` ทั้งโฟลเดอร์ → สร้างใหม่ด้วย `py -m venv .venv` →
`pip install -r requirements.txt` → รัน tests → **25 tests OK**
(ตามขั้นตอนใน README จากไฟล์ว่าง)

### 5. ข้อจำกัดของแบบจำลอง

- Forward-Active Approximation (β และ VBE คงที่) — **ไม่ใช่ SPICE/ngspice**
- กรณี Cutoff (VTH ≤ VBE) หรือ Saturation (VCE < 0.3 V): โปรแกรมยังแสดงค่า
 ที่คำนวณได้ พร้อมคำเตือนว่าผลลัพธ์ใช้อ้างอิงไม่ได้ — ตามเกณฑ์ A5
- เกณฑ์ VCE(sat) = 0.3 V เป็นค่าทั่วไปของ BJT (โจทย์ไม่ได้กำหนดตัวเลข)
- Flask dev server สำหรับพัฒนา/สาธิตเฉพาะ localhost เท่านั้น

---

## Lab 03 · กรณีตรวจ A1–A5

วันที่ตรวจ: 17 พฤศจิกายน 2026 · ตรวจผ่าน **OpenCode Browser** บน
`http://127.0.0.1:5000/` (Flask dev server)

### 1. ตารางตรวจรับ

ค่ากลาง: VCC = 12 V · RC = 2.2 kΩ · β = 100 · VBE = 0.70 V ·
tolerance IC ±0.01 mA · VCE ±0.02 V (เทียบค่าอิสระที่ยังไม่ปัด)

| กรณี | อินพุตเพิ่ม | ค่าคาดหมาย (ไม่ปัด) | ค่าที่เห็นจริงบนหน้าเว็บ | วิธีตรวจ | สถานะ |
|---|---|---|---|---|---|
| A1 · Voltage Divider (เดิม) | R1=100 kΩ, R2=22 kΩ, RE=1 kΩ | IB 12.298581 µA · IC 1.229858 mA · VCE 8.052155 V | IC 1.230 mA · VCE 8.052 V · IB 12.299 µA · VTH 2.164 V · RTH 18.033 kΩ | เปิด `/`, กรอกฟอร์ม Divider, Calculate | ✓ |
| A2 · Fixed Bias | RB=1000 kΩ | IB 11.300000 µA · IC 1.130000 mA · VCE 9.514000 V | IB 11.300 µA · IC 1.130 mA · VCE 9.514 V · VB 0.700 V · VE 0.000 V · VC 9.514 V | เลือกโหมด Fixed, ตรวจว่ามี RB แต่ไม่มี R1/R2/RE, Calculate | ✓ |
| A3 · Emitter Bias | RB=1000 kΩ, RE=1 kΩ | IB 10.263397 µA · IC 1.026340 mA · VCE 8.705450 V | IB 10.263 µA · IC 1.026 mA · VCE 8.705 V · VB 1.737 V · VE 1.037 V · VC 9.742 V | เลือกโหมด Emitter, Calculate | ✓ |
| A4 · Emitter Bias (RE เพิ่ม) | RB=1000 kΩ, RE=2 kΩ | IB 9.401000 µA · IC 0.940100 mA · VCE 8.032779 V | IB 9.401 µA · IC 0.940 mA · VCE 8.033 V · VB 2.599 V · VE 1.899 V · VC 9.932 V | เปลี่ยน RE=2 แล้ว Calculate — IC ลดลงจาก A3 ✓ | ✓ |
| A5 · Validation RB=0 | Fixed Bias, RB=0 | error `RB ต้องมากกว่า 0`, ไม่มีผลลัพธ์ | HTTP 200 · `พบข้อผิดพลาด (Fixed Bias): RB ต้องมากกว่า 0` · ไม่มีตารางผล · ไม่มี `nan` | กรอก RB=0 แล้ว Calculate | ✓ |

ผลข้างเคียงที่ตรวจเพิ่ม:

- Fixed Bias ไม่กรอก R1/R2/RE → ไม่มี error ของช่องเหล่านั้น ✓
- `GET /?mode=class-a` → `ไม่รู้จักโหมดวงจร: class-a` และไม่มีฟอร์มหลัก/ตารางผล ✓
- Fixed Bias VCC=0.5 V, VBE=0.70 V → warning Cutoff (`IB ≤ 0 A`) และไม่มี `nan` ✓
- การ์ด SVG แสดงเฉพาะโหมด Voltage Divider ✓

### 2. ค่าอ้างอิงอิสระของโหมดใหม่ (ยังไม่ปัดเศษ)

**A2 Fixed Bias** — `IB = (VCC − VBE) / RB = (12 − 0.70) / 1×10⁶ =
11.300000 µA`; `IC = β·IB = 1.130000 mA`; `VC = VCC − IC·RC =
12 − 1.130000×10⁻³ × 2.2×10³ = 9.514000 V`; `VE = 0` → `VCE = 9.514000 V`

**A3 Emitter Bias** — `IB = (12 − 0.70) / (1×10⁶ + 101×1×10³) =
10.263397 µA`; `IC = 1.026340 mA`; `VE = IE·RE = 1.036603 V`;
`VC = 9.742053 V`; `VCE = 8.705450 V`

**A4 Emitter Bias (RE=2 kΩ)** — `IB = (12 − 0.70) / (1×10⁶ + 101×2×10³) =
9.401000 µA`; `IC = 0.940100 mA`; `VCE = 8.032779 V` — IC ลดลงเมื่อ RE
ใหญ่ขึ้น เพราะตัวหาร `RB + (β+1)RE` ใหญ่ขึ้น

### 3. Automated Tests

คำสั่ง: `python -m unittest discover -s tests -v` (จาก root ของ repo, ใน venv)

ผล: **Ran 25 tests — OK** (9 engineering + 16 web — ไม่เพิ่ม test ใหม่ตามใบงาน)

### 4. วิธีตรวจและเครื่องมือ

- ใช้ **OpenCode Browser** เปิดหน้าเว็บจริง: navigate → snapshot → fill →
  click → อ่านค่าจากตารางผล/บล็อก error
- **Playwright MCP = NOT RUN** — เครื่องนี้ไม่มี `node`/`npx`
  (ตรวจ `node --version` และ `npx --version` แล้วไม่พบ) จึงใช้วิธีสำรอง
  ตามที่ใบงานอนุญาต; ไม่ได้เพิ่ม `opencode.json` ในงานนี้
- หลักฐาน: ค่าที่เห็นจริงในตารางข้อ 1 ถูกอ่านจากหน้าเว็บโดยตรง (textual
  evidence); ไม่ได้แนบไฟล์ screenshot

---

# Lab 04 · BJT Amplifier Simulator v1 — validation

วันที่ตรวจ: 25 พฤศจิกายน 2026
สภาพแวดล้อม: Windows 64-bit · Python 3.15.2 (`py`) · Flask 3.1.3 ·
**ngspice 41** (`ngspice.exe`, Creation Date Aug 15 2023) ·
BJT model `QCE_NPN` (Gummel-Poon, IS=2e-15 A, BF=100, VAF=100 V,
RB=10 Ω, RC=1 Ω, RE=0 Ω, CJE=5 pF, CJC=2 pF, TF=0.4 ns, TR=100 ns)

> หลักฐานทั้งหมดด้านล่างมาจากการรันจริงผ่าน `spice_engine.run_simulation()`
> (subprocess → ngspice → อ่าน log) หรือ Flask test client — **ไม่ใช่ Playwright MCP**
> และไม่มีค่ากราฟที่ hard-code ไว้ใน HTML/CSS/JS

## 1. ตาราง B1–B8

Fixture: VCC=12 V · R1=100 kΩ · R2=22 kΩ · RC=2.2 kΩ · RE=1 kΩ ·
RL=10 kΩ · Cin=Cout=10 µF · source 10 mV peak @ 1 kHz

| Case | Method | Input | Expected / Reference | Observed | Evidence | Status |
|---|---|---|---|---|---|---|
| B1 · Regression | `py -m unittest discover -s tests -v` + Flask test client `/calculate` | ชุดค่า Lab 03 ทั้ง 3 โหมด (A1–A5) | 25 tests OK; IC 1.230 mA · VCE 8.052 V (Divider) | **Ran 25 tests — OK**; `/calculate` ให้ IC 1.230 mA · VCE 8.052 V · IB 12.299 µA; 3 โหมดสลับได้ | unit test output + `tests/test_web.py` | **PASS** (automated; browser run = NOT RUN) |
| B2 · DC SPICE | POST `/simulate` analysis=dc → อ่านตาราง SPICE + log | fixture ด้านบน | VB/VE/VC/VCE/IC จาก ngspice พร้อม model + run status | `SUCCESS · ngspice 41`; VB 1.9551 V · VE 1.2544 V · VC 9.2658 V · VCE 8.0114 V · IC 1.2436 mA · IB 11.5886 µA · VBE 0.7006 V | log `Node Voltage` + `device q1` (ข้อ 2) | **PASS** |
| B3 · Change RE | POST `/simulate` dc ซ้ำโดยเปลี่ยน RE เดียว | RE=1 kΩ → RE=2 kΩ | Operating point ต้องเปลี่ยน ไม่ใช่ค่าค้าง | IC **1.2436 mA → 0.6771 mA** (VCE เปลี่ยนตาม) | ผลจาก 2 รันจริงผ่าน test client | **PASS** |
| B4 · AC | POST `/simulate` analysis=ac → ตรวจ 2 chart + ตาราง | fixture; sweep 1 Hz–10 MHz, 20 pts/decade | Frequency axis (Hz), Gain (dB), Phase (°) จาก run จริง | 141 จุด; midband 4.854 dB (1.749×); phase @1 kHz −179.87°; fL 1.82 Hz; fH `not determined in sweep range` | 2 × `<svg class="chart">` ที่สร้างจาก `vdb/vp` ใน log (ข้อ 3) | **PASS** (chart textual; screenshot = NOT RUN) |
| B5 · Transient | POST `/simulate` analysis=transient → chart + สรุปเฟส | 10 mV peak, 1 kHz, 5 cycles | Vin/Vout ตามเวลา (ms/V) และกลับเฟสตาม CE | Vin peak 9.99 mV · Vout peak 17.47 mV · gain 1.749× · `inverted (~180°)` · 208 samples · 0–5 ms | `<svg class="chart">` จาก `.print tran v(in) v(out)` (ข้อ 4) | **PASS** (chart textual; screenshot = NOT RUN) |
| B6 · Change Source | POST `/simulate` transient เปลี่ยน amp/freq | amp 10→20 mV; freq 1→2 kHz | waveform/เวลาต้องเปลี่ยน | Vin peak **9.99 → 19.98 mV**; time window **0–5 ms → 0–2.5 ms** | ผลจาก 3 รันจริง (baseline + 2 การเปลี่ยน) | **PASS** |
| B7 · Invalid / Fail | POST `/simulate` ด้วย RE=0; ตรวจ status badge | RE=0 (นอกช่วง 1 Ω–1 MΩ) | error ชัดเจน ไม่มีตาราง/กราฟปลอม | `ERROR — ไม่มีผลจำลองให้แสดง`; ข้อความ `RE ต้องอยู่ในช่วง 1–1e+06 Ω (re)`; ไม่มี `badge-ok` | HTML ที่ตอบกลับจาก test client | **PASS** (engine-missing case = NOT RUN) |
| B8 · UI | ตรวจ desktop/mobile viewport ใน browser จริง | 1280 px / 390 px | กราฟ/หน่วย/ปุ่มอ่านง่าย ไม่ตัดเนื้อหา | CSS มี `container-wide`, `.sim-grid` 1 คอลัมน์ที่ ≤760 px, `svg.chart` เลื่อนได้ — **ยังไม่ได้เปิด browser จริง** | source review เท่านั้น | **NOT RUN** |

## 2. หลักฐาน DC — netlist และ log จริง

Netlist ที่สร้างจาก fixture (หน้าเว็บแสดงชุดนี้ใน `<details>` ทุกครั้งที่รัน):

```
* ENG29 2121 Lab04 CE voltage-divider reference - dc
VCC vcc 0 12
R1 vcc b 100000
R2 b 0 22000
RC vcc c 2200
RE e 0 1000
Q1 c b e QCE_NPN
CIN in b 1e-05
COUT c out 1e-05
RL out 0 10000
VSIG in 0 DC 0 AC 1 SIN(0 0.01 1000)
.model QCE_NPN NPN(IS=2e-15 BF=100 VAF=100 RB=10 RC=1 RE=0 CJE=5p CJC=2p TF=0.4n TR=100n)
.op
.end
```

ส่วนของ log ที่ parser อ่าน (ผลจริง):

```
	Node                                  Voltage
	----                                  -------
	out                              0.000000e+00
	in                               0.000000e+00
	e                                1.254409e+00
	c                                9.265780e+00
	b                                1.955084e+00
	vcc                              1.200000e+01

     device                    q1
      model               qce_npn
         ic            0.00124356
         ib           1.15886e-05
        vbe              0.700559
```

`VCE = VC − VE = 9.265780 − 1.254409 = 8.011371 V` — คำนวณจาก node voltage
ใน log ไม่ได้พิมพ์ค่าลงไปในโค้ด

**เปรียบเทียบแยกที่มา (ห้ามรวมเป็นค่าประเภทเดียวกัน):**

| ปริมาณ | SPICE (ngspice 41, `QCE_NPN`) | Analytical (`dc_bias.py`, β=100, VBE=0.7 V) |
|---|---|---|
| IC | 1.2436 mA | 1.230 mA |
| VCE | 8.0114 V | 8.052 V |
| VB | 1.9551 V | 1.9422 V |

ความต่างเกิดจากสมมติฐาน: SPICE ใช้ Gummel-Poon + Early effect + capacitance
ส่วน analytical ใช้ β/VBE คงที่ — ทั้งสองแสดงคนละตารางในหน้า DC

## 3. หลักฐาน AC

Directive: `.ac dec 20 1 10Meg` + `.print ac vdb(out) vp(out)` / `vdb(in) vp(in)`.
log ตัวอย่าง (สามบรรทัดแรก):

```
Index   frequency       vdb(out)        vp(out)
--------------------------------------------------------------------------------
0	1.000000e+00	-2.60894e+00	-1.42366e+00
1	1.122018e+00	-1.51939e+00	-1.53751e+00
```

- `vp()` ใน batch log เป็น **radian** → parser แปลงเป็น degree ก่อนหักลบเฟส
  (จุด 1 kHz ได้ −179.87° ตรงกับ CE inversion)
- Gain = `vdb(out) − vdb(in)` อ้างอิง Vin ที่โหนด `in` ก่อน Cin (AC = 1 V, 0°)
- fL หาแบบ interpolation บน log-frequency ที่ −3 dB จาก midband; fH อยู่นอก
  sweep (10 MHz) จึงรายงาน `not determined in sweep range` ตามใบงาน
- กราฟ Gain/Phase วาดจาก 141 จุดที่ parse ได้ (downsample เฉพาะตอนวาด)
  แกนมีหน่วย Hz (log) / dB / degree — ไม่มี path ของไฟล์ภาพหรือ array คงที่

## 4. หลักฐาน Transient

Directive: `.tran 2.5e-05 0.005 0 2.5e-05` (5 รอบ × 200 steps/รอบ) +
`.print tran v(in) v(out)`:

```
Index   time            v(in)           v(out)
--------------------------------------------------------------------------------
0	0.000000e+00	0.000000e+00	0.000000e+00
1	2.500000e-07	1.570796e-05	-5.66445e-05
2	5.000000e-07	3.141587e-05	-8.14380e-05
```

- ใช้ 40% หลังของสัญญาณเพื่อวัด peak (ผ่าน transient) → Vin 9.99 mV,
  Vout 17.47 mV, |gain| 1.749×
- correlation Vin·Vout ติดลบ → สรุป `inverted (~180°)` จากข้อมูลจริง
- เปลี่ยน amp/freq แล้ว time-window และ peak เปลี่ยนตาม (B6) → พิสูจน์ว่า
  waveform ไม่ใช่เส้นที่วาดไว้ล่วงหน้า

## 5. Error path และข้อจำกัด

- `subprocess.run(..., shell=False, timeout=45, cwd=tempdir)` — ไม่ใช้ shell
  และแยก working directory ทุกครั้ง ไม่มีการส่งข้อความจากฟอร์มเข้า command โดยตรง
- ทดสอบ error ที่เกิดจริง: RE=0 → `InputError` จาก `validate_inputs()` →
  status `ERROR`, ไม่มี `SUCCESS`, ไม่มีตาราง/กราฟ
- กรณี **engine หาย / timeout / log ว่าง / parse ไม่ได้** มีโค้ดจัดการใน
  `spice_engine.run_simulation()` และ `prepare_sim_context()` แต่ **ยังไม่ได้
  ทดลอง forcibly ให้ ngspice หายใน session นี้** → ไม่ขออ้างว่า PASS
- `docs/captures/` ไม่มี screenshot — ไม่มีการรัน Impeccable หรือ Playwright MCP
  ตามขอบเขตที่ผู้ใช้เลือก (โค้ด + README + validation เท่านั้น)
- ไม่ commit/push Lab 04; ทุกค่าที่แสดงมาจาก backend ทุกครั้ง ค่าในตารางนี้
  เป็น "ผลที่อ่านได้จากรันจริง" ไม่ใช่ fixture ที่โปรแกรมอ่านไปแสดง

