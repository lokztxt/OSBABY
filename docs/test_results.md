# Simulation Test Results — Phase 1

วันที่ทดสอบ: 2026-12-21

**ประเภทหลักฐาน: PC-SIM เท่านั้น** — ไม่ใช่ผลการทดสอบบน Raspberry Pi 3

| ID | การทดสอบ | ผลลัพธ์จริง | สถานะ |
|---|---|---|---|
| SIM-P1-01 | เข้า WSL เป็นผู้ใช้ปกติ | `whoami=signlab`, uid 1000, groups `sudo adm audio video` | ผ่าน (simulation) |
| SIM-P1-02 | ตรวจ OS/สถาปัตยกรรม | Ubuntu 24.04.5 LTS, `x86_64`, kernel WSL2 6.18.58.1 | บันทึกแล้ว; ไม่ใช่ aarch64 |
| SIM-P1-03 | systemd เป็น PID 1 | `ps -p 1 -o comm=` = `systemd`; state = `running` | ผ่าน (simulation) |
| SIM-P1-04 | ติดตั้งเครื่องมือ Phase 1.6 | git, python3/pip/venv, htop, v4l-utils, alsa-utils, fswebcam, espeak-ng, ffmpeg พบครบ | ผ่าน (simulation) |
| SIM-P1-05 | SSH key login | จาก Windows เข้า WSL พอร์ต 2222 สำเร็จ ได้ `SSH_SIM_OK` | ผ่าน (simulation) |
| SIM-P1-06 | Password SSH ถูกปิด | พบ `passwordauthentication no`; บังคับใช้ password ถูกปฏิเสธ publickey | ผ่าน (simulation) |
| SIM-P1-07 | ฟื้นตัวหลัง WSL terminate/start | เรียก WSL ใหม่แล้ว `ssh.service=active`, SSH key login สำเร็จ | ผ่าน (simulation เท่านั้น) |
| SIM-P1-08 | Baseline และ logging | ได้ [evidence/phase1_baseline.txt](evidence/phase1_baseline.txt) timestamp 19:23:15 | ผ่าน (simulation) |
| SIM-P1-09 | สังเคราะห์เสียงไทย eSpeak NG | WAV 1.323991 s, 58,432 bytes, eSpeak exit 0 | ผ่านเฉพาะการสร้างไฟล์ |
| SIM-P1-10 | ALSA playback | `aplay -l` = no soundcards found | **ยังทดสอบไม่ได้ใน WSL** |
| SIM-P1-11 | USB camera / V4L2 | `/dev/video0` ไม่มี; v4l2-ctl เปิดไม่ได้ | **ยังทดสอบไม่ได้ใน WSL** |
| SIM-P1-12 | อุณหภูมิ/throttling ของ Pi | ไม่มี `vcgencmd`, `/dev/vchiq`; อ่านค่าไม่ได้ | **ต้องทำบน Pi จริง** |
| SIM-P1-13 | SD image backup | ยังไม่ได้ export snapshot WSL; ยังไม่มีความหมายเทียบเท่า SD image ของ Pi | ยังไม่ทำ |
| SIM-P1-14 | SSH key จาก WSL ไปยัง sshd ใน WSL | คัดลอก key เข้า Linux home สิทธิ์ 600 แล้ว `ssh signlab-local` ได้ `SSH_ALIAS_OK` | ผ่าน (simulation) |

## ข้อสรุป

การซ้อม Phase 1 ส่วน OS พื้นฐานและ SSH key ทำได้จริงบนเครื่องนี้ และได้หลักฐานครบว่า
คำสั่งใดได้ผลอย่างไร ค่าใดยังขาด

**ยังไม่ถือว่าผ่าน Acceptance Criteria ของ Phase 1 ตัวจริง** เพราะยังขาด aarch64,
กล้องจริง, เสียงออกลำโพงจริง, `vcgencmd`, และ SD image backup ของบอร์ด

---

# Simulation Test Results — Phase 2 Smoke Test

วันที่ทดสอบ: 2026-12-21

**ประเภทหลักฐาน: PC-SIM เท่านั้น** — เป็นการทดสอบว่า MediaPipe Tasks API ทำงานบนเครื่องนี้ได้
ไม่ใช่การทดสอบความแม่นยำในการจำแนกท่ามือ และไม่ใช่ benchmark ของ Raspberry Pi 3

## สภาพแวดล้อม

- Ubuntu 24.04.5 LTS บน WSL2, `x86_64`
- venv: `/home/signlab/venvs/sign2speech`
- Python 3.12.3
- MediaPipe 1.5.0, OpenCV 5.1.0, NumPy 2.5.5, scikit-learn 1.10.0
- โมเดล `hand_landmarker.task` SHA-256 `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`
- ภาพทดสอบทางการ `woman_hands.jpg` SHA-256 `70cbeb38e198c9862202e0979c21a99b40ca980d3e7b250176c85b1636a40f12`

## ผลลัพธ์

| ID | การทดสอบ | ผลลัพธ์จริง | สถานะ |
|---|---|---|---|
| SIM-P2-01 | venv และ import แพ็กเกจ | `pip check` = No broken requirements; import ได้ครบ รวมถึง `mp.tasks.vision.HandLandmarker` | ผ่าน (PC-SIM) |
| SIM-P2-02 | Tasks API รันกับภาพมือตัวอย่าง | `num_hands=2` ตรวจได้ 2 มือ มือละ 21 landmarks | ผ่าน (PC-SIM) |
| SIM-P2-03 | ค่า handedness ที่โมเดลรายงาน | hand 0 = Left score 0.936; hand 1 = Right score 0.962 | บันทึกไว้; ยังไม่ยืนยันทางกายวิภาค |
| SIM-P2-04 | ภาพสีดำไม่มีมือ | คืนค่า `[]` ไม่มี detection | ผ่าน (PC-SIM) |
| SIM-P2-05 | `num_hands=1` กับภาพสองมือ | คืน 1 detection 21 landmarks | ผ่าน (PC-SIM) |
| SIM-P2-06 | VIDEO mode timestamp | เรียกโดยไม่มี timestamp ถูกปฏิเสธ; timestamp เพิ่มขึ้นทำงานได้; timestamp ซ้ำถูกปฏิเสธ | ผ่าน (PC-SIM) |
| SIM-P2-07 | unittest ทั้งชุด | Ran 5 tests, OK | ผ่าน (PC-SIM) |
| SIM-P2-08 | ภาพ annotate landmarks | [evidence/phase2_smoke_hands.jpg](evidence/phase2_smoke_hands.jpg) | ผ่าน (PC-SIM) |
| SIM-P2-09 | FPS/latency/อุณหภูมิ/throttling ของ Pi 3 | ยังไม่ได้วัดบนบอร์ด | **ต้องทำบน Pi จริง** |

## ค่าเวลาที่วัดได้ (ใช้เฉพาะ PC-SIM)

จาก [evidence/phase2_smoke_landmarks.json](evidence/phase2_smoke_landmarks.json):

- model initialization ประมาณ 170.5 ms
- เรียกซ้ำกับภาพเดิม 5 ครั้งได้ 40.244, 39.760, 40.680, 41.482, 40.348 ms
- ค่ามัธยฐาน 40.348 ms ต่อการเรียกหนึ่งครั้งบน WSL x86_64

**ห้ามนำ 40.348 ms ไปแปลงเป็น FPS หรือใช้ผ่าน Decision Gate ของ Pi 3**
เพราะเป็นคนละ CPU, RAM, runtime และเป็นการรันภาพเดิมในโหมด IMAGE ไม่ใช่กล้องจริง

## ข้อสรุป

- สิ่งที่พิสูจน์แล้ว: ติดตั้งและเรียก MediaPipe Tasks API ได้, wrapper คืน 21 landmarks,
  จัดการกรณีไม่พบมือ, รับภาพ RGB ได้ และมี unit test คุมพฤติกรรมพื้นฐาน
- สิ่งที่ยังไม่ได้พิสูจน์: ความเร็วจากกล้องจริงบน Pi 3, ความร้อน, ความแม่นยำของท่ามือไทย
  และประสิทธิภาพเมื่อประมวลผลวิดีโอหลายเฟรม

---

# Simulation Test Results — Live Laptop Webcam (Windows host)

วันที่ทดสอบ: 2026-12-21

**ประเภทหลักฐาน: PC-SIM-LIVE-WEBCAM** — ใช้กล้องโน้ตบุ๊กจริงบน Windows x86_64
แต่ไม่ใช่กล้องบน Raspberry Pi และไม่ใช่ผลความแม่นยำท่ามือไทย

## การเตรียม Windows runtime

- Windows Python 3.12.14 (bundled runtime) สร้าง venv แยกที่ `C:\Users\User\venvs\sign2speech-win`
- ติดตั้ง mediapipe 1.5.0, opencv-python 5.1.0.95, numpy 2.5.5 สำเร็จ
- `tools/webcam_hand_check.py` เปิดกล้องด้วย OpenCV VideoCapture index 0 backend DirectShow
- ไม่บันทึกวิดีโอหรือเสียง เก็บเฟรมใน memory และเขียนเฉพาะภาพนิ่ง annotate เมื่อตรวจพบมือ

## ผล attempt 1 — ยังไม่มีมือในเฟรม (19:49)

| ID | การทดสอบ | ผลลัพธ์จริง | สถานะ |
|---|---|---|---|
| SIM-CAM-01 | เปิดกล้องโน้ตบุ๊กจาก Windows Python | `CAMERA_OPEN backend=dshow requested=640x480 reported=640x480` | ผ่าน |
| SIM-CAM-02 | อ่านเฟรมต่อเนื่อง 45 วินาที | frames_read=668, read_failures=0, observed=45.579 s | ผ่านด้านการอ่านภาพ |
| SIM-CAM-03 | ตรวจหามือจริงจากกล้อง | frames_with_hand=0, hand_confirmed=false | ยังไม่ยืนยันใน attempt 1 — ไม่มีมือในมุมมอง |
| SIM-CAM-04 | ภาพที่บันทึก | ไม่มี annotated still เพราะไม่พบมือ; ไม่มีการบันทึกวิดีโอ/เสียง | เป็นไปตามออกแบบ |

หลักฐาน: [evidence/webcam_hand_check.json](evidence/webcam_hand_check.json) (captured_at 19:49:28 +0700)

## ค่าเวลาของ attempt 1 (Windows PC เท่านั้น)

- inference_ms_median = 18.973 ms, p95 = 33.925 ms จาก 668 การเรียก
- อัตราลูปที่ตรวจประมาณ 668/45.579 = 14.66 เฟรมต่อวินาที รวมเวลาเปิดกล้อง ~5 วินาทีแรก
- **ห้ามใช้ค่าเหล่านี้เป็น FPS หรือ latency ของ Raspberry Pi 3**

## ผล attempt 2 — ตรวจพบมือจริง (20:03:51)

ผู้ใช้ขยับให้ฝ่ามือข้างเดียวเข้าอยู่ในกรอบกล้อง แล้วรัน `tools/webcam_hand_check.py`
ด้วย `--seconds 30 --num-hands 1` อีกครั้ง

| ID | การทดสอบ | ผลลัพธ์จริง | สถานะ |
|---|---|---|---|
| SIM-CAM-05 | เปิดกล้องและรับเฟรม | backend=dshow, 640×480, frames_read=4, read_failures=0 | ผ่าน |
| SIM-CAM-06 | ตรวจหามือต่อเนื่อง 3 เฟรม | frames_with_hand=3, hand_confirmed=true | **ผ่าน (PC-SIM-LIVE-WEBCAM)** |
| SIM-CAM-07 | จำนวน landmarks | landmark_count=21 จากมือจริงหน้ากล้อง | **ผ่าน** |
| SIM-CAM-08 | handedness ที่โมเดลรายงาน | `Left`, score 0.92345 | บันทึกตามโมเดล; ยังไม่ยืนยันทางกายวิภาค |
| SIM-CAM-09 | ภาพ annotate | [evidence/webcam_hand_check.jpg](evidence/webcam_hand_check.jpg) | ผ่าน; มีใบหน้าผู้ใช้ จึงเก็บในเครื่องไม่ commit |

**สรุป attempt 2:** กล้องโน้ตบุ๊กจริง + Windows Python + MediaPipe 1.5.0 ตรวจจับมือและคืน
21 landmarks ได้สำเร็จภายในเวลาที่สังเกต 1.137 วินาที (รวมการ initialization ครั้งแรก)
ยังไม่มีการบันทึกวิดีโอหรือเสียง

**ข้อจำกัดสำคัญ**

- นี่คือการตรวจพบมือ/landmarks ไม่ใช่การรู้จำท่ามือไทย และไม่ใช่ผล FPS ของ Raspberry Pi 3
- ค่า handedness เป็นเพียง label ที่โมเดลรายงาน ยังต้องตรวจกับข้อมูลจริงก่อนออกแบบกฎพลิกแกน x
- ภาพหลักฐานจากกล้องมีข้อมูลไบโอเมตริก (ใบหน้า) จึงไม่ควร commit หรือส่งต่อโดยไม่จำเป็น
- ยังไม่ได้ทดสอบ VIDEO mode ต่อเนื่องกับกล้องจริงใน attempt นี้; โค้ดใช้ IMAGE mode รายเฟรม
