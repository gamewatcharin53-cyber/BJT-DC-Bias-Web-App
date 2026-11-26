# BJT DC Bias Web App + CE Amplifier Simulator

Flask Web App คำนวณ **DC Operating Point (Q-Point)** ของ BJT Common-Emitter
แบบ 3 โหมดไบอัส (Lab 02–03) **และ** รัน **ngspice จริง** เพื่อจำลอง
CE Voltage Divider Amplifier แบบ DC `.op` / AC `.ac` / Transient `.tran`
(Lab 04) — วิชา ENG29 2121 Computer Programming for Electrical Engineers (2/2569)

> ผล SPICE ทั้งหมดมาจากการรัน ngspice ภายนอกผ่าน `subprocess.run([...])`
> และอ่านจาก log จริง — ไม่มี mock data และไม่ซ่อน error

## แบบจำลองและสมการ

Forward-Active Approximation (β คงที่, VBE คงที่) — NPN transistor:

**Voltage Divider Bias (Lab 02)**

```
VTH = VCC · R2 / (R1 + R2)
RTH = R1 · R2 / (R1 + R2)
IB  = (VTH − VBE) / (RTH + (β+1)·RE)
```

**Fixed Bias** — RB ต่อจาก VCC ไป Base, Emitter ลงกราวด์ตรง ๆ (VE = 0)

```
IB = (VCC − VBE) / RB
```

**Emitter Bias (single supply)**

```
IB = (VCC − VBE) / (RB + (β+1)·RE)
```

สมการร่วมของทุกโหมด:

```
IC  = β · IB
IE  = (β+1) · IB
VE  = IE · RE          (Fixed Bias: VE = 0)
VB  = VE + VBE
VC  = VCC − IC · RC
VCE = VC − VE
```

**ข้อจำกัดของแบบจำลอง:** ไม่ใช่ SPICE — กรณี Q-Point ออกนอก Forward-Active
region โปรแกรมจะแสดงคำเตือนและผลลัพธ์ไม่ควรนำไปใช้อ้างอิง

| โหมด | เกณฑ์ Cutoff | เกณฑ์ Saturation |
|---|---|---|
| Voltage Divider | `VTH ≤ VBE` | `VCE < 0.3 V` |
| Fixed / Emitter | `IB ≤ 0 A` | `VCE ≤ 0.2 V` |

## การเลือกโหมดวงจร

หน้าแรกมีแถบ **"เลือกโหมดวงจร"** — เลือกโหมดจาก dropdown แล้วกด
**เปลี่ยนโหมด** หน้าเว็บจะโหลดใหม่ (GET) และแสดงเฉพาะช่องที่โหมดนั้นใช้:

| โหมด | ฟิลด์ |
|---|---|
| Voltage Divider Bias | VCC, R1, R2, RC, RE, β, VBE |
| Fixed Bias | VCC, RB, RC, β, VBE |
| Emitter Bias (single supply) | VCC, RB, RC, RE, β, VBE |
| **CE Amplifier Simulator (ngspice)** | VCC, R1, R2, RC, RE, RL, Cin, Cout, Amplitude, Frequency + Analysis Mode (DC/AC/Transient) |

ช่องที่ไม่ใช้ในโหมดนั้นจะไม่ถูกบังคับกรอก ผลลัพธ์และข้อผิดพลาดระบุชื่อโหมด
ที่เลือกไว้เสมอ การ์ดแผนผังวงจร SVG แสดงเฉพาะโหมด Voltage Divider (หรือ
วงจรอ้างอิงในโหมด Simulator)

## โครงสร้างไฟล์

```
BJT DC Bias Web App/
├── app.py                  # Flask routes + dispatch + แปลงหน่วย (kΩ/µF/mV/kHz → SI)
├── dc_bias.py              # engineering module 3 ฟังก์ชัน (ไม่รู้จัก HTML/HTTP)
├── spice_engine.py         # netlist + subprocess + parse ผล .op/.ac/.tran จริง
├── charts.py               # สร้าง SVG กราฟจาก array ของผล ngspice (ไม่มีค่าคงที่)
├── templates/index.html    # ฟอร์มเลือกโหมด + ผลลัพธ์ (Jinja)
├── templates/circuit.html  # แผนผังวงจร SVG (Voltage Divider)
├── templates/simulator.html# ฟอร์ม/Results/Status/Provenance ของ Lab 04
├── static/style.css        # การแสดงผล (desktop/mobile)
├── static/app.js           # เปลี่ยนปุ่มเป็น Running… ขณะรัน ngspice
├── tests/
│   ├── test_dc_bias.py     # unit tests วิศวกรรม (9 tests)
│   └── test_web.py         # Flask test client tests (16 tests)
├── requirements.txt        # Flask
└── docs/                   # design-note, validation, reflection
```

## แผนผังวงจรบนหน้าเว็บ

การ์ด **"Circuit: Common-Emitter Amplifier"** วาดด้วย SVG แสดงวงจร
Voltage-Divider Bias พร้อม**ค่าที่กรอกกำกับบนตำแหน่งจริง** (R1, R2, RC,
RE เป็น kΩ · VCC เป็น V · β/VBE ข้าง transistor) — ค่าอัปเดตทุกครั้งที่กด
Calculate เมื่อคำนวณสำเร็จจะแสดง**แรงดันโหนด** VB, VE, VC (ตัวหนา) ที่ขา
transistor ด้วย ฟิลด์ที่กรอกไม่ถูกต้อง (ไม่ใช่ตัวเลข, inf, ค่าติดลบ) จะ
แสดงแค่ชื่ออุปกรณ์ ไม่ echo ค่านั้นขึ้นรูป — โหมด Fixed/Emitter ไม่มีการ์ดนี้

## การติดตั้งและรัน

**สิ่งที่ต้องมี:** Python 3.10+ (บนเครื่องนี้ใช้ `py` launcher — ถ้าเครื่องคุณ
พิมพ์ `python` ได้ก็ใช้ `python` แทนได้ทุกคำสั่ง)

```powershell
# 1) สร้าง virtual environment (ครั้งแรกครั้งเดียว)
py -m venv .venv

# 2) เปิดใช้งาน venv
#    PowerShell:
.venv\Scripts\Activate.ps1
#    cmd:
.venv\Scripts\activate

# 3) ติดตั้ง dependencies
pip install -r requirements.txt

# 4) รันเว็บ (developer mode)
flask --app app run --debug
```

แล้วเปิด Browser ไปที่ **http://127.0.0.1:5000/**
(โหมด Simulator: **http://127.0.0.1:5000/?mode=spice**)

> หมายเหตุ: ต้องเปิดผ่าน Flask server เท่านั้น ไม่ใช่การ double-click เปิด
> `templates/index.html` ตรง ๆ เพราะการคำนวณเกิดที่ Python Backend

### ngspice (ต้องมีสำหรับ Lab 04)

`ngspice` เป็นโปรแกรมภายนอก ไม่ใช่แพ็กเกจ `pip` และ `winget` ไม่มีแพ็กเกจ
บนเครื่องนี้ จึงติดตั้งแบบ portable:

```powershell
# ติดตั้งครั้งเดียว: ดาวน์โหลดจากหน้าเว็บทางการของ ngspice แล้วแตกด้วย 7-Zip
# https://ngspice.sourceforge.io/eagle-upgrade/ngspice-Fusion360-Update.7z
# 7z x ngspice-Fusion360-Update.7z -o"%LOCALAPPDATA%\ngspice-41"

# ตรวจเวอร์ชัน
& "$env:LOCALAPPDATA\ngspice-41\Fusion360-Update\ngspice\bin\ngspice.exe" --version
```

`spice_engine.resolve_ngspice()` จะหา executable ตามลำดับ:
`NGSPICE_EXE` → `PATH` → `%LOCALAPPDATA%\ngspice-41\Fusion360-Update\ngspice\bin\ngspice.exe`
→ `%LOCALAPPDATA%\ngspice-47_64\Spice64\bin\ngspice.exe` → ตำแหน่งมาตรฐานบน Linux
ถ้าเครื่องคุณติดตั้งที่อื่น ให้ตั้ง env var ก่อนรัน Flask:

```powershell
$env:NGSPICE_EXE = "C:\path\to\ngspice.exe"
```

ผลที่บันทึกใน `docs/validation.md` มาจาก **ngspice 41** (Creation Date
Aug 15 2023) บน Windows 64-bit; ไม่ได้ใช้ ngspice 47 เพราะ mirror หลักถูก
Cloudflare ปฏิเสธการดาวน์โหลดจากเครื่องนี้

## การรัน Tests

```powershell
# จาก root ของ repo (ใน venv ที่ activate แล้ว)
python -m unittest discover -s tests -v
```

ผลที่คาดหวัง: **25 tests OK** (9 engineering + 16 web)

> ตามใบงาน Lab 03 ไม่มีการเพิ่ม unittest หรือสคริปต์ Playwright —
> โหมดใหม่ตรวจรับผ่าน browser (ดู `docs/validation.md`)

## ชุดข้อมูลทดลอง

ค่ากลาง: VCC = 12 V · RC = 2.2 kΩ · β = 100 · VBE = 0.70 V

| กรณี | อินพุตเพิ่ม | IC | VCE |
|---|---|---|---|
| A1 Voltage Divider | R1=100 kΩ, R2=22 kΩ, RE=1 kΩ | 1.230 mA | 8.052 V |
| A2 Fixed Bias | RB=1000 kΩ | 1.130 mA | 9.514 V |
| A3 Emitter Bias | RB=1000 kΩ, RE=1 kΩ | 1.026 mA | 8.705 V |
| A4 Emitter Bias | RB=1000 kΩ, RE=2 kΩ | 0.940 mA | 8.033 V |

A4 มี IC ลดลงจาก A3 เพราะ `RE` ใหญ่ขึ้นทำให้ตัวหาร
`RB + (β+1)·RE` ใหญ่ขึ้น — ทุกกรณีข้างต้นอยู่ใน Active region ไม่มีคำเตือน

A5 (validation): โหมด Fixed Bias, `RB = 0` → ข้อความ `RB ต้องมากกว่า 0`
และไม่แสดงตารางผล

## การตรวจรับอินพุต

- ฟิลด์ว่าง / ไม่ใช่ตัวเลข (เช่น `abc`, `2,2`) → ข้อความ "ต้องกรอกเป็นตัวเลข"
- VCC, RB, R1, R2, RC, RE, β ≤ 0 → ข้อความ "ต้องมากกว่า 0"
- ตรวจเฉพาะฟิลด์ของโหมดที่เลือก — ช่องที่ไม่ใช้ไม่ถูกบังคับ
- ค่า `mode` ที่ไม่รู้จัก → ข้อความ `ไม่รู้จักโหมดวงจร: <mode>` (ไม่เดาเป็น Divider)
- ทุกกรณีหน้าเว็บไม่ล้ม (HTTP 200) และค่าที่กรอกไว้ยังอยู่ในฟอร์ม

## Lab 03 Submission

- Repository: https://github.com/gamewatcharin53-cyber/BJT-DC-Bias-Web-App
- Commit SHA: `79a5d73a9f6999bf88c0906aa858f8576b13b1cb`
- AI-assisted: ร่างโค้ดโหมด Fixed/Emitter (`dc_bias.py`), mode dispatch และ validation (`app.py`), ฟอร์มเลือกโหมด/CSS, เอกสาร README/validation/reflection และช่วยตรวจ A1–A5 ผ่าน browser
- Student verification: รัน `python -m unittest discover -s tests -v` ได้ 25 tests OK, ตรวจสมการ Fixed/Emitter ด้วยการคำนวณอิสระ, ทดลองกรอก A1–A5 บนหน้าเว็บเอง, ตรวจว่าโหมด Voltage Divider ยังให้ผลและแผนผังวงจรเหมือน Lab 02

---

## Lab 04 — BJT Amplifier Simulator v1 (ngspice จริง)

### วงจรอ้างอิงและ BJT model

เพิ่มเฉพาะ **CE Voltage Divider หนึ่งวงจร** (ไม่มี circuit editor):

```
VCC vcc 0 12
R1 vcc b 100k       R2 b 0 22k
RC vcc c 2.2k       RE e 0 1k
Q1 c b e QCE_NPN
CIN in b 10u        COUT c out 10u
RL out 0 10k
VSIG in 0 DC 0 AC 1 SIN(0 10m 1k)
```

BJT model ที่เลือกเอง (ไม่มี Starter Kit จากอาจารย์ในเครื่อง) — เขียนไว้ใน
netlist ทุกครั้ง จึงรันซ้ำได้โดยไม่พึ่ง library:

```
.model QCE_NPN NPN(IS=2e-15 BF=100 VAF=100 RB=10 RC=1 RE=0 CJE=5p CJC=2p TF=0.4n TR=100n)
```

| พารามิเตอร์ | ค่า | หมายเหตุ |
|---|---|---|
| `IS` | 2e-15 A | saturation current |
| `BF` | 100 | forward beta (ตรงกับ β ของ Lab 3) |
| `VAF` | 100 V | Early voltage |
| `RB`, `RC`, `RE` | 10 Ω, 1 Ω, 0 Ω | series resistance ของทรานซิสเตอร์ |
| `CJE`, `CJC` | 5 pF, 2 pF | junction capacitance |
| `TF`, `TR` | 0.4 ns, 100 ns | transit time |

> นี่คือ **model ที่เลือกสำหรับ Lab 04** ไม่ใช่ข้อมูลจาก instructor starter kit
> ผล SPICE จึงไม่บังคับให้ตรงกับผล analytical ทุกหลัก (ดูตารางเปรียบเทียบใน validation)

### สาม analysis-mode

| Mode | Directive ใน netlist | สิ่งที่ parse จาก log |
|---|---|---|
| DC | `.op` | `Node Voltage` ของ b/e/c + block `device q1` (ic, ib, vbe) → VB, VE, VC, VCE, IC, IB, VBE |
| AC | `.ac dec 20 1 10Meg` + `.print ac vdb(out) vp(out) vdb(in) vp(in)` | frequency, `gain_db = vdb(out) − vdb(in)`, `phase = vp(out) − vp(in)` (แปลง radian→degree) |
| Transient | `.tran` 5 รอบสัญญาณ 200 steps/รอบ + `.print tran v(in) v(out)` | time(ms), vin/vout(V), peak, gain ที่วัดได้, ทิศทางเฟส |

**จุดวัด Vin:** โหนด `in` ก่อน `Cin` (AC source = 1 V, 0°) — Gain ทุกตัวคือ
`Vout/Vin` ตามจุดนี้ ไม่ใช่ `Vout/VB` จึงไม่สับสนกับ small-signal gain ที่ base

**Cutoff:** หา −3 dB เทียบ midband gain จากจุดจริง; ถ้า sweep ไม่ครอบจุดตัด
จะแสดง `not determined in sweep range` (ไม่สร้างตัวเลขขึ้นเอง)

### ตัวอย่างผลที่ได้จริงจาก ngspice 41 (input ตาม fixture)

| Mode | ผลที่อ่านได้ |
|---|---|
| DC | VB 1.9551 V · VE 1.2544 V · VC 9.2658 V · VCE 8.0114 V · IC 1.2436 mA · IB 11.5886 µA · VBE 0.7006 V |
| AC | midband 4.854 dB (1.749×) · phase @1 kHz ≈ −179.87° · fL ≈ 1.82 Hz · fH `not determined in sweep range` |
| Transient | Vin peak 9.99 mV · Vout peak 17.47 mV · \|gain\| 1.749× · inverted (~180°) · time 0–5 ms (208 samples) |

ตัวเลขด้านบนเป็น **record of one real run** สำหรับตรวจซ้ำ ไม่ได้ถูกฝังในโค้ด —
ค่าที่แสดงในหน้าเว็บคำนวณจาก log ของรันนั้น ๆ ทุกครั้งที่กด Run

### การแปลงหน่วยและความปลอดภัย

- ฟอร์มรับ kΩ / µF / mV / kHz → `app.py` แปลงเป็น Ω / F / V / Hz ก่อนส่งเข้า engine
- `validate_inputs()` ตรวจ finite และช่วง (เช่น RE > 0, amp 0.1–100 mV) ก่อนสร้าง netlist
- `subprocess.run([exe, "-b", "-o", log, cir], cwd=tempdir, timeout=45, shell=False)`
  — ไม่ใช้ `shell=True`, แยก working directory ทุกรอบ, ไม่ echo ข้อความจากฟอร์มเข้า command
- ถ้า return code ≠ 0, log ว่าง, ไม่มี marker ของ analysis หรือ parse ไม่ได้ →
  แสดง **ERROR** และ **ไม่มีตาราง/กราฟเก่าค้างอยู่**

### แยกผล SPICE กับ Analytical

หน้า DC แสดงสองตารางแยกกันเสมอ:

1. **SPICE Results** — ค่าจาก ngspice 41 + model `QCE_NPN` + netlist จริง
2. **Analytical Reference** — ค่าจาก `dc_bias.py` (Forward-Active, β=100, VBE=0.7 V คงที่)

เช่น Q-Point อ้างอิง: SPICE IC = 1.2436 mA, VCE = 8.0114 V;
Analytical IC = 1.230 mA, VCE = 8.052 V — ต่างกันเพราะสมมติฐานของแต่ละโมเดล
(hard-coded ค่าเดิมของ Lab 3 ยังอยู่ใน `tests/test_dc_bias.py` และยังผ่าน)

### สิ่งที่ยังไม่ทำตามขอบเขตที่เลือก

- ไม่รัน browser acceptance B1–B8 ด้วย Playwright MCP → บันทึก `NOT RUN` ใน `docs/validation.md`
- ไม่รัน Impeccable / ไม่เก็บ screenshot → ไม่มีหลักฐานก่อน/หลัง UI
- ไม่ commit/push Lab 04 (ผู้ใช้เป็นคน commit ผ่าน GitHub Desktop)

รายละเอียดวิธีตรวจและผลจริงอยู่ใน [`docs/validation.md`](docs/validation.md)
