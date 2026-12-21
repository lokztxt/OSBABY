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
