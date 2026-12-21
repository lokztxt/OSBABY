# Sign2Speech — Simulation Lab

โครงงานต้นแบบระบบรับรู้ท่ามือไทยแบบคงที่ แล้วแปลงเป็นข้อความและเสียงพูดบน Raspberry Pi 3
ห้องทดลองนี้ใช้ **ซ้อมขั้นตอนตั้งแต่ Phase 1 บนคอมพิวเตอร์เครื่องนี้ก่อน** โดยยังไม่ต้องมีบอร์ด Pi 3

> **สำคัญ:** ตัวเลข FPS, latency, CPU, RAM, อุณหภูมิ และผลทดสอบฮาร์ดแวร์จากเครื่องนี้เป็น
> **PC simulation เท่านั้น** ห้ามนำไปกรอกเป็นผลการทดสอบของ Raspberry Pi 3

## สถานะปัจจุบัน (2026-12-21)

| รายการ | สถานะ |
|---|---|
| Linux lab บน WSL2 (Ubuntu 24.04.5 LTS, x86_64) | พร้อมใช้ |
| ผู้ใช้ปกติ `signlab` มีกลุ่ม `sudo, adm, audio, video` | พร้อมใช้ |
| systemd เป็น PID 1 | พร้อมใช้ |
| SSH key login จาก Windows → WSL พอร์ต 2222 | ทดสอบผ่าน |
| Git, Python venv/pip, htop, v4l-utils, ALSA utils, fswebcam, eSpeak NG, FFmpeg | ติดตั้งแล้ว |
| กล้องและลำโพงจริงภายใน WSL | **ยังไม่ผ่าน — WSL ไม่เห็นอุปกรณ์** ต้องจำลองด้วยไฟล์วิดีโอ/เสียง และทดสอบจริงบน Pi |
| Phase 2: MediaPipe Hand Landmarker smoke test บน PC | ผ่าน — ภาพตัวอย่างทางการ 2 มือ ได้มือละ 21 landmarks |
| กล้องโน้ตบุ๊กผ่าน Windows Python (คนละตัวกับ WSL) | **ผ่าน** — พบมือจริงต่อเนื่อง 3 เฟรม ได้ 21 landmarks; ภาพ annotate เก็บไว้ในเครื่องแต่ไม่ commit |
| Phase 2: benchmark FPS/อุณหภูมิบน Pi 3 | **ยังไม่ได้ทำ — ต้องรอฮาร์ดแวร์จริง** |

ดูรายละเอียดความจำลองได้/ไม่ได้ที่ [docs/simulation_guide.md](docs/simulation_guide.md)
และผลการตรวจล่าสุดที่ [docs/test_results.md](docs/test_results.md)

## วิธีการเข้า lab

เปิด PowerShell หรือ Windows Terminal แล้วรัน:

```powershell
wsl -d Ubuntu-24.04
```

จะเข้าสู่ระบบในชื่อผู้ใช้ `signlab` รหัสผ่าน sudo ของแล็บนี้คือ `signlab` (ใช้เฉพาะ WSL
เครื่องนี้เท่านั้น ไม่ใช่รหัสของ Raspberry Pi จริง) จากนั้นเข้าโฟลเดอร์โปรเจกต์:

```bash
cd /mnt/c/Users/User/Documents/deepseek-harness/default-workspace/sign2speech
```

ทดสอบ SSH key จาก **Windows PowerShell** (ไม่ต้องใช้รหัสผ่าน):

```powershell
ssh -p 2222 -i "$env:USERPROFILE\.ssh\signlab_ed25519" signlab@127.0.0.1
```

ถ้าอยู่ใน **WSL bash** ให้ใช้ key ที่คัดลอกไว้ใน Linux home แล้วเรียก alias ที่ตั้งไว้:

```bash
ssh signlab-local
```

หรือระบุเอง:

```bash
ssh -p 2222 -i ~/.ssh/signlab_ed25519 signlab@127.0.0.1
```

> `$env:USERPROFILE` เป็นไวยากรณ์ของ PowerShell เท่านั้น ห้ามนำไปวางใน WSL bash
> เพราะ bash จะไม่ขยายค่านี้และจะหาไฟล์ไม่พบ

หยุด lab ชั่วคราวได้โดยไม่ลบข้อมูล:

```powershell
wsl --terminate Ubuntu-24.04
```

## ลองรัน MediaPipe smoke test ด้วยตัวเอง

ใน WSL bash:

```bash
source /home/signlab/venvs/sign2speech/bin/activate
cd /mnt/c/Users/User/Documents/deepseek-harness/default-workspace/sign2speech
python tools/smoke_hand_landmarker.py 2>/tmp/mediapipe_info.log
```

ผลลัพธ์ที่คาดหวัง: `hands_detected=2` และแต่ละมือมี `landmarks=21`
ภาพที่วาดโครงมือแล้วอยู่ที่ [docs/evidence/phase2_smoke_hands.jpg](docs/evidence/phase2_smoke_hands.jpg)
ข้อความ `INFO:` ของ MediaPipe ที่ส่งออก stderr เป็นเพียง log ปกติ ไม่ใช่ error

## ทดสอบกับกล้องโน้ตบุ๊กสด

WSL มองไม่เห็น `/dev/video0` แต่ Windows Python ใช้กล้องโน้ตบุ๊กได้โดยตรง
สร้าง venv ฝั่ง Windows ไว้ที่ `C:\Users\User\venvs\sign2speech-win` แล้วรันจาก **Windows PowerShell**:

```powershell
cd C:\Users\User\Documents\deepseek-harness\default-workspace\sign2speech
& C:\Users\User\venvs\sign2speech-win\Scripts\python.exe tools\webcam_hand_check.py --seconds 15
```

โปรแกรมจะไม่บันทึกวิดีโอหรือเสียง เก็บเฟรมในหน่วยความจำ และบันทึกภาพนิ่งที่วาด landmarks เฉพาะเมื่อพบมือ
ผลล่าสุดดูที่ [docs/evidence/webcam_hand_check.json](docs/evidence/webcam_hand_check.json)
ภาพ annotate จากกล้องมีใบหน้าผู้ใช้ จึงเก็บไว้ในเครื่องเท่านั้นและถูก ignore ไม่ commit ลง Git

## โครงสร้าง

```text
sign2speech/
├── README.md
├── docs/
│   ├── simulation_guide.md   # แผนจำลองราย Phase และขอบเขตความจริง
│   ├── setup_log.md          # บันทึกสิ่งที่ตั้งค่าจริงในแล็บ
│   ├── decisions.md          # decisions / assumptions
│   ├── test_results.md       # ผลทดสอบ simulation
│   └── evidence/             # หลักฐานจากคำสั่งจริง
├── tools/sim/                # สคริปต์สำหรับห้องทดลอง PC
├── tools/smoke_hand_landmarker.py
├── tools/download_models.sh
├── tools/webcam_hand_check.py # กล้องสดผ่าน Windows Python
├── src/hand_tracker.py       # MediaPipe Tasks API wrapper พร้อมย้ายไปใช้บน Pi
├── tests/                    # unittest + ภาพตัวอย่างขนาดเล็ก
├── systemd/
├── models/                   # ไม่เก็บไฟล์โมเดลใน Git; ดาวน์โหลดด้วย tools/download_models.sh
├── data/{raw,processed,audio}/
├── requirements-sim-pc.txt   # เวอร์ชันที่ใช้ได้จริงใน WSL; ไม่ใช่ชุดสำหรับ Pi
└── requirements-sim-windows-camera.txt # เวอร์ชันของ Windows venv สำหรับกล้องโน้ตบุ๊ก
```

## กติกาของห้องจำลอง

1. แยกผล **PC-SIM** กับ **PI-ACTUAL** เสมอ
2. ซ้อมคำสั่ง ตรรกะ และการเขียน log ได้บนคอม แต่ค่าที่ใช้ตัดสินใจ Go/No-Go ต้องวัดบน Pi 3 จริง
3. อย่าใช้ข้อมูล landmark สังเคราะห์เพื่ออ้างความแม่นยำของโมเดลจริง
4. ไฟล์สำคัญ เช่น SD image, วิดีโอดิบ และ private key ไม่ commit ลง Git
