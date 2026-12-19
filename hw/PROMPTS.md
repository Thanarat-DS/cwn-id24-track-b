# PROMPTS LOG — ข้อ 5 · SupportTriage (Track B)

> เอกสารรวม Prompt จริงที่ใช้สร้างและตรวจสอบงานทุกขั้นของ **SupportTriage** (เลขผู้สอบ: 24 · ชื่อ-นามสกุล: ธนรัฐ ศรีหาผล · รหัสพนักงาน: 33634)

---

## Phase A · วิเคราะห์โจทย์และออกแบบระบบ (`A1–A4`)

### A1 · User Stories (`hw/docs/USER-STORIES.md`)
```text
อ่านบทสัมภาษณ์ลูกค้าของโจทย์ข้อ 5 (SupportTriage) แล้วเขียน User Stories อย่างน้อย 15 เรื่อง
ครอบคลุมทั้ง 3 บทบาท (ผู้ส่งงาน staff, ผู้ตรวจทาน reviewer, ผู้ดูแลระบบ admin)
ระบุลำดับความสำคัญ (Must / Should / Could), เกณฑ์การยอมรับ (Acceptance Criteria)
และอ้างอิงคำพูดจากบทสัมภาษณ์ที่เป็นที่มาของแต่ละเรื่อง บันทึกลง hw/docs/USER-STORIES.md
```

### A2 · Requirements (`hw/docs/REQUIREMENTS.md`)
```text
เขียนข้อกำหนดระบบของ SupportTriage ครบทั้ง Functional Requirements (FR),
Business Rules ครบ 16 ข้อ (G1–G12 และ R1–R4: R1 เรื่องเงิน/คืนเงิน (PAYMENT/REFUND/INVOICE) · R2 ความมั่นใจต่ำ · R3 คำตอบร่างสั้นเกิน · R4 ข้อความใช้ไม่ได้ (INVALID))
พร้อมตารางค่าขอบ 3 จุด (ต่ำกว่าขอบ / ตรงขอบ / เกินขอบ) ทุกข้อที่มีตัวเลข
และ Non-Functional Requirements (NFR) อย่างน้อย 6 ข้อ (รวม SLO p95, throughput, เกณฑ์คุณภาพโมเดล)
พร้อมตาราง Traceability เชื่อม User Story -> Requirement บันทึกลง hw/docs/REQUIREMENTS.md
```

### A3 · Architecture & Design (`hw/docs/DESIGN.md`)
```text
ออกแบบสถาปัตยกรรมระบบ SupportTriage ใช้ Next.js 15 + PostgreSQL Outbox Pattern +
Dispatcher (ลัดคิวงานด่วน 4:1, ลองซ้ำสูงสุด 3 ครั้ง, คิวปกติสูงสุด 200) +
NGINX least_conn โหลดบาลานซ์ 2 upstream พร้อม failover และ log_format hw
วาดแผนภาพสถาปัตยกรรม, ERD ฐานข้อมูล, API Contract และลำดับการทำงานลง hw/docs/DESIGN.md
```

### A4 · Test Data & Seeded Bugs (`hw/docs/TEST-DATA.md`, `hw/docs/BUGS-SECRET.md`)
```text
ออกแบบชุดข้อมูลทดสอบค่าขอบ 3 จุดสำหรับกติกา R1–R4 และ G1–G12 ของ SupportTriage ลง hw/docs/TEST-DATA.md
และออกแบบบั๊กที่ฝังไว้ทดสอบเมื่อเปิด BUG_MODE=1 จำนวน 3 บั๊ก (อยู่ในกลุ่ม R1–R4 / G3–G6)
ที่สามารถทำซ้ำและตรวจจับได้ด้วยชุดทดสอบอัตโนมัติ บันทึกลง hw/docs/BUGS-SECRET.md
```

---

## Phase W · พัฒนาเว็บแอป Full-Stack (`hw/app/`)

### W1 · Backend, Rules Engine & Dispatcher
```text
สร้าง PostgreSQL Outbox, กติกาประเมินผล R1–R4 + G7 (R1 เรื่องเงิน/คืนเงิน (PAYMENT/REFUND/INVOICE) · R2 ความมั่นใจต่ำ · R3 คำตอบร่างสั้นเกิน · R4 ข้อความใช้ไม่ได้ (INVALID)) ใน hw/app/web/lib/rules.js
พร้อมฟังก์ชัน explainStatus() อธิบายเหตุผลการติดกฎ, computeOkRate() และเกณฑ์สีแดง < 65.0%
เขียน Unit Test ครอบคลุมค่าขอบ 3 จุดทุกข้อใน hw/test/rules-explain.test.mjs แล้วรัน node --test ให้ผ่าน 100%
```

### W2 · Frontend UX/UI & RBAC (`G12`)
```text
สร้างหน้า /login (รองรับ 4 บัญชี 3 บทบาท staff1/staff2/reviewer1/admin1), /submit (พร้อมสวิตช์งานด่วน G3),
/results (แสดงแบบ Swiss Card Grid เฉพาะกลุ่มงานของ SupportTriage + กรอบ Mark ตำแหน่ง + แอนิเมชัน Mark ตอนกำลังประมวลผล + แก้ผล G8),
/report (รายงานรายวัน + Export CSV) และ /telemetry (เฉพาะ admin)
คง data-testid ครบทุกตัวตามสเปก V1–V17 และเก็บ .env.example เป็น AI_MODE=mock
```

---

## คำสั่งของผู้สอบถึง Claude Code

ผู้สอบสั่งงานระยะ B ถึง E ด้วยข้อความต่อไปนี้ Claude Code อ่านข้อกำหนดของแต่ละขั้นจากโจทย์กลางและไฟล์โจทย์เอง

| เรื่อง | ข้อความที่พิมพ์จริง |
|---|---|
| ตั้งค่าเลขผู้สอบ | CWN ID จาก 15 เปลี่ยนให้เป็น 24 ให้หมดทุกจุดหน่อย |
| ที่อยู่เริ่มต้นของไฟล์ | อยากให้ค่าเริ่มต้นชี้ไปในโฟลเดอร์ของ repo |
| เครื่อง GPU | สรุปแล้ว จะใช้ modal แทน vast.ai ได้ · อาจารย์ comfirm ให้แล้ว · ใช้แทนได้หมดเลย |
| เริ่มระยะ B | nonce track b: hjtve19osqrc · ทำขั้นตอนที่เหลือเลย |
| วิธีทำงานของทีม | ทาง ก (วางแผนด้วย dag-planner แล้วรันด้วย agent-team) |
| เพดานโควตาของบัญชี Claude | Raise cutoff to 95% |
| ทำต่อจนครบระยะ D | login yolo3 ให้แล้ว ทำต่อเลย · continue ต่อเลย |
| เปลี่ยนหน้าตาเว็บ (19 ธ.ค. เย็น) | งั้นระหว่างรอ ช่วยเปลี่ยน UI หน่อย ให้ไม่เหมือนกับ template เอาแบบง่ายๆ |

---

## Phase B · วางแผนและรันทีม AI (`B1–B2`)

คำสั่งของแผนอยู่ใน [`plan/blocks.json`](plan/blocks.json) และผลการรันอยู่ใน [`agent-team/board.md`](agent-team/board.md) พรอมต์ด้านล่างคัดจาก [`agent-team/state.json`](agent-team/state.json) ของรอบ `supporttriage-20261218-222315`

| บล็อก | ชนิด | บัญชี | รุ่น |
|---|---|---|---|
| B01 | เขียนงาน | cyolo1 | gpt-6-luna |
| B02 | โต้แย้งสองฝ่าย | yolo1 | sonnet |
| B03 | เขียนงาน | cyolo1 | gpt-6-luna |
| B04 | เขียนงาน | cyolo1 | gpt-6-luna |
| B05 | เขียนงาน | cyolo1 | gpt-6-luna |
| B06 | เขียนงาน | cyolo1 | gpt-6-luna |
| B07 | เขียนงาน | cyolo1 | gpt-6-luna |
| B08 | เขียนงาน | cyolo1 | gpt-6-luna |
| B09 | ตรวจงาน | yolo3 | opus |
| B10 | เขียนงาน | cyolo1 | gpt-6-luna |
| B11 | เขียนงาน | cyolo1 | gpt-6-luna |
| B12 | เขียนงาน | yolo3 | sonnet |
| B13 | เขียนงาน | cyolo1 | gpt-6-luna |
| B14 | เขียนงาน | cyolo1 | gpt-6-luna |

### ส่วนที่ทุกบล็อกได้รับเหมือนกัน

```text
เป้าหมายรวมของโปรเจกต์: ทำ SupportTriage (การบ้าน CWN ข้อ 05 · แทร็ก B · ผู้สอบ 24 · ป้าย hw-24b-hjtve1 · nonce hjtve19osqrc · SEED 3087661545) ให้ครบ 2 ส่วน: (1) pipeline ฝั่ง GPU รันบน Modal (ผู้สอนอนุมัติให้ใช้แทน Vast.ai) ใน container เดียวที่มี GPU รุ่นเดียวกัน 2 ใบ (≥ 24 GB ต่อใบ) ต่อเนื่องครั้งเดียว: recorder → M1 split → เทรน LoRA/QLoRA ของ Qwen/Qwen3-4B-Instruct-2507 ≤ 60 นาที → serve vLLM 2 replica หลัง NGINX → วัด validation + ชุดวัดผลลับ → ต่อเว็บ (C1) → loadgen → failover → teardown (2) เว็บส่วนสตรีมคำตอบร่าง (Dispatcher เรียก vLLM แบบ stream + logprobs · SSE ถึงเบราว์เซอร์ · mock-ai ที่เลียนแบบ API เดียวกัน) · ฐานโค้ดเดิม (Next.js + PostgreSQL + mock + กติกา R1–R4 ใน web/lib/rules.js ใช้ได้แล้ว แต่ Dispatcher ยังเรียก /v1/detect และไม่มีสตรีม) อยู่ที่ /workspace/cwn-id24-track-b/hw/app · กติกาเต็มอ่านที่ /workspace/_course/05_Final_Homework/README.md (หัวข้อ 2 แทร็ก · กติกากลาง · ค่าที่ได้จาก nonce · ระยะ M และ C · การวัดคุณภาพบนชุดวัดผลลับ · การวัด Serving · ระบบหลักฐาน · รูปแบบล็อก NGINX · schema ของ predictions.jsonl · ข้อกำหนดของเว็บเพื่อการตรวจ · รูปแบบของไฟล์ผล · K1–K15) และ /workspace/_course/05_Final_Homework/problems/05_supporttriage.md · ของ Modal แทน Vast: ป้ายเครื่อง = ชื่อ Modal app 'hw-24b-hjtve1' · instance id = MODAL_TASK_ID · หน้า Instances = หน้า Apps ของ Modal · billing = Modal Usage · สัญญา AI (ใช้ร่วมทุกบล็อก): POST /v1/chat/completions ผ่าน NGINX 127.0.0.1:8080 header Authorization: Bearer <AI_API_KEY> · body {model:'trained' (LoRA) หรือ 'baseline' (โมเดลตั้งต้นไม่มี adapter · vLLM ตัวเดียวกัน --served-model-name baseline --enable-lora --lora-modules trained=<adapter>), messages:[system=SYSTEM_PROMPT, user=ข้อความลูกค้า], temperature:0, max_tokens:256, stream:true, stream_options:{include_usage:true}, logprobs:true, top_logprobs:1} · คำตอบของโมเดล = JSON {"category","intent","reply"} · answer = {category (ตัวพิมพ์ใหญ่ ตัดช่องว่าง), intent (ตัวพิมพ์เล็ก), conf_pct = ⌊exp(ผลรวม logprob ของ token ที่ประกอบเป็นค่า category) × 100⌋, reply_len (จำนวน code point ของ reply หลังตัดช่องว่าง)} · แปลง JSON ไม่ได้ = answer null · raw = {text, logprobs:[{token, logprob}] เฉพาะ token ของค่า category, completion_tokens} · SYSTEM_PROMPT มีรายชื่อ 11 หมวดและ 27 เจตนา เก็บที่ ai/common/prompt.json ไฟล์เดียว ใช้ทั้ง Baseline · โมเดลที่เทรน · Serving benchmark · เว็บ · กติการ่วมทุกบล็อก: ห้ามแก้ /workspace/t0_kit/recorder.py (sha256 954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a) · ห้ามเปิดอ่านข้อความใน hidden_eval/*.txt หรือส่งออกนอก Modal (บนเครื่องเรามีเฉพาะ /workspace/t0_kit/p05/hidden_eval/manifest.csv: id,sha256) · ห้ามใช้แถว i mod 10 = 9 ของ Dataset · ห้ามใส่ token/key/รหัสผ่านในไฟล์ (GitHub ใช้ Modal Secret 'gh-evidence' ตัวแปร GH_EVIDENCE_TOKEN · AI_API_KEY สุ่มตอนเริ่ม session แล้วเขียนลงไฟล์ include ที่ไม่ commit) · ห้ามสั่ง modal run/deploy/serve หรือใช้ GPU จริงระหว่างสร้าง (ทดสอบแบบ static/CPU เท่านั้น) · ห้ามสร้าง/หยุด/ลบ docker container หรือ volume · โหลด Dataset สาธารณะ bitext/Bitext-customer-support-llm-chatbot-training-dataset จาก Hugging Face มาทดสอบบนเครื่องเราได้ (cache ที่ /workspace/datasets/hf-cache) · บน Modal: volume 'hw-data' mount ที่ /data (/data/hidden_eval_p05/<id>.txt + manifest.csv · /data/t0_kit/recorder.py · /data/hf = HF_HOME) · ผลทั้งหมดเขียนลง ~/hw/results/ ขณะรัน · phase file ~/hw/PHASE · สัญญา metrics server (พอร์ต 9000 ใน container เปิดออกด้วย modal.forward): GET /metrics → JSON {utc, phase, nonce, tag, evidence_sha, gpus:[{index,util,mem_used,mem_total,temp,power}], train_log:[แถวล่าสุด], val_log:[...], eval_progress:{baseline:{done,errors,upstreams}, trained:{done,errors,upstreams}, total}} · POST /frame?name=<phase>_NNNN.jpg (body JPEG) → บันทึกที่ ~/evidence/evidence/live/timelapse/frames/<name> · POST /advance → ปล่อย gate ถัดไป · POST ทุกตัวต้องมี header X-Control-Token ที่ session พิมพ์ตอนเริ่ม
```
### B01

```text
คุณรับผิดชอบบล็อก B01 (1 ใน 14 บล็อก): โครง Modal (common.py)
รายละเอียดงาน: ฐานโค้ดเดิมถูกคัดลอกไว้ใน app/ แล้ว (ห้ามแก้ไฟล์อื่น) · สร้าง ai/modal/common.py: app = modal.App('hw-24b-hjtve1') · image: debian_slim python 3.11 + apt nginx git ffmpeg curl + pip vllm (ปักรุ่นที่รองรับ Qwen3 และ LoRA) transformers peft bitsandbytes accelerate datasets fastapi uvicorn requests aiohttp numpy (ปักรุ่นทุกตัว · ระวัง vllm ดึง transformers 5: ใช้ warmup_steps แทน warmup_ratio และไม่ตั้ง HF_HUB_OFFLINE ตอนเทรน) + add_local_dir ของ ai/ ไปที่ /root/hwapp/ai · env HF_HOME=/data/hf · volume_data = modal.Volume.from_name('hw-data', create_if_missing=True) mount '/data' · volume_results = modal.Volume.from_name('hw-results', create_if_missing=True) · secret = modal.Secret.from_name('gh-evidence') · ค่าคงที่ TAG='hw-24b-hjtve1' NONCE='hjtve19osqrc' SEED=3087661545 EXAMINEE='24b' MODEL_ID='Qwen/Qwen3-4B-Instruct-2507' GPU='L4:2' (ค่าเริ่มต้น · บล็อก session ปรับตาม TRAIN-DECISION.md) RESULTS='/root/hw/results' EVIDENCE='/root/evidence' PHASE_FILE='/root/hw/PHASE' · ฟังก์ชันช่วย set_phase(name)
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/modal/common.py (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): python3 -m py_compile ai/modal/common.py ผ่าน โดยกำหนด modal.App('hw-24b-hjtve1') image volume secret และค่าคงที่ TAG NONCE SEED EXAMINEE MODEL_ID GPU
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/modal/common.py
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B02

```text
คุณรับผิดชอบบล็อก B02 (1 ใน 14 บล็อก): ตัดสินค่าเทรน + รุ่น GPU + ค่า vLLM
รายละเอียดงาน: ข้อมูล: Qwen/Qwen3-4B-Instruct-2507 · ชุดเทรน 8,000 แถว (ข้อความลูกค้า 6–92 ตัวอักษร) · validation 800 แถว · เป้าหมาย = JSON {category, intent, reply} โดย reply = response ตัดเหลือ 300 ตัวอักษรแรก (≈ 70–90 token) · system prompt มี 11 หมวด 27 เจตนา (≈ 250–350 token) · ตัวชี้วัดหลัก macro_f1_category บนชุดวัดผลลับต้อง ≥ 0.850 และดีกว่า Baseline (โมเดลเดิมไม่มี adapter ใช้ prompt เดียวกัน) ≥ 0.050 · ช่วง train นับเวลาจริงทั้งหมดต้องไม่เกิน 60 นาที (เกิน = ได้ 0) · Serving SLO: p95 ttft ≤ 2,000 ms · p5 speed ≥ 15 token/s · error < 1% (ไม่ผ่าน SLO ไม่เสียคะแนน แต่ failover ช่วง [40,90) ต้อง error 0) · ตัวเลือก GPU บน Modal ราคาโดยประมาณต่อใบต่อชั่วโมง: L4 24 GB ≈ $0.80 (แบนด์วิดท์หน่วยความจำ 300 GB/s) · A10G 24 GB ≈ $1.10 (600 GB/s) · L40S 48 GB ≈ $1.95 (864 GB/s) · ทั้ง session ราว 2.5–3 ชั่วโมงบน 2 ใบ · decode ของ vLLM ถูกจำกัดด้วยแบนด์วิดท์หน่วยความจำ · ชั่งเวลาเทรนให้ไม่เกินเพดานพร้อมเผื่อ 15% กับค่าใช้จ่ายรวม
ผลของบล็อกนี้คือเนื้อหาของไฟล์ /workspace/plans/supporttriage/app/ai/decision/TRAIN-DECISION.md — ตอบเป็นเนื้อหาไฟล์ฉบับเต็มในคำตอบ ไม่ต้องเขียนไฟล์เอง (ระบบบันทึกคำตอบที่ถูกลงไฟล์นี้ให้)
เกณฑ์เสร็จ (ต้องตรวจได้): ระบุรุ่น GPU ของ Modal (2 ใบรุ่นเดียวกัน ≥ 24 GB) · method (LoRA bf16 หรือ QLoRA) · lora_rank · alpha · target modules · epochs · batch_size · grad_accum · learning_rate · max_seq_len · GPU 1 ใบหรือ DDP 2 ใบ · เวลาประมาณ ≤ 55 นาทีรวม val ทุก epoch · ค่า vLLM (max-model-len · max-num-seqs · gpu-memory-utilization · max-lora-rank) และ max_fails/fail_timeout พร้อมเหตุผลอย่างน้อย 3 ข้อ
ห้ามแก้หรือลบไฟล์ใด ๆ ใน app/
ตอบเนื้อหาไฟล์ฉบับเต็มเท่านั้น
```

### B03

```text
คุณรับผิดชอบบล็อก B03 (1 ใน 14 บล็อก): แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/common/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · 1) ai/common/prompt.json: {system_prompt, categories (11), intents (27 จัดตามหมวด ตามตารางในหัวข้อ 2 ของโจทย์), user_template} + ai/common/prompt.py โหลดไฟล์นี้และมี build_messages(text) · ห้ามให้โมเดลพิมพ์ตัวเลขความมั่นใจ 2) ai/common/triage.py: parse_model_text(text) → dict หรือ None (หา JSON ก้อนแรก) · category_token_logprobs(tokens_with_logprobs, text) → token ที่ซ้อนทับช่วงตัวอักษรของค่า category (ไล่ offset จากการต่อ token) · conf_pct(logprobs) = floor(exp(sum)×100) จำกัด 0–100 · build_answer(text, logprobs) → (answer, raw) ตามสัญญาใน goal · text_len(text) = code point หลังตัดช่องว่าง (ตัดส่วนนำ [[CAT:conf:len]] ในโหมดจำลอง) · status(answer, L) ตาม R1–R4 + G7 ของโจทย์ (หมวดเงิน CANCEL REFUND PAYMENT) · macro_f1_category / acc_intent / json_valid_pct ตามหัวข้อ 6 (บรรทัด null หรือหมวดนอก 11 = FN ของเฉลย ไม่เป็น FP · เฉลี่ยจากค่ายังไม่ปัดแล้วปัดครึ่งขึ้นครั้งเดียวด้วย Decimal) · nonce_order(ids) และ SEED ตามสูตรของ README 3) ai/common/test_triage.py
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/common/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): python3 -m unittest ai/common/test_triage.py ผ่าน: ตารางค่าขอบ R1–R4 · TC-PRI-1/2 · ตัวอย่างคำนวณด้วยมือของโจทย์ (macro_f1 0.656 · acc_intent 50.0 · json_valid 100.0) · conf จาก logprobs ที่ token แตกกลางคำ · JSON เสีย → answer null
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/modal/common.py (ผลของ B01: โครง Modal (common.py))
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/common/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B04

```text
คุณรับผิดชอบบล็อก B04 (1 ใน 14 บล็อก): M1: split · DATA-CARD · ข้อมูลเทรน · prompt.md · K6
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/data/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · ใช้ split train ของ Dataset (26,872 แถว · เลขแถว i เริ่ม 0 ตามลำดับไฟล์) · กองเทรน = i mod 10 ∈ 0–7 (21,498) · กอง validation = i mod 10 = 8 (2,687) · train_ids = sorted(random.Random(SEED).sample(กองเทรน, 8000)) · val_ids = sorted(random.Random(SEED).sample(กอง validation, 800)) โดยกองเป็นรายการเลขแถวเรียงน้อยไปมาก · ตรวจจำนวนแถวและบันทึก revision (commit sha) ของ Dataset · split.json {nonce, seed, dataset, revision, train:[i...], val:[i...]} · id ของแถว validation ใน val_predictions = str(i) · train.jsonl/val.jsonl = messages จาก ai/common/prompt.py + คำตอบเป้าหมาย JSON {category, intent, reply=response[:300]} (ใช้ {{Order Number}} ตามที่เป็น) · DATA-CARD.md: จำนวนแถว train/val แยกตามหมวดและเจตนา · ความยาวข้อความ min/mean/max · สัญญาอนุญาตของ Dataset (อ่านจากหน้า Dataset/README ของ HF) · การกระจายสถานะ R1–R4 ที่คาด · prompt.md: system prompt และรูปแบบข้อความที่ส่งให้โมเดล · K6: sha256 ของข้อความแต่ละแถวที่ใช้ (utf-8 ทั้งแบบตรงตัว ตัดช่องว่าง และมี \n ท้าย) ต้องไม่ตรงกับ sha256 ใน manifest.csv ของชุดลับ (ตรง = exit 1) · ห้ามเปิดไฟล์ข้อความของชุดลับ
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/data/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): python3 ai/data/make_split.py --out /tmp/m1 --hidden-manifest /workspace/t0_kit/p05/hidden_eval/manifest.csv รันจริงกับ Dataset จาก Hugging Face ได้ split.json (train 8,000 · val 800 · คำนวณซ้ำจาก SEED ได้ตรง · ไม่มีแถว i mod 10 = 9) · DATA-CARD.md · prompt.md · train.jsonl · val.jsonl และ K6 ผ่าน
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/common/ (ผลของ B03: แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/data/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B05

```text
คุณรับผิดชอบบล็อก B05 (1 ใน 14 บล็อก): สคริปต์เทรน LoRA/QLoRA ≤ 60 นาที
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/train/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · แก้ไฟล์เดิม app/ai/train/train_qwen.py (มี seed จาก nonce · เพดานเวลา · csv · model-card อยู่แล้ว ให้คงไว้) · ใช้ค่าจากคำตัดสินของ B02 · chat template ของ Qwen3 Instruct · mask prompt ออกจาก label · ตั้ง seed ทุกไลบรารีด้วย SEED · รองรับ DDP ผ่าน torchrun ถ้าคำตัดสินเลือก 2 ใบ · บันทึก adapter ให้ vLLM โหลดด้วย --lora-modules ได้ (adapter_config.json + safetensors) · ห้ามใช้ val ในการเลือก hyperparameter อื่นนอกจากคำตัดสิน · out-dir ค่าเริ่มต้น ~/hw/results/train · ไฟล์ผลตามระยะ M ของ README · ระวัง process VLLM::EngineCore ค้าง: ก่อนเทรนตรวจ nvidia-smi ว่า GPU ว่าง
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/train/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): py_compile ผ่าน และโค้ดเทรนตาม TRAIN-DECISION.md จาก train.jsonl · loss เฉพาะส่วนคำตอบ · train-log.csv ทุก optimizer step และ val-log.csv ทุก epoch (val_loss บน val.jsonl) พร้อม ts_utc และ tag · หยุดก่อน --max-minutes · train-config.json (method lora_rank epochs batch_size learning_rate seed=SEED gpus) · curves.png · adapter + adapter.tar.gz · model-card.json (sha256 ของ adapter.tar.gz)
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- {{file:B02}} (ผลของ B02: ตัดสินค่าเทรน + รุ่น GPU + ค่า vLLM)
- /workspace/plans/supporttriage/app/ai/data/ (ผลของ B04: M1: split · DATA-CARD · ข้อมูลเทรน · prompt.md · K6)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/train/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B06

```text
คุณรับผิดชอบบล็อก B06 (1 ใน 14 บล็อก): Serving: vLLM 2 replica + NGINX (c1 · c2 · c3)
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/serve/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · แก้ไฟล์เดิมใน app/ai/serve/ (launch_vllm_2gpu.sh · nginx.conf) · โหมด c3: vLLM replica GPU 0 พอร์ต 8001 (CUDA_VISIBLE_DEVICES=0) และ GPU 1 พอร์ต 8002 (CUDA_VISIBLE_DEVICES=1) · c1: replica เดียวบน GPU 0 --max-num-seqs 1 · c2: replica เดียวบน GPU 0 continuous batching ตามค่าของ B02 · ทุกโหมด: --model MODEL_ID --served-model-name baseline --enable-lora --lora-modules trained=<ADAPTER_DIR> --max-lora-rank ตาม B02 · seed · รอ /v1/models ทุกพอร์ตก่อนจบ · stop-gpu1 หยุด process ทั้งหมดของพอร์ต 8002 รวม VLLM::EngineCore · NGINX listen 127.0.0.1:8080 · upstream 127.0.0.1 เท่านั้น · least_conn · proxy_buffering off · proxy_http_version 1.1 · proxy_next_upstream error timeout non_idempotent · max_fails/fail_timeout ตาม B02 · ตรวจ Authorization: Bearer ด้วยค่าใน include ไฟล์ /root/hw/secrets/ai_key.conf (ไม่ commit · ไฟล์ที่ commit ไม่มี key จริง) · log_format hw ตามหัวข้อ รูปแบบล็อก NGINX ของ README ลงท้ายด้วย hw-24b-hjtve1 · add_header X-Request-Id/X-Upstream always · access_log/error_log ที่ ~/hw/results/serving/ ไฟล์เดียวต่อเนื่อง (สลับ conf ด้วย nginx -s reload ไม่ลบไฟล์ล็อก)
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/serve/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): bash -n ผ่าน · nginx.conf nginx_c1.conf nginx_c2.conf ผ่าน nginx -t (ใช้ nginx ที่ติดตั้งในเครื่องหรือ python ตรวจโครงสร้าง ห้ามสร้าง container) · สคริปต์มีโหมด c1 c2 c3 และ stop-gpu1
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/modal/common.py (ผลของ B01: โครง Modal (common.py))
- {{file:B02}} (ผลของ B02: ตัดสินค่าเทรน + รุ่น GPU + ค่า vLLM)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/serve/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B07

```text
คุณรับผิดชอบบล็อก B07 (1 ใน 14 บล็อก): M3 + C2: client สตรีม · วัด validation และชุดลับ · COMPARE.md
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/eval/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · 1) ai/eval/stream_client.py: ส่งคำขอตามสัญญา AI ใน goal ด้วย aiohttp ไปที่ http://127.0.0.1:8080 · อ่าน SSE จนถึง [DONE] · คืน t_send t_first (chunk แรกที่มีข้อความ ไม่นับ chunk ว่าง) t_end · text · logprobs ทั้งหมด · completion_tokens จาก usage · status · X-Request-Id · X-Upstream · stream_broken · timeout 60 วินาที (ใช้ร่วมกับ loadgen) 2) แก้ app/ai/eval/run_eval.py: --split val อ่าน split.json + Dataset → id = str(i) · truth {category, intent} · --split hidden อ่าน manifest.csv + /data/hidden_eval_p05/<id>.txt ตาม ORDER · 1 คำขอต่อ 1 รายการ · พร้อมกัน 4 คำขอ · --model baseline|trained · ใช้ ai/common/triage.build_answer · บรรทัดที่ล้มบันทึก error และ answer null ห้ามตัดทิ้งห้ามส่งซ้ำ · คัดลอก manifest.csv ไป results/quality/ · ห้ามพิมพ์หรือบันทึกเนื้อข้อความชุดลับลง log อื่น 3) ai/eval/compare.py → ~/hw/results/train/COMPARE.md: macro_f1/acc_intent/json_valid ของ baseline vs trained บน validation · F1 รายหมวด · confusion · ข้อสรุป Overfitting อ้าง train_loss/val_loss ≥ 2 epoch จาก train-log.csv/val-log.csv + ข้อเสนอ ≥ 1 ข้อ · หัวข้อว่างให้คนใส่ id ชุดลับที่ตอบผิด 3–10 id (M4b)
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/eval/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): py_compile ผ่าน · ทดสอบกับ fake server ใน unittest (ไม่ใช้ GPU) ได้บรรทัดตาม schema แทร็ก B ครบ · --split val ได้ val_predictions.jsonl (มี truth) ทั้ง baseline และ trained · --split hidden ได้ baseline_predictions.jsonl / predictions.jsonl ตาม ORDER · compare.py สร้าง COMPARE.md ที่คำนวณซ้ำได้
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/common/ (ผลของ B03: แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด)
- /workspace/plans/supporttriage/app/ai/serve/ (ผลของ B06: Serving: vLLM 2 replica + NGINX (c1 · c2 · c3))
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/eval/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B08

```text
คุณรับผิดชอบบล็อก B08 (1 ใน 14 บล็อก): C3 + C4: loadgen สตรีม 3 แบบ + failover
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ ai/loadgen/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · แก้ app/ai/loadgen/run_loadgen.py ของเดิมให้ใช้ ai/eval/stream_client.py · closed-loop think time 0 · ผู้ใช้ u ครั้งที่ j ใช้ ORDER[(u+j) % len] · ขั้น N = 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 · warm-up 10 + วัด 60 วินาที · หยุดเมื่อไม่ผ่าน SLO 2 ขั้นติดกัน · error = HTTP ไม่ใช่ 200 · timeout 60 วินาที · สตรีมขาดก่อน [DONE] · completion_tokens < 2 · ttft_ms และ speed_tps = (completion_tokens − 1) ÷ max(t_end − t_first, 0.001) · SLO ของโจทย์ (p95 ttft ≤ 2000 · p5 speed ≥ 15.0 · error < 1%) · model 'trained' · บันทึกทุกคำขอลง ~/hw/results/serving/loadgen_raw.jsonl (config c1|c2|c3 · n · run · t_start t_first t_end ttft_ms speed_tps completion_tokens stream_broken status request_id x_upstream error) และ summary.json · run_failover.py: N_f = max(1, ⌊ความจุ c3 × 0.5⌋) · 90 วินาที · วินาทีที่ 30 เรียก launch_vllm_2gpu.sh stop-gpu1 แล้วไม่เปิดกลับจนครบ 90 · นับ error และ stream_broken ช่วง [0,30) [30,40) [40,90) → failover_timeline.json และส่วน failover ใน summary.json · การสลับ c1/c2/c3 เรียกสคริปต์ของ B06
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/loadgen/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): py_compile ผ่าน run_loadgen.py และ run_failover.py · unittest ของการคำนวณ summary (percentile nearest-rank · ช่วงวัด [เริ่ม+10, เริ่ม+70) · ความจุ · กติกาหยุด 2 ขั้นติด · ช่วง failover 3 ช่วง + stream_broken) ผ่าน · ชื่อไฟล์และ schema ตรงหัวข้อ รูปแบบของไฟล์ผล
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/eval/ (ผลของ B07: M3 + C2: client สตรีม · วัด validation และชุดลับ · COMPARE.md)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/loadgen/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B09

```text
คุณรับผิดชอบบล็อก B09 (1 ใน 14 บล็อก): Modal session: recorder + phase + ทุกขั้นในเครื่องเดียว
รายละเอียดงาน: เขียน app/ai/modal/session.py ใช้ common.py แต่กำหนด gpu ตามคำตัดสินของ B02 ใน session.py เอง (ห้ามแก้ common.py) · @app.function(gpu, timeout=6*3600, volumes, secrets=[gh-evidence]) · ลำดับ: 1) mkdir ~/hw/results · echo setup > ~/hw/PHASE · git clone https://github.com/Thanarat-DS/cwn-id24-track-b branch evidence-live ด้วย GH_EVIDENCE_TOKEN ไปที่ ~/evidence (ไม่มี branch ให้สร้างแบบ orphan) · คัดลอก /data/t0_kit/recorder.py ตรวจ sha256 แล้วเปิด: python3 recorder.py --nonce hjtve19osqrc --examinee 24b --repo ~/evidence --watch ~/hw/results --phase-file ~/hw/PHASE --instance-id $MODAL_TASK_ID > ~/recorder.log · เปิด metrics server พอร์ต 9000 ตามสัญญาใน goal · modal.forward(9000) และ modal.forward(8080) พิมพ์ URL + control token + AI_API_KEY (สุ่มด้วย secrets.token_urlsafe เขียนลง /root/hw/secrets/ai_key.conf) · ตรวจ torch.cuda.device_count() == 2 · ดาวน์โหลดโมเดลลง HF_HOME ใน setup 2) ai/data/make_split.py (M1 · สร้าง train.jsonl/val.jsonl ด้วย) 3) train: train_qwen.py ตามคำตัดสิน · ตรวจ GPU ว่างก่อนและหลัง 4) eval: launch_vllm_2gpu.sh c3 → run_eval.py --split val baseline แล้ว trained → compare.py → run_eval.py --split hidden baseline แล้ว trained (ผ่าน NGINX ไฟล์ล็อกเดียว) 5) serve: gate /advance (คนทำ C1 ผ่านเว็บ) 6) gate → load: run_loadgen.py c1 → c2 → c3 7) gate → failover: run_failover.py 8) teardown: ปิด vLLM · SIGTERM recorder รอ exit on signal … final_push=ok · คัดลอก ~/hw/results และ adapter.tar.gz ลง volume hw-results/hw-24b-hjtve1/ · ต้องรันจบได้แม้ client หลุด (modal run --detach) · local_entrypoint พิมพ์วิธีดึงผล
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/ai/modal/session.py (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): py_compile ผ่าน · ฟังก์ชันเดียวบน GPU ตาม TRAIN-DECISION.md รันเรียง setup→train→eval→serve→load→failover→teardown · recorder.py ไม่ถูกแก้ (ตรวจ sha256) และเปิดเป็นงานแรกพร้อม --instance-id = MODAL_TASK_ID · ปิด recorder ด้วย SIGTERM แล้วรอ exit on signal · มี gate /advance ก่อน C1 (serve) · C3 · C4 · ไม่มี secret ในโค้ด · K1 K2 K3 K5 K7 K8 ทำได้ตามโค้ด
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/data/ (ผลของ B04: M1: split · DATA-CARD · ข้อมูลเทรน · prompt.md · K6)
- /workspace/plans/supporttriage/app/ai/train/ (ผลของ B05: สคริปต์เทรน LoRA/QLoRA ≤ 60 นาที)
- /workspace/plans/supporttriage/app/ai/serve/ (ผลของ B06: Serving: vLLM 2 replica + NGINX (c1 · c2 · c3))
- /workspace/plans/supporttriage/app/ai/eval/ (ผลของ B07: M3 + C2: client สตรีม · วัด validation และชุดลับ · COMPARE.md)
- /workspace/plans/supporttriage/app/ai/loadgen/ (ผลของ B08: C3 + C4: loadgen สตรีม 3 แบบ + failover)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ ai/modal/session.py
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่

### สถานะล่าสุด (2026-12-19 · สำคัญกว่าข้อความด้านบนเมื่อขัดกัน)
โค้ดใน app/ ผ่านการรวมและทดสอบแล้ว และมีการแก้บั๊กหลังบล็อกเดิมส่งงาน · อ่านตารางที่แก้ใน /workspace/tools/track-b/reportB_fixes.md ก่อนเริ่ม · **ห้ามย้อนจุดที่แก้ไว้ และห้ามเขียนไฟล์ใหม่ทับทั้งไฟล์** · สัญญาที่เปลี่ยนไปแล้ว:
- ข้อความ user = prompt.json `user_template` ("Customer message:\n{text}") เหมือนกันทุกที่: เทรน · run_eval · run_loadgen · web dispatcher · mock-ai ตัดส่วนนี้ออกก่อนอ่าน [[CAT:conf:len]]
- ไม่มี logprobs ของ category → conf_pct = 0 (Python และ JavaScript)
- GPU = "L40S:2" อยู่ใน ai/modal/common.py ที่เดียว (session.py import มาใช้) · `.env()` ต้องมาก่อน `add_local_dir()` ไม่เช่นนั้น Modal ไม่ build
- NGINX สลับ C1/C2/C3 ด้วยการเขียนทับ ai/serve/nginx_active.conf แล้ว reload (reload -c ไฟล์อื่นไม่สลับ config) · session.py คัดลอก nginx.conf nginx_c1.conf nginx_c2.conf ไป results/serving/
- launch_vllm_2gpu.sh มีโหมด c1 | c2 | c3 | stop-gpu1 | start-gpu1 · failover เปิดกลับเฉพาะ GPU 1 หลังครบ 90 วินาทีและคำขอค้างจบแล้ว
- เว็บรันด้วย WEB_PORT (ค่าเริ่มต้น 3430) และ AI_MODEL=trained
ทดสอบแล้ว: เว็บโหมดจำลอง 62/62 (/workspace/tools/track-b/smoke_b.py) · ซ้อม C1–C4 ด้วย NGINX จริงกับ vLLM ปลอม 20/20 (/workspace/tools/track-b/sim/) · tokenize ข้อมูลจริง 8,800 แถว

งานของรอบนี้: ไฟล์ ai/modal/session.py มีอยู่แล้ว (ประมาณ 1,140 บรรทัด ผ่านการแก้ตามผู้ตรวจรอบแรกทั้ง 8 ข้อ) · ผู้ทำ: อ่านทั้งไฟล์เทียบกับรายละเอียดงานและโค้ดที่มันเรียกจริง (ชื่อ argument · path · ไฟล์ผล) แล้วแก้เฉพาะจุดที่ผิดจริงแบบแก้เล็ก ๆ ถ้าไม่พบปัญหาไม่ต้องแก้ · ตอบเป็นรายการว่าตรวจอะไร แก้อะไร · ผู้ตรวจ: เปิดไฟล์จริงตรวจเอง เน้นเรื่องที่ทำให้การรันจริงล้มกลางทางหรือหลักฐานใช้ไม่ได้ (เสียค่า GPU ประมาณ $12 ต่อรอบ) ให้ CHANGES เฉพาะข้อที่ทำให้รันล้ม/ผิดโจทย์จริง ข้อที่เป็นเพียงข้อเสนอแนะให้ใส่ต่อท้าย APPROVED

### เพิ่มเติมรอบ 08:30 น. (ใหม่ที่สุด)
- เว็บและ mock แก้บั๊กเพิ่มแล้วและทดสอบผ่าน: เพดานคิว G6 ใช้ advisory lock · รีสตาร์ตเว็บแล้วงาน PROCESSING กลับเข้าคิวและนับครั้งต่อ · แก้ผลรายการที่ยังไม่มีผลได้ 409 · ล้างข้อมูลไม่เริ่มเลข id ใหม่ · หน้า /submit ไม่ตัดบรรทัดว่างทิ้ง · หน้ารายละเอียดมี build-stamp · mock รู้จัก badjson fail1 slowNN · ไฟล์ CSV ชื่อ supporttriage-report-<วันที่>.csv · ห้ามย้อนจุดเหล่านี้
- ai/modal/session.py: รวม val_predictions.jsonl แล้ว · COMPARE.draft.md เขียนนอก results/ · /frame ตอบ 200/409 และตรวจชื่อภาพกับ phase · ทำ MP4 ก่อน gate failover · cpu=8 memory=65536
```

### B10

```text
คุณรับผิดชอบบล็อก B10 (1 ใน 14 บล็อก): เว็บ: Dispatcher สตรีม + SSE + หน้ารายละเอียด
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ web/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · แก้ในฐานโค้ดที่คัดลอกมา (app/web · app/mock-ai · app/nginx) 1) web/lib/prompt.json = สำเนา ai/common/prompt.json (เหมือนกันทุกไบต์) 2) web/lib/dispatcher.js: เลิกเรียก /v1/detect · เรียก ${AI_BASE_URL}/v1/chat/completions ตามสัญญา AI ใน goal (model จาก env AI_MODEL ค่าเริ่มต้น 'trained' · โหมดจำลองส่งข้อความพร้อมส่วนนำ) · อ่าน SSE · ttft_ms = เวลาจากส่งคำขอถึง chunk แรกที่มีข้อความ (จำนวนเต็ม) · ดึง reply ที่กำลังสตรีมจาก JSON บางส่วน แล้วส่งต่อผ่าน event bus ในหน่วยความจำ · จบแล้วคิด answer/raw แบบเดียวกับ ai/common/triage.py (conf_pct จาก logprob ของ token ค่า category) แล้วใช้กติกาเดิมใน web/lib/rules.js · บันทึก reply ttft_ms raw answer · ล้ม/สตรีมขาด/JSON เสีย ทำตาม G5 (ลองรวม ≤ 3 ครั้ง แล้วเป็น ERROR) · คง G3–G6 และการนับ upstream เดิม 3) SSE route GET /api/items/[id]/stream (ตรวจสิทธิ์ตาม G12 · ส่ง delta แล้ว done+status · ถ้าจบแล้วส่ง reply เต็มทันที) 4) หน้ารายละเอียด /results/[id] มี element data-testid="reply-draft" ที่ข้อความยาวขึ้นระหว่างสตรีม และมี data-ttft-ms · result-row ลิงก์ไปหน้านี้
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/web/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): node --check ผ่านทุกไฟล์ที่แก้ใน web/ · node --test ของ hw/test เดิมยังผ่าน · web/lib/prompt.json เหมือน ai/common/prompt.json ทุกไบต์ · data-testid เดิมทั้งหมดยังอยู่ · มี reply-draft + data-ttft-ms ในหน้ารายละเอียด
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/common/ (ผลของ B03: แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ web/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B11

```text
คุณรับผิดชอบบล็อก B11 (1 ใน 14 บล็อก): Dashboard + timelapse + วิดีโอย้อนตรวจ (พอร์ตจากแทร็ก A)
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ dashboard/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · ทีมของแทร็ก A ทำไฟล์ชุดนี้สำหรับ Modal แล้วที่ /workspace/plans/coolercheck/app/dashboard/ (อ่านอย่างเดียว ห้ามแก้ไฟล์ที่นั่น) · คัดลอกมาแทน app/dashboard/ ของแทร็ก B แล้วปรับ: ป้าย hw-24b-hjtve1 · nonce hjtve19osqrc · ชื่อแอป Modal · ช่อง eval progress ตามสัญญา metrics · คำอธิบาย GPU เป็น vLLM · ค่าเริ่มต้นของ path ใช้ REPO_ROOT/.evidence_tools และ SECRETS_DIR = REPO_ROOT/../secrets · ถ้าไฟล์ของแทร็ก A ยังไม่มี ให้ทำเองตามแนวเดียวกัน (dashboard ดึง GET ${METRICS_URL}/metrics ทุก ≤ 5 วินาที · timelapse จับหน้า Apps ของ Modal ด้วย storage state นอก repo เบลออีเมล/ยอดเงิน แล้ว POST ภาพ 1280×720 JPEG ≤ 150 KB ไปที่ /frame ทุก 20 วินาที · backcheck ≤ 60 วินาที ≤ 10 MB)
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/dashboard/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): node --check ผ่านทั้ง dashboard_server.mjs capture_timelapse.mjs record_modal_backcheck.mjs · dashboard อ่าน METRICS_URL/metrics · ป้ายและข้อความเป็นของแทร็ก B (hw-24b-hjtve1 · vLLM)
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/modal/common.py (ผลของ B01: โครง Modal (common.py))
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ dashboard/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

### B12

```text
คุณรับผิดชอบบล็อก B12 (1 ใน 14 บล็อก): RUNBOOK การรันบน Modal + ต่อเว็บโหมด GPU
รายละเอียดงาน: เขียนสำหรับคนรันจริง: เตรียม (modal secret create gh-evidence · modal volume put hw-data ของ hidden_eval_p05 ทั้งโฟลเดอร์และ t0_kit/recorder.py · storage state ของ modal.com) → modal run --detach ai/modal/session.py → เปิด dashboard + capture_timelapse ด้วย METRICS_URL/token → ช่วง eval รอผล → C1: ตั้งเว็บบนเครื่องเราเป็น AI_MODE=gpu AI_BASE_URL = URL ของ forward 8080 AI_API_KEY ที่ session พิมพ์ ส่ง 10 รายการแรกของ ORDER (ข้อความจากชุดลับ อ่านจาก volume ด้วยคำสั่งที่ไม่พิมพ์ออกจอ) แล้วอัด gpu-e2e.gif ที่เห็นการสตรีม → /advance → C3 + อัด gpu-load.gif → /advance → C4 + อัด gpu-failover.gif → teardown → modal app stop / app list (แทน instances_empty.txt) → export usage ทำ cost.md → record_modal_backcheck.mjs · หลังได้ผล: ใส่ id ชุดลับที่ตอบผิด 3–10 id ใน COMPARE.md (M4b) · ตารางเทียบไฟล์หลักฐาน vast_* กับของ Modal (ผู้สอนอนุมัติ) · สิ่งที่ห้ามทำ
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/RUNBOOK-MODAL.md (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): มีขั้นตอนครบตั้งแต่เตรียม secret/volume จนลบแอป พร้อมคำสั่งจริงทุกขั้น · วิธีตั้ง .env ของเว็บโหมด GPU (AI_MODE AI_BASE_URL AI_API_KEY AI_MODEL) · ตารางเทียบหลักฐาน Vast.ai → Modal
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/modal/session.py (ผลของ B09: Modal session: recorder + phase + ทุกขั้นในเครื่องเดียว)
- /workspace/plans/supporttriage/app/web/ (ผลของ B10: เว็บ: Dispatcher สตรีม + SSE + หน้ารายละเอียด)
- /workspace/plans/supporttriage/app/mock-ai/ (ผลของ B14: mock-ai แบบ OpenAI สตรีม ตามรูปแบบจำลองของโจทย์)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ RUNBOOK-MODAL.md
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่

### สถานะล่าสุด (2026-12-19 · สำคัญกว่าข้อความด้านบนเมื่อขัดกัน)
โค้ดใน app/ ผ่านการรวมและทดสอบแล้ว และมีการแก้บั๊กหลังบล็อกเดิมส่งงาน · อ่านตารางที่แก้ใน /workspace/tools/track-b/reportB_fixes.md ก่อนเริ่ม · **ห้ามย้อนจุดที่แก้ไว้ และห้ามเขียนไฟล์ใหม่ทับทั้งไฟล์** · สัญญาที่เปลี่ยนไปแล้ว:
- ข้อความ user = prompt.json `user_template` ("Customer message:\n{text}") เหมือนกันทุกที่: เทรน · run_eval · run_loadgen · web dispatcher · mock-ai ตัดส่วนนี้ออกก่อนอ่าน [[CAT:conf:len]]
- ไม่มี logprobs ของ category → conf_pct = 0 (Python และ JavaScript)
- GPU = "L40S:2" อยู่ใน ai/modal/common.py ที่เดียว (session.py import มาใช้) · `.env()` ต้องมาก่อน `add_local_dir()` ไม่เช่นนั้น Modal ไม่ build
- NGINX สลับ C1/C2/C3 ด้วยการเขียนทับ ai/serve/nginx_active.conf แล้ว reload (reload -c ไฟล์อื่นไม่สลับ config) · session.py คัดลอก nginx.conf nginx_c1.conf nginx_c2.conf ไป results/serving/
- launch_vllm_2gpu.sh มีโหมด c1 | c2 | c3 | stop-gpu1 | start-gpu1 · failover เปิดกลับเฉพาะ GPU 1 หลังครบ 90 วินาทีและคำขอค้างจบแล้ว
- เว็บรันด้วย WEB_PORT (ค่าเริ่มต้น 3430) และ AI_MODEL=trained
ทดสอบแล้ว: เว็บโหมดจำลอง 62/62 (/workspace/tools/track-b/smoke_b.py) · ซ้อม C1–C4 ด้วย NGINX จริงกับ vLLM ปลอม 20/20 (/workspace/tools/track-b/sim/) · tokenize ข้อมูลจริง 8,800 แถว

เพิ่มเติม: volume hw-data มี /t0_kit/recorder.py และ /hidden_eval_p05 อัปโหลดแล้ว (ให้ใส่เป็นขั้นตรวจด้วย modal volume ls แทนการอัปโหลดใหม่ และบอกคำสั่งอัปโหลดไว้กรณีต้องทำซ้ำ) · Secret gh-evidence ใช้ร่วมกับแทร็ก A (RUNBOOK ของแทร็ก A อยู่ที่ /workspace/cwn-id24-track-a/hw/app/RUNBOOK-MODAL.md ใช้รูปแบบเดียวกันได้) · ผู้ใช้ต้องสร้าง token เอง ห้ามเขียน token ในไฟล์ · branch evidence-live ให้ recorder บนเครื่อง GPU push เท่านั้น ห้าม push จากเครื่องเรา · ค่าใช้จ่ายประมาณ $11.7 ต่อรอบ (เพดาน $13.5) ต้องขออนุมัติเจ้าของก่อนรันทุกครั้ง · เปิดเว็บโหมด GPU พอร์ต 3430 ต้องปิดเว็บแทร็ก A ก่อน หรือใช้ WEB_PORT อื่น

### เพิ่มเติมรอบ 08:30 น. (ใหม่ที่สุด)
- เว็บและ mock แก้บั๊กเพิ่มแล้วและทดสอบผ่าน: เพดานคิว G6 ใช้ advisory lock · รีสตาร์ตเว็บแล้วงาน PROCESSING กลับเข้าคิวและนับครั้งต่อ · แก้ผลรายการที่ยังไม่มีผลได้ 409 · ล้างข้อมูลไม่เริ่มเลข id ใหม่ · หน้า /submit ไม่ตัดบรรทัดว่างทิ้ง · หน้ารายละเอียดมี build-stamp · mock รู้จัก badjson fail1 slowNN · ไฟล์ CSV ชื่อ supporttriage-report-<วันที่>.csv · ห้ามย้อนจุดเหล่านี้
- ai/modal/session.py: รวม val_predictions.jsonl แล้ว · COMPARE.draft.md เขียนนอก results/ · /frame ตอบ 200/409 และตรวจชื่อภาพกับ phase · ทำ MP4 ก่อน gate failover · cpu=8 memory=65536
- หลังจบ session: ดึงผลด้วย modal volume get hw-results แล้วคัดลอก COMPARE.draft.md เป็น results/train/COMPARE.md ก่อนเติม M4b
```

### B13

```text
คุณรับผิดชอบบล็อก B13 (1 ใน 14 บล็อก): รวม + ทดสอบ static/CPU
รายละเอียดงาน: แก้ไฟล์ของบล็อกอื่นได้เพื่อให้ทุกอย่างเข้ากัน (path · ชื่อไฟล์ผล · สัญญา AI ระหว่าง stream_client/triage กับ dispatcher/mock-ai · สัญญา metrics ระหว่าง session.py กับ dashboard) · ทดสอบ: python3 -m py_compile · python3 -m unittest · node --check · node --test · ตรวจ nginx conf (ถ้าไม่มี nginx ในเครื่องให้ตรวจโครงสร้างด้วยสคริปต์) · ai/data/make_split.py กับ Dataset จริงและ /workspace/t0_kit/p05/hidden_eval/manifest.csv (อ่านเฉพาะ manifest) · รัน mock-ai/server.js ด้วย node บนพอร์ตว่างแล้วให้ ai/eval/stream_client.py ยิงใส่ เทียบ answer ของ Python กับ JavaScript ตามตารางค่าขอบ R1–R4 · import ai/modal/session.py ได้โดยไม่เรียก Modal · grep หา token/key · ห้ามแตะ /workspace/cwn-id24-track-b (repo จริง) — ทำเฉพาะใน app/ · แก้นอกโฟลเดอร์ของบล็อกอื่นที่ยังไม่มีเจ้าของ: nginx/nginx.conf ของโหมดจำลองเพิ่ม proxy_buffering off และ proxy_http_version 1.1 (คง least_conn failover log_format เดิม) · .env.example เพิ่ม AI_MODEL=trained
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/SMOKE.md (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): SMOKE.md บันทึกผล: py_compile ทุกไฟล์ใน ai/ ผ่าน · unittest ทั้งหมดผ่าน · node --check และ node --test ผ่าน · nginx conf ผ่านการตรวจ · make_split กับ Dataset จริงผ่าน K6 · prompt.json ของ ai/ และ web/ เหมือนกันทุกไบต์ · mock-ai สตรีมได้และ conf_pct ตรง · ไม่มี secret ในไฟล์ · ไม่ได้รัน GPU/Modal จริง และไม่ได้สร้าง container
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/dashboard/ (ผลของ B11: Dashboard + timelapse + วิดีโอย้อนตรวจ (พอร์ตจากแทร็ก A))
- /workspace/plans/supporttriage/app/RUNBOOK-MODAL.md (ผลของ B12: RUNBOOK การรันบน Modal + ต่อเว็บโหมด GPU)
บล็อกนี้เป็นบล็อกรวมระบบ/ทดสอบสุดท้าย (รันคนเดียว) แก้ไฟล์ของบล็อกอื่นได้เท่าที่จำเป็นเพื่อรวมและทดสอบ
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่

### สถานะล่าสุด (2026-12-19 · สำคัญกว่าข้อความด้านบนเมื่อขัดกัน)
โค้ดใน app/ ผ่านการรวมและทดสอบแล้ว และมีการแก้บั๊กหลังบล็อกเดิมส่งงาน · อ่านตารางที่แก้ใน /workspace/tools/track-b/reportB_fixes.md ก่อนเริ่ม · **ห้ามย้อนจุดที่แก้ไว้ และห้ามเขียนไฟล์ใหม่ทับทั้งไฟล์** · สัญญาที่เปลี่ยนไปแล้ว:
- ข้อความ user = prompt.json `user_template` ("Customer message:\n{text}") เหมือนกันทุกที่: เทรน · run_eval · run_loadgen · web dispatcher · mock-ai ตัดส่วนนี้ออกก่อนอ่าน [[CAT:conf:len]]
- ไม่มี logprobs ของ category → conf_pct = 0 (Python และ JavaScript)
- GPU = "L40S:2" อยู่ใน ai/modal/common.py ที่เดียว (session.py import มาใช้) · `.env()` ต้องมาก่อน `add_local_dir()` ไม่เช่นนั้น Modal ไม่ build
- NGINX สลับ C1/C2/C3 ด้วยการเขียนทับ ai/serve/nginx_active.conf แล้ว reload (reload -c ไฟล์อื่นไม่สลับ config) · session.py คัดลอก nginx.conf nginx_c1.conf nginx_c2.conf ไป results/serving/
- launch_vllm_2gpu.sh มีโหมด c1 | c2 | c3 | stop-gpu1 | start-gpu1 · failover เปิดกลับเฉพาะ GPU 1 หลังครบ 90 วินาทีและคำขอค้างจบแล้ว
- เว็บรันด้วย WEB_PORT (ค่าเริ่มต้น 3430) และ AI_MODEL=trained
ทดสอบแล้ว: เว็บโหมดจำลอง 62/62 (/workspace/tools/track-b/smoke_b.py) · ซ้อม C1–C4 ด้วย NGINX จริงกับ vLLM ปลอม 20/20 (/workspace/tools/track-b/sim/) · tokenize ข้อมูลจริง 8,800 แถว

เพิ่มเติม: ส่วนที่รายละเอียดงานบอกให้แก้ nginx/nginx.conf กับ .env.example ให้ตรวจก่อน ถ้ามีแล้วไม่ต้องแก้ · มี stack ทดสอบรันอยู่ที่พอร์ต 3431 (docker compose project ชื่อ trackb) เป็นโค้ดชุดปัจจุบัน ใช้ python3 /workspace/tools/track-b/smoke_b.py http://127.0.0.1:3431 trackb logs/nginx_access.log (รันจาก app/) ได้ แต่ห้ามสร้าง/หยุด/ลบ container เอง · ใน SMOKE.md แยกให้ชัดว่าอะไรบล็อกนี้รันเอง อะไรอ้างผลจาก /workspace/tools/track-b · ต้องระบุว่ายังไม่ได้ทดสอบอะไรบ้าง (GPU จริง · recorder บน Modal · modal.forward)

### เพิ่มเติมรอบ 08:30 น. (ใหม่ที่สุด)
- เว็บและ mock แก้บั๊กเพิ่มแล้วและทดสอบผ่าน: เพดานคิว G6 ใช้ advisory lock · รีสตาร์ตเว็บแล้วงาน PROCESSING กลับเข้าคิวและนับครั้งต่อ · แก้ผลรายการที่ยังไม่มีผลได้ 409 · ล้างข้อมูลไม่เริ่มเลข id ใหม่ · หน้า /submit ไม่ตัดบรรทัดว่างทิ้ง · หน้ารายละเอียดมี build-stamp · mock รู้จัก badjson fail1 slowNN · ไฟล์ CSV ชื่อ supporttriage-report-<วันที่>.csv · ห้ามย้อนจุดเหล่านี้
- ai/modal/session.py: รวม val_predictions.jsonl แล้ว · COMPARE.draft.md เขียนนอก results/ · /frame ตอบ 200/409 และตรวจชื่อภาพกับ phase · ทำ MP4 ก่อน gate failover · cpu=8 memory=65536
- ห้ามเรียก POST /api/test/reset หรือรัน smoke_b.py กับพอร์ต 3431 เพราะมีชุดทดสอบ Playwright 77 ข้อใช้ stack นั้นอยู่ · ให้รัน mock-ai/server.js ด้วย node บนพอร์ตว่างแทน
```

### B14

```text
คุณรับผิดชอบบล็อก B14 (1 ใน 14 บล็อก): mock-ai แบบ OpenAI สตรีม ตามรูปแบบจำลองของโจทย์
รายละเอียดงาน: ไฟล์ทั้งหมดของบล็อกนี้อยู่ใต้โฟลเดอร์ mock-ai/ (สร้างได้หลายไฟล์ในโฟลเดอร์นี้ · ห้ามเขียนนอกโฟลเดอร์นี้) · แก้ mock-ai/server.js ในฐานโค้ดที่คัดลอกมา: POST /v1/chat/completions (stream และไม่ stream) ตามสัญญา AI ใน goal และรูปแบบจำลองของโจทย์ (หัวข้อ 4): อ่านข้อความ user ล่าสุด · ส่วนนำ [[CAT:conf:len]] · ไม่มีส่วนนำ = ORDER 90 120 · intent = เจตนาแรกของหมวด (อ่านรายการจาก ai/common/prompt.json แล้วฝังเป็นค่าคงที่ใน mock-ai/ · หมวดนอกรายการ = 'unknown') · poison → HTTP 500 ทุกครั้ง · fail2 → HTTP 500 ใน 2 ครั้งแรกของข้อความนั้น · รอ MOCK_DELAY_MS ก่อน chunk แรก · chunk แรก = ส่วนหัว JSON {"category": "CAT", "intent": "...", "reply": " พร้อม logprobs (รูปแบบ OpenAI: choices[0].logprobs.content[{token, logprob, top_logprobs}]) ที่ token ของค่า category มี logprob = ln((conf+0.5)/100) (conf 100 ใช้ 0) เพื่อให้ floor(exp×100) ได้ค่าตรง · ตามด้วย x ทีละ 10 ตัวทุก 100 ms · ปิดด้วย "} · chunk usage (completion_tokens) · data: [DONE] · header X-Upstream = UPSTREAM_NAME · GET /health เหมือนเดิม · เลิกใช้ /v1/detect
ไฟล์ผลที่ต้องเขียน: /workspace/plans/supporttriage/app/mock-ai/ (โฟลเดอร์ทำงานร่วมของทีม = /workspace/plans/supporttriage/app)
เกณฑ์เสร็จ (ต้องตรวจได้): node --check mock-ai/server.js ผ่าน · รันด้วย node บนพอร์ตว่างแล้วยิงแบบ stream ได้ chunk ข้อความ x ละ 10 ตัวห่าง 100 ms · conf_pct ที่คำนวณจาก logprobs ตรงกับส่วนนำทุกค่า 0–100 · poison/fail2 ทำงานเหมือนเดิม · Dockerfile ยังใช้ได้
ไฟล์ของบล็อกก่อนหน้าที่ต้องอ่านก่อนเริ่ม (อ่านเองจากไฟล์ ไม่ต้องให้ใครส่งเนื้อหามา):
- /workspace/plans/supporttriage/app/ai/common/ (ผลของ B03: แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด)
ห้ามแก้หรือลบไฟล์ของบล็อกอื่น เขียนเฉพาะ mock-ai/
ห้ามทำงานนอกโฟลเดอร์ app/ ของแผนนี้
เมื่อเสร็จ ตอบสั้น ๆ 1–2 บรรทัดว่าเขียนไฟล์อะไร (path) และผ่านเกณฑ์เสร็จหรือไม่
```

---

## Phase D · ทดสอบเว็บโหมดจำลอง (`D1–D5`)

D1, D2, D4 และ D5 ทำในเซสชัน Claude Code เดียวกันตามข้อความ "ทำต่อเลย" ด้านบน โดยยึดข้อกำหนดของระยะ D ในโจทย์กลาง D3 ใช้พรอมต์นี้กับ Codex CLI (บัญชี `cyolo1`)

### D3 · ตรวจไขว้ Test Plan

```text
คุณเป็นผู้ตรวจไขว้ Test Plan ของ SupportTriage โจทย์ 05 แทร็ก B (การบ้าน CWN ระยะ D3) ผู้เขียนแผนคือ Claude Code คุณเป็น Codex จึงเป็นคนละค่ายกัน

อ่านไฟล์เหล่านี้:
- แผนที่ต้องตรวจ: /workspace/cwn-id24-track-b/hw/test/TEST-PLAN.md
- สคริปต์ที่รันจริง: /workspace/cwn-id24-track-b/hw/test/e2e/cases.mjs
- ข้อกำหนด: /workspace/cwn-id24-track-b/hw/docs/REQUIREMENTS.md และ /workspace/cwn-id24-track-b/hw/docs/TEST-DATA.md
- โจทย์: /workspace/_course/05_Final_Homework/problems/05_supporttriage.md และหัวข้อ "กติกากลาง" "ระยะ D" ใน /workspace/_course/05_Final_Homework/README.md

ห้ามเปิด /workspace/cwn-id24-track-b/hw/docs/BUGS-SECRET.md และ /workspace/cwn-id24-track-b/hw/app/web/lib/rules.js เพราะจะทำให้การล่าบั๊ก (D5) ไม่เป็นกลาง ห้ามแก้ไฟล์ใด ห้ามรันชุดทดสอบ ห้ามสั่ง docker เพราะมีการรันอยู่

ตรวจว่า:
1. มี Test Case ขั้นต่ำของโจทย์ครบ และผลที่คาดตรงกับโจทย์ทุกข้อ
2. ค่าขอบของทุกกติกามีครบทั้ง 3 จุด (ต่ำกว่า เท่ากับ สูงกว่า) ถ้าขาดจุดใดให้บอก
3. ผลที่คาดวัดได้จริง และสคริปต์ตรวจตามที่แผนเขียนจริง ไม่ใช่ผ่านเสมอ
4. กติกาหรือ FR ใดถูกอ้างในตารางตรวจย้อน แต่ Test Case ที่อ้างไม่ได้ทดสอบเรื่องนั้นจริง
5. Exit Criteria เป็นตัวเลขและตัดสินได้

ตอบเป็น Markdown ภาษาไทย เริ่มด้วยตารางคอลัมน์: ข้อ | ความรุนแรง (สูง/กลาง/ต่ำ) | Test Case หรือหัวข้อ | ปัญหา | ข้อเสนอ
- รหัสข้อเป็น PR-01, PR-02, ...
- "สูง" ใช้เฉพาะข้อที่ทำให้บั๊กจริงหลุด หรือทำให้ไม่ผ่านเกณฑ์ของการบ้าน
- ใส่เฉพาะปัญหาที่ยืนยันได้จากไฟล์ อ้างบรรทัดหรือรหัสข้อ ไม่ต้องหาให้ครบจำนวน
ปิดท้ายด้วย 1–3 บรรทัดว่าส่วนใดตรวจแล้วถูกต้อง
```

---

## Phase M · C · E

รันจริงบน Modal เมื่อ 19 ธ.ค. 2569 บน 2 × NVIDIA L40S สองรอบแรกล้มกลางทาง รอบที่ 3 ครบทุกขั้น ขั้นตอนทั้งหมดอยู่ใน [`app/RUNBOOK-MODAL.md`](app/RUNBOOK-MODAL.md)

| รอบ | เวลา (น.) | แอป | ผล | หลักฐาน |
|---|---|---|---|---|
| 1 | 13:36–14:00 | `ap-cmdccqHJvPVvLSYQK166ap` | เทรนเสร็จ แล้วหยุดก่อนช่วงวัดผล เพราะ NGINX ไม่รับกุญแจ API ยาว 43 ตัวอักษร (`map_hash_bucket_size` ค่าเริ่มต้น 64) | branch `evidence-live-run1` |
| 2 | 14:30–15:17 | `ap-mRQo55uzdixLt5jOxsKDVV` | เทรนด้วย DDP ครบ 500 step แล้ว process ของ GPU ทั้งสองใบรอกันเองจนหมดเวลา | branch `evidence-live-run2` |
| 3 | 16:18–17:56 | `ap-bTBjNCT4E9gSZXPKfPIvwK` | ครบทุกขั้น ผลทั้งหมดใน `results/` มาจากรอบนี้รอบเดียว | branch `evidence-live` |

สิ่งที่แก้ก่อนรอบ 3: เทรนด้วย GPU ใบเดียว (batch รวม 32 เท่าเดิม) · หยุดขั้นเทรนเมื่อล็อกไม่ขยับ 6 นาที · ขั้นที่ล้มรอซ่อมแล้วรันซ้ำได้ · ซ้อม `session.py` และ `train_qwen.py` ตัวจริงครบทุกขั้นบนเครื่องผู้สอบ โดยใช้ vLLM และ `nvidia-smi` จำลอง พร้อมจงใจให้เทรนค้างและ NGINX ล้ม

### ข้อความของผู้สอบถึง Claude Code

| เรื่อง | ข้อความที่พิมพ์จริง |
|---|---|
| อนุมัติให้เช่าเครื่องและรัน | เตรียมให้แล้ว อนุมัติ รันแทร็ก A แล้วต่อ B เลย |
| ยืนยันรุ่น GPU และให้ทำต่อ | ใช้ L40S ตามแผนเลย ทำต่อได้เลย |
| หลังรอบ 1 หยุด: อนุมัติเปลี่ยนชื่อ branch และรันรอบ 2 | เปลี่ยนชื่อ branch evidence-live ได้ + เติมเงินเพิ่มแล้ว continue |
| หลังรอบ 2 ล้ม: อนุมัติเปลี่ยนชื่อ branch และรันรอบ 3 | อนุมัติ เปลี่ยนชื่อ branch แล้วรันแทร็ก B รอบ 3 เลย |
| ผลอ่านข้อความด้วยตา (M4b) | _รอผู้สอบตอบ_ |

### คำสั่งที่รันจริง

| ขั้น | คำสั่ง | ผล |
|---|---|---|
| M1–M4a · C2–C4 | `modal run --detach ai/modal/session.py` | ทำทุกขั้นในเครื่องเดียวต่อเนื่อง |
| M2 timelapse | `node dashboard/dashboard_server.mjs` และ `node dashboard/capture_timelapse.mjs` ทุก 20 วินาที | 172 ภาพ · `train.mp4` และ `eval.mp4` |
| C1 | `node dashboard/run_c1.mjs --manifest <manifest.csv> --e2e ../results/deploy/E2E.md --gif ../evidence/gif/gpu-e2e.gif` | `C1 OK` · [E2E.md](results/deploy/E2E.md) |
| ปล่อยขั้นถัดไป | `curl -X POST -H "X-Control-Token: …" "$METRICS_URL/advance"` | `{"advanced": "serve / C1"}` |
| C3 ฉาก GPU | `node dashboard/record_gpu_scene.mjs record --name gpu-load --seconds 27 --feed 4` แล้ว `cut --from 5 --seconds 20` | [gpu-load.gif](evidence/gif/gpu-load.gif) |
| C4 ฉาก GPU | `node dashboard/record_gpu_scene.mjs record --name gpu-failover --seconds 110 --advance failover` แล้ว `cut --from 25 --seconds 20 --timeline …` | [gpu-failover.gif](evidence/gif/gpu-failover.gif) |
| M4b | ผู้สอบอ่าน 30 ข้อความที่โมเดลก่อนและหลังเทรนตอบไม่ตรงกันบนเครื่องตัวเอง แล้วเลือกหมวดที่ถูกเอง | [COMPARE.md](results/train/COMPARE.md) ข้อ 5 |
| E1 | `modal volume get hw-results …` · `modal app list` · `modal billing report --for today -r h --show-resources --csv` · `node dashboard/record_modal_backcheck.mjs` | [cost.md](results/cost.md) และไฟล์ปิดงานบน `evidence-live` |

`COMPARE.md` · `SERVING.md` (C5) และ `DELIVERY.md` (E3) เขียนโดย Claude Code จากไฟล์ผลดิบใน `results/` และ `test/`
