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
