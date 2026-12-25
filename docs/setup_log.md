# Setup Log — Simulation Lab บนคอมพิวเตอร์

วันที่: 2026-12-21 (Asia/Bangkok)

> บันทึกนี้เป็นเหตุการณ์จริงบน **WSL2 Ubuntu x86_64** ไม่ใช่ Raspberry Pi 3
> ใช้เพื่อฝึกขั้นตอนของ Phase 1 และเป็นต้นแบบวิธีเขียน log สำหรับรายงาน

## S-001 ตรวจเครื่องก่อนเริ่ม

**สิ่งที่พบ**

- Windows 11 Home 64-bit รุ่น 10.0.26300
- Intel Core i7-7700HQ, 4 คอร์ 8 logical processors
- RAM ที่ระบบมองเห็นประมาณ 12 GB, ว่างประมาณ 6.4 GB ก่อนเริ่ม
- มี WSL2 version 3.0.5.0 และ Docker Desktop ติดตั้งอยู่แล้ว แต่ Docker daemon ไม่ได้ทำงาน
- Windows มองเห็นกล้อง HP Wide Vision HD และอุปกรณ์เสียงหลายรายการ
- Windows Python ที่เรียกผ่าน `python` เป็นเพียง app execution alias ยังไม่ใช่ Python จริง
  จึงเลือกใช้ Python ใน WSL สำหรับงาน Linux lab

**เหตุผล:** ต้องรู้ว่ามีอะไรให้ใช้จริงก่อนเลือกวิธีจำลอง

## S-002 ติดตั้ง Ubuntu 24.04 LTS สำหรับ WSL

**คำสั่งจาก Windows PowerShell**

```powershell
wsl --install --distribution Ubuntu-24.04 --no-launch
```

**ผลลัพธ์:** ติดตั้งสำเร็จ WSL เห็น distro `Ubuntu-24.04` เป็น WSL version 2

**เหตุผล:** ได้ Linux จริงที่มี systemd สำหรับฝึก Phase 1 และ Phase 7 โดยไม่ต้องแก้ Windows
หรือใช้สิทธิ์ administrator

**หมายเหตุ:** Ubuntu 24.04 เป็นเพื่อนบ้านของ Debian ไม่ใช่ Raspberry Pi OS Bookworm ตัวจริง

## S-003 สร้างผู้ใช้ปกติและตั้งค่า WSL

ทำใน WSL ด้วยสิทธิ์ root ครั้งเดียวตอนเตรียมเครื่อง:

```bash
useradd -m -s /bin/bash signlab
usermod -aG sudo,adm,video,audio signlab
echo 'signlab:signlab' | chpasswd
```

เพิ่มใน `/etc/wsl.conf`:

```ini
[boot]
systemd=true

[user]
default=signlab
```

**ผลลัพธ์:** `id signlab` ได้ uid 1000 และกลุ่ม `sudo, adm, audio, video`
หลัง terminate แล้วเข้าใหม่ `whoami` เป็น `signlab` และ `systemctl is-system-running` ได้ `running`

**เหตุผล:** Pi ควรทำงานด้วยผู้ใช้ปกติ ไม่ใช่ root และต้องอยู่ในกลุ่มอุปกรณ์ `video`/`audio`
ส่วนรหัสผ่าน `signlab` เป็นรหัสชั่วคราวของ lab เครื่องนี้เท่านั้น

## S-004 อัปเดตระบบและติดตั้งเครื่องมือพื้นฐาน

ทำใน WSL ด้วยสิทธิ์ root:

```bash
apt-get update
apt-get full-upgrade -y
apt-get install -y git python3-venv python3-pip htop v4l-utils alsa-utils \
  fswebcam espeak-ng ffmpeg openssh-server curl jq
```

**ผลลัพธ์:** ติดตั้งครบ `dpkg --audit` ไม่รายงานปัญหา หลัง restart systemd ทำงานปกติ

| เครื่องมือ | เวอร์ชันใน WSL |
|---|---|
| Ubuntu | 24.04.5 LTS (noble) |
| Git | 2.43.0 |
| Python | 3.12.3 |
| eSpeak NG | 1.51 |
| FFmpeg | 6.1.1-3ubuntu5 |
| systemd | 255 (255.4-1ubuntu8.19) |

**เหตุผล:** เป็นชุดเครื่องมือตามแผน Phase 1.6 ใช้ตรวจอุปกรณ์และเตรียมสร้างเสียงใน Phase ถัดไป

**ข้อควรระวัง:** คนละเวอร์ชันกับ Raspberry Pi OS Bookworm ที่คาดว่าจะได้ Python 3.11
ต้องจดเวอร์ชันจริงบน Pi แยกต่างหาก

## S-005 ตั้ง SSH key login สำหรับ lab

1. สร้าง key บน Windows เฉพาะ lab:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\signlab_ed25519" -C "sign2speech-lab"
```

2. คัดลอกเฉพาะ `.pub` ไปไว้ใน `/home/signlab/.ssh/authorized_keys` เจ้าของ `signlab:signlab` สิทธิ์ `600`
3. สร้าง `/etc/ssh/sshd_config.d/10-signlab-lab.conf`:

```text
Port 2222
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

4. ตรวจ config ด้วย `/usr/sbin/sshd -t` แล้ว `systemctl enable --now ssh`

**ข้อผิดพลาดที่พบและแก้:** รอบแรก `sshd -t` รายงาน `Missing privilege separation directory: /run/sshd`
จึงสร้างด้วย `install -d -m 755 -o root -g root /run/sshd` แล้วทดสอบใหม่สำเร็จ

**ผลลัพธ์:** `ssh.service` เป็น active, effective setting เป็น port 2222 และ password authentication no
ทดสอบจาก Windows ด้วย `ssh -p 2222 -i ... signlab@127.0.0.1` สำเร็จ ได้ `SSH_SIM_OK`
ส่วนการบังคับใช้ password ถูกปฏิเสธ `Permission denied (publickey)`

**เหตุผล:** ฝึกหลักการ key-based SSH และตรวจสอบค่าที่มีผลจริงด้วย `sshd -T`
แล็บใช้พอร์ต 2222 เพราะพอร์ต 22 บน Windows อาจชนกับบริการอื่น ส่วน Pi จริงใช้ค่าตามแผน

## S-006 เก็บ baseline และทดลองอุปกรณ์

รัน:

```bash
./tools/sim/phase1_baseline.sh
```

ผลลัพธ์เต็ม: [evidence/phase1_baseline.txt](evidence/phase1_baseline.txt)

**สรุป**

- `uname -m` = `x86_64` (ไม่ใช่ `aarch64`)
- PID 1 = `systemd`, systemd state = `running`
- RAM ที่ WSL เห็น 5.7 GiB, swap 2.0 GiB; เป็นค่าของ WSL VM ไม่ใช่ Pi 3
- กลุ่มผู้ใช้: `signlab adm sudo audio video`
- ไม่มี `/dev/video0`; `v4l2-ctl --list-devices` ตอบ Cannot open device
- ไม่มี ALSA playback device; `aplay -l` ตอบ no soundcards found
- ไม่มี `/dev/vchiq`, `vcgencmd`, `raspi-config`, `dphys-swapfile`
- จึงอ่านอุณหภูมิและ throttling แบบ Pi ไม่ได้

**Software-only TTS smoke test**

```bash
espeak-ng -v th -s 140 -w /tmp/signlab-audio-smoke/thai_smoke.wav 'สวัสดี'
ffprobe -v error -show_entries format=duration,format_name,size -of default=nw=1 /tmp/signlab-audio-smoke/thai_smoke.wav
```

ได้ WAV ความยาว 1.323991 วินาที ขนาด 58,432 ไบต์ แปลว่าสังเคราะห์เสียงไทยได้
แต่ไม่ได้แปลว่าได้ยินเสียงจากลำโพงจริง เพราะ WSL ไม่มี playback device

## S-007 ทดสอบการฟื้นตัวหลังปิด-เปิด WSL

```powershell
wsl --terminate Ubuntu-24.04
wsl -d Ubuntu-24.04 -- true
ssh -p 2222 -i "$env:USERPROFILE\.ssh\signlab_ed25519" signlab@127.0.0.1 ...
```

**ผลลัพธ์:** SSH ผ่าน key เข้าได้อีกครั้ง, `ssh.service` เป็น active และ baseline ถูกเก็บใหม่ timestamp
2026-12-21T19:23:15+07:00

**ข้อจำกัด:** นี่เป็นการ restart WSL VM ไม่เทียบเท่าริบูต Raspberry Pi จาก SD card และไม่พิสูจน์ว่า
บริการจะเริ่มเองหลังไฟเข้าโดยไม่ต้อง login

## S-008 แก้ปัญหา SSH key เมื่อเรียกจาก WSL bash

**อาการที่ผู้ใช้พบ:** วางคำสั่ง PowerShell `ssh -p 2222 -i "$env:USERPROFILE\.ssh\signlab_ed25519" ...`
ลงใน WSL bash แล้วได้
`Warning: Identity file :USERPROFILE\.ssh\signlab_ed25519 not accessible: No such file or directory`
และ `Permission denied (publickey)`

**สาเหตุ:** WSL bash ไม่รู้จัก `$env:USERPROFILE` (เป็นรูปแบบของ PowerShell) จึงไม่พบ private key
ส่วน sshd ยังทำงานปกติ

**วิธีแก้ที่ทำจริงใน lab**

1. คัดลอก key จาก Windows path ที่ WSL มองเห็นเข้า Linux home:

```bash
install -m 600 -o signlab -g signlab /mnt/c/Users/User/.ssh/signlab_ed25519 /home/signlab/.ssh/signlab_ed25519
```

2. สร้าง `~/.ssh/config` สิทธิ์ `600`:

```sshconfig
Host signlab-local
    HostName 127.0.0.1
    Port 2222
    User signlab
    IdentityFile ~/.ssh/signlab_ed25519
    IdentitiesOnly yes
```

**ผลทดสอบหลังแก้**

- จาก WSL: `ssh signlab-local` ได้ `SSH_ALIAS_OK` และ `DESKTOP-EJ6IPME`
- จาก WSL แบบระบุพาธ: `ssh -i /home/signlab/.ssh/signlab_ed25519 -p 2222 signlab@127.0.0.1` สำเร็จ
- จาก Windows PowerShell ยังใช้คำสั่งเดิมกับ `$env:USERPROFILE` ได้ตามปกติ

**บทเรียน:** ตรวจ shell ก่อนวางคำสั่ง และอ่าน warning เรื่องพาธของ identity file
เพราะนั่นคือสาเหตุที่ทำให้ fallback ไปใช้ password แล้วถูกปฏิเสธ

## รายการที่ต้องทำซ้ำบน Pi 3 จริง

- [ ] เขียน Raspberry Pi OS Lite 64-bit Bookworm ด้วย Raspberry Pi Imager และจด build จริง
- [ ] ตั้ง hostname, Wi-Fi 2.4 GHz, timezone, SSH key; ปิด password auth หลังทดสอบ key สำเร็จ
- [ ] เก็บ `uname -m` ต้องได้ `aarch64`, `free -h`, `lscpu`, `df -h`
- [ ] `vcgencmd measure_temp`, `vcgencmd get_throttled` (ต้องได้ `0x0` ในสภาวะปกติ)
- [ ] ทดสอบกล้อง `v4l2-ctl --list-devices`, `--list-formats-ext`, ถ่ายภาพจริง
- [ ] ทดสอบ audio device ด้วย `aplay -l`, `speaker-test`, ฟังเสียงไทยจาก `espeak-ng`
- [ ] ทบทวน swap, service ที่ปิด, timestamp/timezone
- [ ] สำรอง `signpi_phase1.img` และเก็บอย่างน้อยสองที่

---

# Phase 2 Simulation Log — MediaPipe Hand Landmarker

วันที่: 2026-12-21

> ทุกค่าประสิทธิภาพในหัวข้อนี้เป็น **PC-SIM บน x86_64 WSL** ไม่ใช่ Raspberry Pi 3

## S-101 สร้าง virtual environment

```bash
mkdir -p /home/signlab/venvs
python3 -m venv /home/signlab/venvs/sign2speech
source /home/signlab/venvs/sign2speech/bin/activate
python -m pip install --upgrade pip setuptools wheel
```

**เหตุผล:** เก็บแพ็กเกจของโปรเจกต์แยกจาก Python ระบบ และวาง venv ไว้บน filesystem ของ Linux
ไม่ใช่ `/mnt/c` เพื่อลดปัญหาความเร็วและ permission ตอนรัน

**ผลลัพธ์:** ใช้ Python 3.12.3 จาก `/home/signlab/venvs/sign2speech/bin/python`

## S-102 ติดตั้งแพ็กเกจ Python

```bash
python -m pip install mediapipe opencv-python-headless numpy scikit-learn \
  joblib pyyaml psutil gTTS
python -m pip check
python -m pip freeze --exclude-editable > requirements-sim-pc.txt
```

**เวอร์ชันสำคัญที่ได้จริงบน PC**

| แพ็กเกจ | เวอร์ชัน |
|---|---|
| mediapipe | 1.5.0 |
| opencv-python-headless / opencv-contrib-python | 5.1.0.95 |
| numpy | 2.5.5 |
| scikit-learn | 1.10.0 |
| joblib | 1.6.0 |
| PyYAML | 6.0.5 |
| psutil | 7.2.2 |
| gTTS | 2.5.4 |
| scipy | 1.18.1 |

`pip check` ตอบ No broken requirements found. MediaPipe 1.5.0 เปิดให้ใช้ `mp.tasks`
แต่ไม่มี `mp.solutions` แล้ว จึงใช้ Tasks API ตามแผน

**ข้อควรระวัง:** เวอร์ชันเหล่านี้เป็นของ PC เท่านั้น ต้องทดลองติดตั้งบน Pi แยกและบันทึกเวอร์ชันจริง
ห้ามคัดลอกไฟล์นี้ไปใช้แทน `requirements.txt` ของ Pi โดยไม่ตรวจสอบ

## S-103 แก้ error libGLESv2.so.2 ของ MediaPipe บน WSL

**อาการ:** เรียก `HandLandmarker.create_from_options(options)` แล้วได้
`OSError: libGLESv2.so.2: cannot open shared object file: No such file or directory`
ทั้งที่ import แพ็กเกจสำเร็จ

**วิธีแก้:** ติดตั้ง runtime library ของระบบ:

```bash
sudo apt-get update
sudo apt-get install -y libgles2 libegl1 libgl1
```

**ผลลัพธ์:** หลังติดตั้ง โมเดลโหลดและตรวจจับมือได้ตามปกติ

**บทเรียน:** `pip check` ผ่านไม่ได้แปลว่า native runtime ครบ ต้องทดลองสร้าง task จริง
และอ่าน error ให้ถึงชื่อ shared library ที่ขาด

## S-104 ดาวน์โหลดโมเดลทางการและภาพทดสอบ

สร้าง [tools/download_models.sh](../tools/download_models.sh) เพื่อดาวน์โหลดซ้ำได้และตรวจ SHA-256
ก่อนยอมรับไฟล์:

```bash
./tools/download_models.sh
```

| ไฟล์ | แหล่งที่มา | SHA-256 ที่ตรวจได้ |
|---|---|---|
| `models/hand_landmarker.task` | `https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task` | `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` |
| `tests/fixtures/woman_hands.jpg` | `https://storage.googleapis.com/mediapipe-tasks/hand_landmarker/woman_hands.jpg` | `70cbeb38e198c9862202e0979c21a99b40ca980d3e7b250176c85b1636a40f12` |

**เหตุผลของแต่ละอย่าง:** โมเดลใช้อ่าน 21 landmarks จากมือ ภาพใช้ตรวจว่า pipeline ทำงานได้จริง
ภาพนี้มีมือสองมือและไม่ใช่ท่ามือไทยในโครงงาน จึงใช้เฉพาะ smoke test ไม่ใช่ข้อมูลฝึกหรือทดสอบความแม่นยำ

## S-105 เขียน HandTracker wrapper

สร้าง [src/hand_tracker.py](../src/hand_tracker.py) ห่อ `mp.tasks.vision.HandLandmarker`
ด้วยค่าตามแผน: `num_hands=1`, confidence เริ่มต้น 0.5

- รับภาพ RGB dtype `uint8` รูปร่าง `(H, W, 3)`
- คืนรายการ `HandDetection`; ถ้าไม่พบมือคืน `[]`; `detect_one()` คืน `None`
- แต่ละ detection มี 21 `HandLandmark(x, y, z)`, handedness และ score
- รองรับ `IMAGE` และ `VIDEO`; โหมด `VIDEO` บังคับ timestamp เป็นจำนวนเต็มที่เพิ่มขึ้นทุกครั้ง
- มี context manager และ method `close()`

## S-106 ทดสอบกับภาพทางการ

```bash
python tools/smoke_hand_landmarker.py 2>/tmp/mediapipe_info.log
```

**ผลลัพธ์จริง**

- `hands_detected=2` เมื่อกำหนด `num_hands=2`
- hand 0: 21 landmarks, handedness ที่โมเดลรายงาน = `Left`, score 0.936
- hand 1: 21 landmarks, handedness ที่โมเดลรายงาน = `Right`, score 0.962
- model initialization 170.514 ms
- เรียกซ้ำกับภาพเดิม 5 ครั้ง: 40.244, 39.760, 40.680, 41.482, 40.348 ms
- median 40.348 ms
- ภาพ annotate: [evidence/phase2_smoke_hands.jpg](evidence/phase2_smoke_hands.jpg)
- ข้อมูลตัวเลข landmarks และเวลา: [evidence/phase2_smoke_landmarks.json](evidence/phase2_smoke_landmarks.json)

**ข้อจำกัด:** เป็นการทดสอบภาพนิ่งในโหมด IMAGE ซ้ำภาพเดิมบน x86_64 WSL ค่าเวลาใช้ตรวจว่าโค้ดทำงาน
ไม่ใช่ FPS ของกล้องหรือ Pi 3 และ handedness เป็นเพียงค่าที่โมเดลรายงาน ยังต้องตรวจกับข้อมูลจริง

## S-107 รัน unit tests

```bash
python -m unittest discover -s tests -v
```

**ผลลัพธ์:** Ran 5 tests in 1.475s — OK

ครอบคลุม: ภาพไม่มีมือ, หนึ่งมือได้ 21 landmarks, ภาพสองมือตรวจได้สองมือ, timestamp ของ VIDEO mode,
และปฏิเสธอินพุตผิดรูปแบบ

## งานถัดไปของ Phase 2 simulation

- [ ] ออกแบบ `src/capture.py` ให้ใช้ไฟล์วิดีโอเป็นแหล่งภาพจำลองได้
- [ ] สร้างวิดีโอทดสอบระยะสั้นสำหรับทดสอบ threading/latest-frame/drop-old-frame
- [ ] ทดลองประมวลผลวิดีโอแบบข้ามเฟรมและเก็บเวลาเฉพาะ PC-SIM
- [ ] เขียน `tools/benchmark.py` โดยแยกป้าย PC-SIM และรองรับการวัดจริงบน Pi
- [ ] เมื่อได้บอร์ด: benchmark 60 วินาที × 6 การตั้งค่า และทดสอบความร้อน 10 นาทีบน Pi 3 จริง

## S-108 ลองใช้กล้องโน้ตบุ๊กสดผ่าน Windows Python

**เหตุผล:** ผู้ใช้ต้องการทดสอบกับกล้องโน้ตบุ๊กทันที WSL มองไม่เห็น `/dev/video0`
แต่ Windows มองเห็นอุปกรณ์ `HP Wide Vision HD Camera` สถานะ OK และ Windows Python เปิดกล้องได้

**การเตรียม**

- ตรวจ registry consent ของ webcam: `Value=Allow`
- สร้าง venv ฝั่ง Windows ที่ `C:\Users\User\venvs\sign2speech-win` ด้วย bundled Python 3.12.14
- ติดตั้ง `mediapipe`, `opencv-python`, `numpy`; ได้ MediaPipe 1.5.0, OpenCV 5.1.0.95, NumPy 2.5.5
- บันทึกเวอร์ชันฝั่ง Windows ไว้ใน `requirements-sim-windows-camera.txt`
- เขียน `tools/webcam_hand_check.py` ให้เก็บภาพใน memory, ไม่บันทึกวิดีโอหรือเสียง
  และบันทึกภาพ annotate เฉพาะเมื่อพบมือต่อเนื่องอย่างน้อย 3 เฟรม

**คำสั่งที่ใช้**

```powershell
& C:\Users\User\venvs\sign2speech-win\Scripts\python.exe tools\webcam_hand_check.py --seconds 45
```

**ผล attempt 1**

- เปิดกล้องสำเร็จ: `CAMERA_OPEN backend=dshow requested=640x480 reported=640x480`
- อ่าน 668 เฟรมใน 45.579 วินาที, `read_failures=0`
- `frames_with_hand=0`, `hand_confirmed=false` เพราะภาพที่กล้องเห็นเป็นห้องและไม่มีมืออยู่ในเฟรม
- inference_ms_median 18.973 ms, p95 33.925 ms (Windows PC เท่านั้น)
- ไม่มี annotated still และไม่มีการบันทึกวิดีโอหรือเสียง
- หลักฐาน: [evidence/webcam_hand_check.json](evidence/webcam_hand_check.json)

**สิ่งที่ยังไม่ได้ยืนยัน:** ยังไม่ได้ยืนยันว่า MediaPipe ตรวจจับมือจากกล้องสดของกล้องตัวนี้ได้
จนกว่าจะมีมืออยู่ในภาพและได้ `hand_confirmed=true`

## S-109 ลองกล้องครั้งที่ 2 — พบมือจริง

**เงื่อนไข:** ผู้ใช้จัดให้ฝ่ามือข้างเดียวอยู่ในกรอบกล้อง แล้วสั่งรันซ้ำด้วย

```powershell
& C:\Users\User\venvs\sign2speech-win\Scripts\python.exe tools\webcam_hand_check.py --seconds 30 --out docs\evidence\webcam_hand_check.jpg
```

**ผลลัพธ์จริง (2026-12-21T20:03:51+0700)**

- `CAMERA_OPEN backend=dshow requested=640x480 reported=640x480`
- frames_read=4, frames_with_hand=3, read_failures=0
- พบมือครั้งแรกที่ 0.586 วินาที และยืนยันต่อเนื่อง 3 เฟรมที่ 0.664 วินาที
- `landmark_count=21`, handedness ที่โมเดลรายงาน=`Left`, score=0.92345
- inference_ms_median 35.153 ms, p95 73.207 ms จาก 4 การเรียก (Windows PC เท่านั้น)
- ภาพ annotate ถูกเก็บในเครื่องที่ [evidence/webcam_hand_check.jpg](evidence/webcam_hand_check.jpg)
  แต่ถูก `.gitignore` เพราะมีใบหน้าผู้ใช้
- หลักฐานตัวเลข: [evidence/webcam_hand_check.json](evidence/webcam_hand_check.json)
- ไม่บันทึกวิดีโอหรือเสียง; เป็นการรันโหมด IMAGE รายเฟรม ไม่ใช่ VIDEO tracking ต่อเนื่อง

**สรุป:** ยืนยันได้ว่า laptop webcam ตัวจริง + OpenCV + MediaPipe Tasks API ตรวจจับมือและ
คืน landmarks 21 จุดได้บน Windows PC นี้ แต่ยังไม่ใช่ผลการทดสอบบน Raspberry Pi 3


---

# Setup Log — Raspberry Pi 3 (PI-ACTUAL)

วันที่: 2026-12-25 (Asia/Bangkok)

## P1-001 เชื่อมต่อ SSH แบบใช้ key และเก็บ baseline

- **Host:** `pi0205@pi0205` (SSH key login ผ่านจาก Windows PowerShell)
- **Architecture (`uname -m`):** `aarch64`
- **OS:** Debian GNU/Linux 12 (bookworm)
- **Python:** `3.11.2`
- **RAM:** 905Mi total, 272Mi used, 633Mi available
- **Swap:** 511Mi (0B used)
- **Disk (`/`):** 29G total, 5.1G used, 22G free (19%)
- **Groups:** `pi0205 adm dialout cdrom sudo audio video plugdev games users input render netdev lpadmin gpio i2c spi`
- **Temperature:** `44.0'C` (รอบแรก), `45.6'C` (รอบสองหลังเสียบเต้าเสียบใหม่)
- **Throttle (`vcgencmd get_throttled`):** `0x50005` (ทั้งก่อนและหลังเปลี่ยนเต้าเสียบ — พบ under-voltage และ throttling น่าจะมาจากสาย micro-USB หรืออะแดปเตอร์)
- **Audio (`aplay -l`):** พบ `card 0: vc4-hdmi`, `card 1: bcm2835 Headphones` (3.5mm)
- **Video (`/dev/video*`):** ยังไม่พบ `/dev/video0` (ยังไม่ได้เสียบ USB webcam)

## P1-002 ติดตั้งเครื่องมือ Phase 1.6 และทดสอบเสียง 3.5mm

- มีอยู่แล้ว: `git`, `python3`, `python3-venv` (3.11.2-1+b1), `python3-pip` (23.0.1+dfsg-1+rpt1), `htop`, `v4l-utils` (`v4l2-ctl`), `alsa-utils` (`aplay`), `ffmpeg`
- ติดตั้งเพิ่ม: `sudo apt install -y fswebcam espeak-ng` (สำเร็จ)
- ทดสอบเสียงไทยออกหูฟัง 3.5mm:
  ```bash
  espeak-ng -v th -w /tmp/test_th.wav 'สวัสดีครับ ทดสอบเสียงภาษาไทย'
  aplay -D plughw:1,0 /tmp/test_th.wav
  ```
  ผลลัพธ์: เล่นไฟล์สำเร็จ (exit code 0, `22050 Hz, Mono`)
