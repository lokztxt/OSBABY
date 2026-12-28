# สรุปงาน Phase 4 และคู่มือเตรียมนำโมเดลไปลง Raspberry Pi 3

อัปเดตงาน Phase 4 (ออกแบบฟีเจอร์และเทรนโมเดล) เสร็จเรียบร้อยแล้วครับ

สิ่งที่ทำไป:
1. สร้าง src/features.py สำหรับสกัดฟีเจอร์ 2 มือ (normalize เทียบข้อมือกับโคนนิ้วกลาง + พลิกแกน x มือซ้าย + รวม 30 เฟรมเป็นค่าเฉลี่ย) ใช้ร่วมกันทั้งตอนเทรนและตอนรันจริง
2. สร้าง tools/train.py เทรนเทียบ 4 โมเดล (KNN, RandomForest, MLP, SVM) จากไฟล์ dataset 58 ตัวอย่าง 6 คลาส (hello, how_are_you, no, no_action, thankyou, yes)
3. สร้าง tools/evaluate.py ออกกราฟ Confusion Matrix (reports/confusion_matrix.png) และตารางสรุปผล
4. สรุปคู่มือเตรียมนำโมเดลไปลง Raspberry Pi 3 ไว้ใน docs/phai_trainandmodels.md

ผลลัพธ์ที่ดีที่สุด:
- ตอนใช้แค่ x, y (84 ฟีเจอร์): MLP ดีสุด 86.19%
- พอเพิ่มแกน z + ระยะปลายนิ้ว (136 ฟีเจอร์): KNN ดีสุด 91.38% (ไฟล์เล็กแค่ 66.6 KB, ผ่านเกณฑ์ 90%) เลยบันทึกไว้ที่ models/gesture_clf.pkl คู่กับไฟล์ metadata แล้ว

ข้อสังเกต / สิ่งที่ต้องทำต่อตอนลง Pi 3:
- ตอนลง Pi 3 ต้อง pin scikit-learn==1.10.0 ให้ตรงกัน
- เดี๋ยวต้องลองวัดความเร็ว predict จริงบน Pi 3 (เกณฑ์ < 10 ms) และเช็ก threshold ของ KNN (อาจต้องปรับเป็น 0.6)
- รอบนี้ยังไม่มีไฟล์แยก ID คนทำท่า เลยใช้ StratifiedKFold ชั่วคราว และท่า no_action มีแค่ 4 ตัวอย่าง ถ้าจะเก็บข้อมูลเพิ่มทีหลังรบกวนช่วยเก็บแยก ID คนไว้ให้หน่อยนะครับ จะได้เทสต์แบบ Leave-One-Person-Out ได้แม่น ๆ

## 1. ภาพรวมโปรเจกต์และข้อมูล (Dataset Summary)

- **ไฟล์ข้อมูล:**
  - `data/raw/X_data.npy`: shape `(58, 30, 126)` (58 ตัวอย่าง, 30 เฟรมต่อเนื่องต่อ 1 ตัวอย่าง, 2 มือ × 21 landmarks × 3 แกน x, y, z = 126 ค่า)
  - `data/raw/y_data.npy`: shape `(58,)`
- **รายชื่อ 6 คลาส (จากไฟล์ label map JSON):**
  - `hello (0)`: 10 ตัวอย่าง
  - `how_are_you (1)`: 11 ตัวอย่าง
  - `no (2)`: 11 ตัวอย่าง
  - `no_action (3)`: 4 ตัวอย่าง
  - `thankyou (4)`: 11 ตัวอย่าง
  - `yes (5)`: 11 ตัวอย่าง
- **หมายเหตุเรื่องข้อมูล:**
  - ยังไม่มีไฟล์ ID ของคนทำท่า (`groups.npy` หรือ `person_ids.npy`) จึงใช้ `StratifiedKFold(n_splits=4)` ชั่วคราวเพื่อให้รันทดสอบ pipeline ได้
  - คลาส `no_action` มีตัวอย่างน้อยกว่าคลาสอื่น (4 ตัวอย่าง)

---

## 2. สิ่งที่สร้างและทำไปแล้วใน Phase 4

- **`src/features.py`:** ไฟล์เดียวใช้ร่วมกันทั้งตอนเทรนและตอนรันจริง — ย้ายจุดกำเนิดไปที่ข้อมือ (landmark 0), ปรับขนาดด้วยระยะถึงโคนนิ้วกลาง (landmark 9), พลิกแกน x เมื่อเป็นมือซ้าย และรวม 30 เฟรมเป็นเวกเตอร์ 1 มิติ (`mode=mean`, `use_z=True`, `add_distances=True` -> 136 ฟีเจอร์)
- **`tools/train.py`:** เปรียบเทียบ 4 โมเดล (KNN, RandomForest, MLP, SVM) พร้อม `StandardScaler` ใน `Pipeline` และบันทึกโมเดลที่ดีที่สุดไว้ที่ `models/gesture_clf.pkl` คู่กับ `models/gesture_clf_meta.json`
- **`tools/evaluate.py`:** สร้างรูป `reports/confusion_matrix.png` และรายงาน Precision / Recall / F1-score รวมถึงสรุปคู่ท่าที่สับสน

### โครงสร้างโฟลเดอร์เฉพาะส่วนที่ทำใน Phase 4

```text
sign2speech/
├── data/
│   └── raw/
│       ├── X_data.npy
│       ├── y_data.npy
│       └── label_map.json
├── src/
│   └── features.py
├── tools/
│   ├── train.py
│   └── evaluate.py
├── models/
│   ├── gesture_clf.pkl
│   └── gesture_clf_meta.json
├── reports/
│   └── confusion_matrix.png
└── docs/
    └── phai_trainandmodels.md
```

---

## 3. ตารางสรุปผลการทดลองเปรียบเทียบโมเดล (ทั้ง 2 รอบ)

### รอบที่ 1 (`mode=mean`, `use_z=False`, `add_distances=False`, 84 ฟีเจอร์)

| โมเดล | CV Accuracy | Std | เวลา Predict (ms/ตัวอย่าง) | ขนาดไฟล์ (KB) | หมายเหตุ |
|---|---:|---:|---:|---:|---|
| KNN | 82.50% | 8.26% | 4.408 | 41.8 | |
| RandomForest | 80.95% | 3.35% | 3.395 | 353.8 | |
| **MLP** | **86.19%** | **0.48%** | **0.204** | **255.2** | **ดีที่สุดในรอบ 1** |
| SVM | 84.29% | 6.18% | 0.201 | 44.6 | |

### รอบที่ 2 (`mode=mean`, `use_z=True`, `add_distances=True`, 136 ฟีเจอร์)

| โมเดล | CV Accuracy | Std | เวลา Predict (ms/ตัวอย่าง) | ขนาดไฟล์ (KB) | หมายเหตุ |
|---|---:|---:|---:|---:|---|
| **KNN** | **91.31%** (CV evaluate **91.38%**) | **3.24%** | **4.126** | **66.6** | **ดีที่สุดในรอบ 2 — เลือกบันทึกใช้งาน** |
| RandomForest | 84.29% | 7.98% | 3.404 | 385.5 | |
| MLP | 87.98% | 2.84% | 0.239 | 359.8 | |
| SVM | 87.98% | 2.84% | 0.174 | 64.3 | |

- **คู่ท่าที่ยังสับสนในโมเดล KNN รอบล่าสุด:**
  - `thankyou -> hello`: 2 ตัวอย่าง
  - `hello -> no`: 1 ตัวอย่าง
  - `hello -> thankyou`: 1 ตัวอย่าง
  - `how_are_you -> hello`: 1 ตัวอย่าง
- **รูป Confusion Matrix:** [confusion_matrix.png](../reports/confusion_matrix.png)

---

## 4. สิ่งที่ต้องเตรียมและทำก่อนนำไปรันบน Raspberry Pi 3 (Deployment Checklist)

### ไฟล์ที่ต้องคัดลอกไปที่ Raspberry Pi 3 (ผ่าน WinSCP / SFTP หรือ Git)
- `src/features.py`
- `models/gesture_clf.pkl`
- `models/gesture_clf_meta.json`
- ไฟล์ label map JSON ใน `data/raw/` (สำหรับแปลเลขคลาส 0–5 เป็นชื่อท่า)

### สภาพแวดล้อมบน Pi 3 (สำคัญมาก)
- สร้าง Python Virtual Environment (เพื่อเลี่ยง error `externally-managed-environment` บน Raspberry Pi OS Bookworm)
- **Pin เวอร์ชัน `scikit-learn==1.10.0`** ให้ตรงกับเครื่องที่ใช้เทรน พร้อมติดตั้ง `numpy` และ `joblib` เพื่อป้องกันปัญหาโหลดไฟล์ `.pkl` ข้ามเวอร์ชัน

### ข้อควรระวังและสิ่งที่ต้องทดสอบบน Pi 3 จริง
- **วัดเวลา `predict` ต่อ 1 ตัวอย่างบน Pi 3 จริง (เกณฑ์ `< 10 ms`):** บน PC ตัว KNN ใช้ `4.126 ms` ซึ่งอาจช้าลงบน CPU ของ Pi 3 หากวัดแล้วเกินเกณฑ์ ให้พิจารณาเก็บข้อมูลเพิ่มแล้วสลับไปใช้ SVM หรือ MLP (ที่ใช้เวลา ~`0.2 ms` บน PC)
- **ปรับ `confidence_threshold`:** สำหรับ KNN (`n_neighbors=3`) ค่า `predict_proba` จะออกได้แค่ `0.333`, `0.667`, `1.000` ทำให้ค่าเริ่มต้น `0.7` จะตัดผลโหวต 2 ต่อ 1 (`0.667`) ทิ้งเป็น `none` ควรปรับเป็น `0.6` ใน `models/gesture_clf_meta.json` หากต้องการให้ผ่าน

---

## 5. งานที่ควรทำต่อในอนาคต (Future Improvements)

- เก็บข้อมูลเพิ่ม (โดยเฉพาะท่า `no_action` ที่มีเพียง 4 ตัวอย่าง) และบันทึกไฟล์ `groups.npy` เพื่อแบ่ง Train/Test ตามคน (Leave-One-Person-Out) ให้วัดผลบนคนที่ไม่เคยเห็นได้จริง
- แก้คำเตือน `FutureWarning` ของ `SVC(probability=True)` ในอนาคตหากอัปเกรด `scikit-learn` เกินเวอร์ชัน `1.10.0`
