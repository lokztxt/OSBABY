# คู่มือจำลองการทำงานตั้งแต่ Phase 1 บนคอมพิวเตอร์เครื่องนี้

อัปเดต: 2026-12-21

## 1. คำตอบสั้น ๆ

ทำได้ และคุ้มค่าที่จะทำ เพราะงานส่วนใหญ่ของโปรเจกต์เป็นงานซอฟต์แวร์ที่ทดสอบบน Linux x86_64 ได้
แต่ต้องเข้าใจว่าสิ่งที่ได้คือ **การซ้อมวิธีทำงานและตรวจตรรกะ** ไม่ใช่การพิสูจน์ว่าระบบจะผ่านบน
Raspberry Pi 3

ห้องทดลองที่ตั้งไว้คือ:

- Windows 11 Home 64-bit, Intel Core i7-7700HQ (4 คอร์/8 เธรด), RAM ประมาณ 12 GB
- Ubuntu 24.04.5 LTS (Noble), x86_64 ทำงานบน WSL2
- systemd เป็น PID 1, ผู้ใช้ปกติ `signlab`, รหัสผ่าน sudo สำหรับแล็บคือ `signlab`
- SSH key login ผ่านพอร์ต 2222 (ไม่ใช่พอร์ต 22 เหมือน Pi จริง)

## 2. สามระดับของห้องทดลอง

| ระดับ | ทำอะไรได้ | ใช้ตัดสินอะไรไม่ได้ |
|---|---|---|
| A. Linux lab ใน WSL2 | คำสั่ง OS, ผู้ใช้/กลุ่ม, venv/pip, systemd unit, journalctl, SSH key, Python pipeline, การเขียน log | FPS/อุณหภูมิ/การใช้ RAM แบบ Pi, กล้อง V4L2 และเสียง ALSA จริง, การบูตจาก SD |
| B. Functional lab บน PC | รัน MediaPipe/OpenCV/scikit-learn กับไฟล์ภาพหรือวิดีโอ, ทดสอบ features, state machine, การเทรนด้วยข้อมูลนำร่อง, เล่นเสียงจากไฟล์ | ห้ามนำ accuracy จากข้อมูลสังเคราะห์หรือ latency จาก PC ไปอ้างเป็นผลของระบบจริง |
| C. Pi 3 จริงเท่านั้น | Decision Gate FPS, thermal throttling, `/dev/video0`, `/dev/snd`, กำลังไฟ, กล้องหลุด, บูตจริง, systemd บนบอร์ด, เวลาต่อเสียงผ่านลำโพง | ต้องทำซ้ำทั้งหมดเมื่อได้บอร์ด |

## 3. แผนจำลองราย Phase

| Phase | จำลองบนคอมได้ | ต้องเก็บไว้ทำบน Pi จริง |
|---|---|---|
| 1. ติดตั้ง OS/Config | ติดตั้งแพ็กเกจ, ตั้งผู้ใช้/กลุ่ม, เรียนคำสั่ง baseline, ตั้ง SSH key, ทดสอบ systemd และการเขียน setup log | flash Raspberry Pi OS Lite 64-bit, Wi-Fi, hostname, `raspi-config`, `vcgencmd`, swap, กล้อง/เสียงจริง, สำรอง SD image |
| 2. MediaPipe + benchmark | ทดสอบว่าโค้ดใช้ Tasks API ได้, รันกับภาพ/วิดีโอตัวอย่าง, วัดเฉพาะ "PC-SIM" | FPS inference บน Pi 3, อุณหภูมิ/throttling, การเลือก 640×480 vs 320×240 และ frame skip เพื่อผ่าน Decision Gate |
| 3. เก็บข้อมูล | เตรียม `labels.json`, CSV schema, `collect_data.py`, ทดสอบกับวิดีโอ/landmark จำลอง, ตรวจ NaN/สมดุล | เก็บ landmark จากมือคนจริงหลายคน/แสง/ระยะ/ฉากหลัง และคลาส `none` จริง |
| 4. เทรนโมเดล | เขียน `features.py`, `train.py`, `evaluate.py`, ทดสอบ leave-one-person-out และ confusion matrix ด้วยข้อมูลนำร่อง | ยืนยัน accuracy กับคนที่ไม่เคยเห็น, วัด predict latency และขนาดโมเดลบน Pi จริง |
| 5. Capture → ข้อความ | รัน pipeline ด้วยไฟล์วิดีโอ, unit test state machine, ทดสอบ config/log/graceful shutdown | กล้องจริง, FPS จริง, ความหน่วงรวม, การวางมือแล้วไม่เด้ง |
| 6. TTS + รวมระบบ | สร้างไฟล์เสียงไทยล่วงหน้า, ตรวจไฟล์/คิว/การไม่บล็อกลูป, ทดสอบกับเสียงหรือไฟล์ | เล่นออกลำโพง 3.5 mm จริง, วัดเวลาจนเสียงเริ่มดัง, ปิด Wi-Fi แล้วรีบูตออฟไลน์จริง |
| 7. systemd + OS experiments | ทดสอบ unit ของระบบจำลอง, `enable/start/stop/restart`, `journalctl`; ซ้อมวิธีวัด | reboot จริง, kill แล้วฟื้นตัวบนบอร์ด, camera release, nice/taskset, memory/swap, เวลาบูต และตัวเลขทั้งหมดในรายงาน |
| 8. ทดสอบระบบ | ซ้อมตารางทดสอบกับวิดีโอ, ทดสอบซอฟต์แวร์ซ้ำได้, เตรียมสคริปต์บันทึกผล | ทุกค่าที่อ้างในรายงาน, การทดสอบกับผู้ใช้จริง, ออฟไลน์, ความร้อน, ความเสถียรระยะยาว |
| 9. ส่วนเพิ่ม | ต้นแบบหน้าเว็บมอนิเตอร์หรือฟีเจอร์เพิ่มเติมด้วยข้อมูลจำลอง | ผลวัดทรัพยากรและผลกับผู้ใช้จริงก่อนส่ง |
| 10. รายงาน/สไลด์ | ร่างจาก log จริงของ simulation และทำช่องว่างที่ต้องไปเก็บข้อมูลบน Pi; ซ้อมอธิบายขั้นตอน | ผลการทดลองจริงทั้งหมด; ห้ามส่งตาราง PC-SIM ในชื่อผล Pi |

## 4. สิ่งที่พิสูจน์แล้วในแล็บนี้

- Ubuntu 24.04.5 LTS x86_64 บน WSL2 ทำงานด้วย systemd 255
- ผู้ใช้ `signlab` อยู่ในกลุ่ม `sudo`, `adm`, `audio`, `video`
- ติดตั้ง Git 2.43, Python 3.12.3, pip, htop, v4l-utils, alsa-utils, fswebcam,
  eSpeak NG 1.51, FFmpeg 6.1.1 แล้ว
- SSH key login จาก Windows ไปยัง WSL สำเร็จ และ login ด้วยรหัสผ่านถูกปฏิเสธ
- หลัง `wsl --terminate` แล้วเปิดใหม่ systemd เริ่ม `ssh.service` ได้และ key login ยังใช้ได้
- `espeak-ng -v th` สร้างไฟล์ WAV ภาษาไทยได้ (ไฟล์ทดสอบ 1.32 วินาที) แต่ซอฟต์แวร์ไม่พบ sound card
- `/dev/video0` ไม่มี, `aplay -l` ไม่พบ sound card, `vcgencmd` ไม่มี — เป็นข้อจำกัดที่คาดไว้ของ WSL

**เพิ่มเมื่อ Phase 2 simulation:** สร้าง venv ที่ `/home/signlab/venvs/sign2speech`,
ติดตั้ง MediaPipe 1.5.0 / OpenCV 5.1.0 / NumPy 2.5.5 / scikit-learn 1.10.0 สำเร็จ
และรัน Hand Landmarker กับภาพตัวอย่างทางการได้ 2 มือ มือละ 21 landmarks
พร้อม unit tests ผ่าน 5 รายการ ดู [test_results.md](test_results.md) และ
[evidence/phase2_smoke_hands.jpg](evidence/phase2_smoke_hands.jpg)

สิ่งที่ยังไม่ได้พิสูจน์จากสิ่งนี้: ความเร็วหรือความร้อนบน Pi 3, การทำงานกับกล้องหรือวิดีโอจริง,
ความแม่นยำของท่ามือไทย และ handedness ทางกายวิภาค

หลักฐานดิบ: [evidence/phase1_baseline.txt](evidence/phase1_baseline.txt)

## 5. ความต่างจาก Raspberry Pi ที่ต้องระวัง

| หัวข้อ | WSL บนคอมนี้ | Pi 3 จริง |
|---|---|---|
| CPU สถาปัตยกรรม | x86_64 4 คอร์/8 เธรด | ARMv8-A (aarch64) Cortex-A53 4 คอร์ |
| OS | Ubuntu 24.04.5, Python 3.12.3 | เป้าหมายตามแผน Raspberry Pi OS Lite 64-bit Bookworm, Python มักเป็น 3.11 |
| RAM ที่เห็น | ประมาณ 5.7 GiB จากที่ WSL จัดสรร | 1 GB ทั้งเครื่อง |
| systemd | ทำงานได้ แต่ประสบการณ์ boot/power ต่างจากบอร์ด | เป็นเป้าหมายการทดลอง OS จริง |
| กล้อง | ไม่มี `/dev/video0`; ใช้ไฟล์วิดีโอแทน | USB webcam ผ่าน V4L2 |
| เสียง | ไม่มี playback device; สร้างไฟล์เสียงได้ | ลำโพง 3.5 mm ผ่าน ALSA |
| อุณหภูมิ/throttle | อ่านไม่ได้ | `vcgencmd measure_temp`, `vcgencmd get_throttled` |

**เพิ่มเติมจากการทดลองกล้องสด:** WSL ยังมองไม่เห็นกล้อง แต่ Windows Python บนเครื่องเดียวกัน
เปิดกล้องโน้ตบุ๊กได้ที่ 640×480 ผ่าน DirectShow และใช้ `HandTracker` ตัวเดียวกันได้
ต่อมาเมื่อผู้ใช้วางฝ่ามือเข้ากล้อง ระบบตรวจพบมือต่อเนื่อง 3 เฟรมและคืน 21 landmarks ได้จริง
(PC-SIM-LIVE-WEBCAM; ยังไม่ใช่การรู้จำท่ามือไทยหรือผลของ Pi 3)
ดังนั้น functional lab จึงมีสองเส้นทาง: ไฟล์ภาพ/วิดีโอใน WSL และกล้องสดผ่าน Windows helper
ผลจากกล้องโน้ตบุ๊กยังคงเป็น PC-SIM-LIVE-WEBCAM ไม่ใช่ผลของ Raspberry Pi 3

ดังนั้นคำสั่งที่ใช้ดูแลซอฟต์แวร์ส่วนใหญ่จะคล้ายกัน แต่ **อย่าคัดลอกเวอร์ชันแพ็กเกจจาก WSL ไป pin
บน Pi โดยไม่ติดตั้งและทดสอบจริง** และควรเก็บ `requirements.txt` จาก Pi จริงแยกจาก PC

## 6. ลำดับที่แนะนำต่อไป

1. Phase 1 simulation และ Phase 2 smoke test ผ่านแล้ว: ดูวิธีรันซ้ำใน [README.md](../README.md)
2. ขั้นต่อไปของ Phase 2 บน PC: ทำ `src/capture.py` ให้รองรับไฟล์วิดีโอ, ทดสอบการข้ามเฟรม,
   เขียน `tools/benchmark.py` โดยผลทุกแถวต้องติดป้าย PC-SIM และแยกจากผลของบอร์ด
3. พัฒนา pipeline ส่วนที่เหลือด้วยวิดีโอตัวอย่าง/ข้อมูล landmark นำร่อง โดยติดป้ายผลทุกตารางว่า PC-SIM
4. เมื่อได้บอร์ด: ทำ Phase 1 จริง → Phase 2 วัด FPS จริง → ตัดสินใจ Go/No-Go → จึงเก็บข้อมูลจริง

## 7. จะถือว่าจำลองสำเร็จจริงเมื่อไร

ไม่ได้วัดที่ "รันโค้ดผ่านบนคอม" แต่ต้องได้:

- โค้ดและ config ที่แยกส่วนฮาร์ดแวร์ออกจากตรรกะได้
- ชุดทดสอบที่รันซ้ำได้บน PC
- log ว่า PC-SIM วัดอะไร ได้ค่าเท่าไร และยังขาดอะไร
- รายการที่ต้องทำซ้ำหรือวัดบน Pi 3 จริงอย่างชัดเจน
