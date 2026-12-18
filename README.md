```text
แบบทดสอบจบการศึกษา Teaching CWN

ชื่อ-นามสกุล: ธนรัฐ ศรีหาผล
รหัสพนักงาน: 33634
เลขผู้สอบ: 24
repository นี้: แทร็ก B ข้อ 5 SupportTriage

แทร็ก A: ข้อ 10 CoolerCheck
github.com/Thanarat-DS/cwn-id24-track-a

แทร็ก B: ข้อ 5 SupportTriage
github.com/Thanarat-DS/cwn-id24-track-b
```

# ข้อ 5 · SupportTriage (Track B) — Teaching CWN Final Homework

- **ชื่อ-นามสกุล:** ธนรัฐ ศรีหาผล
- **รหัสพนักงาน:** 33634
- **เลขผู้สอบ:** 24
- **แทร็ก / ข้อ:** Track B · ข้อ 5 (`SupportTriage`)
- **GitHub Repo / Branch:** [github.com/Thanarat-DS/cwn-id24-track-b](https://github.com/Thanarat-DS/cwn-id24-track-b) · `main`
- **ประเภทอินพุต:** ข้อความคำขอความช่วยเหลือ (.txt / textarea)
- **โมเดลหลัก:** Qwen3-4B-Instruct-2507 (LoRA 11 หมวด + ร่างคำตอบให้เจ้าหน้าที่)
- **Dataset:** Bitext Customer Support (26,872 train) *(ไม่มีโฟลเดอร์ `test/` ต้องห้าม)*
- **จุดเด่นเฉพาะข้อนี้:** รองรับอัปโหลดไฟล์ `.txt` หลายไฟล์ + กล่องคำตอบร่างพร้อมปุ่ม 1-Click คัดลอกคำตอบ

---

## 1. โครงสร้างโฟลเดอร์

```text
cwn-id24-track-b/
├── README.md                    # คู่มือติดตั้งและรันข้อ 5 (SupportTriage)
├── submission.json              # ข้อมูลผู้สอบ (ตรงกับหัว README นี้)
└── hw/
    ├── PROMPTS.md               # รวมพรอมต์ทุกขั้น (Phase A → B → W → D → M → C → E)
    ├── docs/                    # เอกสารระยะ A (A1–A4)
    │   ├── USER-STORIES.md      # ≥ 15 User Stories (Must / Should / Could)
    │   ├── REQUIREMENTS.md      # FR + BR (G1–G12, R1–R4 ค่าขอบ 3 จุด) + NFR
    │   ├── DESIGN.md            # สถาปัตยกรรม PostgreSQL Outbox + NGINX + 2-GPU Serving
    │   ├── TEST-DATA.md         # ตารางชุดข้อมูลทดสอบค่าขอบ
    │   └── BUGS-SECRET.md       # รายการ 3 บั๊กสำหรับ BUG_MODE=1 (V17)
    ├── app/                     # เว็บแอป Full-Stack + สคริปต์ฝั่ง GPU
    │   ├── docker-compose.yml   # db (PostgreSQL) + web (Next.js :3430) + nginx + mock-ai-0/1
    │   ├── .env.example         # ค่าเริ่มต้น AI_MODE=mock (สำหรับตรวจ V1–V17)
    │   ├── nginx/nginx.conf     # least_conn + failover + log_format hw
    │   ├── mock-ai/             # โมเดลจำลอง 2 ตัวสำหรับทดสอบ V1–V17
    │   ├── web/                 # Next.js 15 App (/login, /submit, /results, /report, /telemetry)
    │   └── ai/                  # สคริปต์ฝั่ง GPU (train / serve / eval / loadgen)
    ├── test/                    # Unit test กติกา R1–R4 (rules-explain.test.mjs)
    └── results/                 # โฟลเดอร์เก็บผลหลังรันบน GPU ตอน T0
```

---

## 2. กติกาธุรกิจสำคัญ (Business Rules)

- **กติกาเฉพาะข้อ (R1–R4):** R1 เรื่องเงิน/คืนเงิน (PAYMENT/REFUND/INVOICE) · R2 ความมั่นใจต่ำ · R3 คำตอบร่างสั้นเกิน · R4 ข้อความใช้ไม่ได้ (INVALID)
- **ลำดับความสำคัญสถานะ (G7):** `INVALID > ALERT > WARN > OK`
- **เกณฑ์สีแดงรายงานรายวัน (G10):** อัตราปกติ `OK ÷ (OK + WARN + ALERT)` ต่ำกว่า **`65.0%`**
- **กติกากลาง (G1–G12):** ชุดปกติ ≤ 30 รายการ · งานด่วน ≤ 5 รายการ (ลัดคิว 4:1) · ลองซ้ำสูงสุด 3 ครั้ง · คิวปกติสูงสุด 200 (เกินตอบ `429 Retry-After: 60`) · แก้ผลต้องกรอกเหตุผล ≥ 10 ตัวอักษร · แยกสิทธิ์ 3 บทบาท (`staff / reviewer / admin`)

---

## 3. สิ่งที่ต้องติดตั้ง (Prerequisites & Libraries)

### 3.1 เครื่องมือพื้นฐาน
- **Docker Desktop** (สำหรับรัน PostgreSQL + NGINX + Next.js + Mock AI)
- **Node.js ≥ 20** (สำหรับรัน Unit Test, Playwright E2E และพัฒนาเว็บ)
- **Python 3.11 / 3.12** (สำหรับเทรน/ประเมินผล AI และรัน Modal CLI)
- **ffmpeg** (สำหรับแตกเฟรมวิดีโอและแปลงวิดีโอ Playwright เป็น GIF: `brew install ffmpeg`)

### 3.2 ติดตั้ง Library ฝั่งเว็บ & E2E Testing
```bash
# 1) ติดตั้ง dependencies ของ Next.js Web App (กรณีรันนอก Docker)
cd hw/app/web
npm install

# 2) ติดตั้ง Playwright + Chromium สำหรับรันชุดทดสอบ V1–V17 และอัด GIF
npm install -D playwright
npx playwright install chromium
```

### 3.3 ติดตั้ง Library ฝั่ง AI / Multi-GPU
> ใช้ `transformers + peft + bitsandbytes` สำหรับเทรน LoRA บน 2× L4 (และ `ollama pull qwen3:4b` สำหรับเดโมบนเครื่อง)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch 'transformers>=5' peft accelerate bitsandbytes datasets numpy modal

# เชื่อมบัญชี Modal (ครั้งเดียว) สำหรับเทรน 2× NVIDIA L4 ฟรี $30/เดือน
modal token new
modal volume create hw-data
modal volume create hf-cache
modal volume create hw-results
```

---

## 4. ขั้นตอนการรันระบบ (Run Guide)

### 4.1 รันทั้งระบบด้วย Docker Compose (โหมดตรวจคะแนน `AI_MODE=mock`)
```bash
cd hw/app
cp .env.example .env
docker compose up -d --build

# เช็คสถานะระบบ (ต้องได้ {"status":"ok"})
curl http://localhost:3430/api/health
# เปิดเว็บ: http://localhost:3430
```
- ปิดระบบเมื่อใช้งานเสร็จ:
```bash
docker compose down -v
```

### 4.2 รันทดสอบ `BUG_MODE=1` (สำหรับข้อ `V17`)
```bash
cd hw/app
BUG_MODE=1 docker compose up -d --build
```

### 4.3 รัน Unit Test กติกา `R1–R4` และ `explainStatus`
```bash
node --test hw/test/rules-explain.test.mjs
```

### 4.4 รันเว็บต่อกับโมเดล AI จริง (Local / Remote GPU)
แก้ไฟล์ `hw/app/.env` (ห้าม commit `.env` ขึ้น Git):
```env
AI_MODE=gpu
AI_BASE_URL=http://host.docker.internal:8199/p/5
```
แล้วรีสตาร์ต `web`:
```bash
cd hw/app && docker compose up -d web
```

### 4.5 เทรน Multi-GPU (2× NVIDIA L4 DDP บน Modal)
```bash
source .venv/bin/activate
modal run hw/app/ai/train/modal_train.py --nonce hjtve19osqrc --tag hw-24b-hjtve1
```

---

## 5. บัญชีทดสอบ (รหัสผ่านทุกบัญชี: `Hw-test-pass`)
| บัญชี | บทบาท (Role) | หน่วยงาน | หน้าที่มีสิทธิ์เข้าถึง |
|---|---|---|---|
| `staff1` | ผู้ส่งงาน (`staff`) | `U1` | `/submit`, `/results` (เห็นเฉพาะ `U1`) |
| `staff2` | ผู้ส่งงาน (`staff`) | `U2` | `/submit`, `/results` (เห็นเฉพาะ `U2`) |
| `reviewer1` | ผู้ตรวจทาน (`reviewer`) | ทุกหน่วย | `/results` (แก้ผลได้), `/report` (+ Export CSV) |
| `admin1` | ผู้ดูแลระบบ (`admin`) | — | `/telemetry` อย่างเดียว |

---

## 6. ขั้นตอนส่งงานจริงหลัง T0 (เมื่อสุ่มได้ข้อนี้)
1. ใส่ `nonce`, `hidden_eval/`, และ `recorder.py` ที่อาจารย์แจก
2. รันระยะ B (`hw/plan/blocks.json`, `hw/agent-team/`) และระยะ D (`CHARTERS.md`, `EXPLORATION.md`, `BUG-HUNT.md`, `evidence/gif/TC-*.gif`)
3. รันระยะ M (เทรน Multi-GPU ≤ 60 นาที + เทียบ Before vs After + วัดผล `hidden_eval/` ได้ `predictions_baseline.jsonl` & `predictions_trained.jsonl`)
4. รันระยะ C (Serve 2 GPU หลัง NGINX + `loadgen` + `gpu-e2e.gif`) และระยะ E (`hw_checker precheck`)
5. ติด tag **`hw-final`** บน `main` + สร้าง GitHub Release ชื่อ **`hw-final`** แนบไฟล์ **`adapter.tar.gz`** แล้วส่ง URL + commit ID ใน Google Form ภายใน **20 ธ.ค. 2569 18:00 น.**

---

## 7. เอกสารในโปรเจกต์

| ส่วน | ที่อยู่ |
|---|---|
| พรอมต์ทุกขั้น | [`hw/PROMPTS.md`](hw/PROMPTS.md) |
| Requirement และ Design (ระยะ A) | [`hw/docs/`](hw/docs/) |
| แผนงานและรายงานทีม AI (ระยะ B) | [`hw/plan/`](hw/plan/) · [`hw/agent-team/`](hw/agent-team/) |
| เว็บ + สคริปต์ฝั่ง GPU | [`hw/app/`](hw/app/) |
| ผลเทรน คุณภาพ และ Serving | [`hw/results/`](hw/results/) |
| การทดสอบ (ระยะ D) | [`hw/test/`](hw/test/) |
| รายงานส่งมอบ | `hw/DELIVERY.md` |

หลักฐานสดอยู่บน branch `evidence-live` · LoRA adapter อยู่ใน Release `hw-final`
