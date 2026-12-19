# คำตอบของ AI แต่ละขั้น

ไฟล์ `B2-Bxx.md` คือคำตอบสุดท้ายของ agent ในบล็อกนั้น คัดลอกจาก `agent-team/out/` โดยไม่แก้ข้อความ (ฉบับร่างและผลตรวจแต่ละรอบอยู่ในโฟลเดอร์เดิม) พรอมต์ของแต่ละขั้นอยู่ใน [`PROMPTS.md`](../../PROMPTS.md)

| ไฟล์ | ขั้น | งาน |
|---|---|---|
| [`B2-B01.md`](B2-B01.md) | B2 | โครง Modal (common.py) |
| [`B2-B02.md`](B2-B02.md) | B2 | ตัดสินค่าเทรน + รุ่น GPU + ค่า vLLM |
| [`B2-B03.md`](B2-B03.md) | B2 | แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด |
| [`B2-B04.md`](B2-B04.md) | B2 | M1: split · DATA-CARD · ข้อมูลเทรน · prompt.md · K6 |
| [`B2-B05.md`](B2-B05.md) | B2 | สคริปต์เทรน LoRA/QLoRA ≤ 60 นาที |
| [`B2-B06.md`](B2-B06.md) | B2 | Serving: vLLM 2 replica + NGINX (c1 · c2 · c3) |
| [`B2-B07.md`](B2-B07.md) | B2 | M3 + C2: client สตรีม · วัด validation และชุดลับ · COMPARE.md |
| [`B2-B08.md`](B2-B08.md) | B2 | C3 + C4: loadgen สตรีม 3 แบบ + failover |
| [`B2-B09.md`](B2-B09.md) | B2 | Modal session: recorder + phase + ทุกขั้นในเครื่องเดียว |
| [`B2-B10.md`](B2-B10.md) | B2 | เว็บ: Dispatcher สตรีม + SSE + หน้ารายละเอียด |
| [`B2-B11.md`](B2-B11.md) | B2 | Dashboard + timelapse + วิดีโอย้อนตรวจ (พอร์ตจากแทร็ก A) |
| [`B2-B12.md`](B2-B12.md) | B2 | RUNBOOK การรันบน Modal + ต่อเว็บโหมด GPU |
| [`B2-B13.md`](B2-B13.md) | B2 | รวม + ทดสอบ static/CPU |
| [`B2-B14.md`](B2-B14.md) | B2 | mock-ai แบบ OpenAI สตรีม ตามรูปแบบจำลองของโจทย์ |
| [`PLAN-REVIEW.md`](../../test/PLAN-REVIEW.md) | D3 | ผลตรวจไขว้ Test Plan โดย Codex พร้อมผลการแก้ |
