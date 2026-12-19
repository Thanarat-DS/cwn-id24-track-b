# PLAN · supporttriage

**โจทย์:** ทำ SupportTriage (การบ้าน CWN ข้อ 05 · แทร็ก B · ผู้สอบ 24 · ป้าย hw-24b-hjtve1 · nonce hjtve19osqrc · SEED 3087661545) ให้ครบ 2 ส่วน: (1) pipeline ฝั่ง GPU รันบน Modal (ผู้สอนอนุมัติให้ใช้แทน Vast.ai) ใน container เดียวที่มี GPU รุ่นเดียวกัน 2 ใบ (≥ 24 GB ต่อใบ) ต่อเนื่องครั้งเดียว: recorder → M1 split → เทรน LoRA/QLoRA ของ Qwen/Qwen3-4B-Instruct-2507 ≤ 60 นาที → serve vLLM 2 replica หลัง NGINX → วัด validation + ชุดวัดผลลับ → ต่อเว็บ (C1) → loadgen → failover → teardown (2) เว็บส่วนสตรีมคำตอบร่าง (Dispatcher เรียก vLLM แบบ stream + logprobs · SSE ถึงเบราว์เซอร์ · mock-ai ที่เลียนแบบ API เดียวกัน) · ฐานโค้ดเดิม (Next.js + PostgreSQL + mock + กติกา R1–R4 ใน web/lib/rules.js ใช้ได้แล้ว แต่ Dispatcher ยังเรียก /v1/detect และไม่มีสตรีม) อยู่ที่ /workspace/cwn-id24-track-b/hw/app · กติกาเต็มอ่านที่ /workspace/_course/05_Final_Homework/README.md (หัวข้อ 2 แทร็ก · กติกากลาง · ค่าที่ได้จาก nonce · ระยะ M และ C · การวัดคุณภาพบนชุดวัดผลลับ · การวัด Serving · ระบบหลักฐาน · รูปแบบล็อก NGINX · schema ของ predictions.jsonl · ข้อกำหนดของเว็บเพื่อการตรวจ · รูปแบบของไฟล์ผล · K1–K15) และ /workspace/_course/05_Final_Homework/problems/05_supporttriage.md · ของ Modal แทน Vast: ป้ายเครื่อง = ชื่อ Modal app 'hw-24b-hjtve1' · instance id = MODAL_TASK_ID · หน้า Instances = หน้า Apps ของ Modal · billing = Modal Usage · สัญญา AI (ใช้ร่วมทุกบล็อก): POST /v1/chat/completions ผ่าน NGINX 127.0.0.1:8080 header Authorization: Bearer <AI_API_KEY> · body {model:'trained' (LoRA) หรือ 'baseline' (โมเดลตั้งต้นไม่มี adapter · vLLM ตัวเดียวกัน --served-model-name baseline --enable-lora --lora-modules trained=<adapter>), messages:[system=SYSTEM_PROMPT, user=ข้อความลูกค้า], temperature:0, max_tokens:256, stream:true, stream_options:{include_usage:true}, logprobs:true, top_logprobs:1} · คำตอบของโมเดล = JSON {"category","intent","reply"} · answer = {category (ตัวพิมพ์ใหญ่ ตัดช่องว่าง), intent (ตัวพิมพ์เล็ก), conf_pct = ⌊exp(ผลรวม logprob ของ token ที่ประกอบเป็นค่า category) × 100⌋, reply_len (จำนวน code point ของ reply หลังตัดช่องว่าง)} · แปลง JSON ไม่ได้ = answer null · raw = {text, logprobs:[{token, logprob}] เฉพาะ token ของค่า category, completion_tokens} · SYSTEM_PROMPT มีรายชื่อ 11 หมวดและ 27 เจตนา เก็บที่ ai/common/prompt.json ไฟล์เดียว ใช้ทั้ง Baseline · โมเดลที่เทรน · Serving benchmark · เว็บ · กติการ่วมทุกบล็อก: ห้ามแก้ /workspace/t0_kit/recorder.py (sha256 954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a) · ห้ามเปิดอ่านข้อความใน hidden_eval/*.txt หรือส่งออกนอก Modal (บนเครื่องเรามีเฉพาะ /workspace/t0_kit/p05/hidden_eval/manifest.csv: id,sha256) · ห้ามใช้แถว i mod 10 = 9 ของ Dataset · ห้ามใส่ token/key/รหัสผ่านในไฟล์ (GitHub ใช้ Modal Secret 'gh-evidence' ตัวแปร GH_EVIDENCE_TOKEN · AI_API_KEY สุ่มตอนเริ่ม session แล้วเขียนลงไฟล์ include ที่ไม่ commit) · ห้ามสั่ง modal run/deploy/serve หรือใช้ GPU จริงระหว่างสร้าง (ทดสอบแบบ static/CPU เท่านั้น) · ห้ามสร้าง/หยุด/ลบ docker container หรือ volume · โหลด Dataset สาธารณะ bitext/Bitext-customer-support-llm-chatbot-training-dataset จาก Hugging Face มาทดสอบบนเครื่องเราได้ (cache ที่ /workspace/datasets/hf-cache) · บน Modal: volume 'hw-data' mount ที่ /data (/data/hidden_eval_p05/<id>.txt + manifest.csv · /data/t0_kit/recorder.py · /data/hf = HF_HOME) · ผลทั้งหมดเขียนลง ~/hw/results/ ขณะรัน · phase file ~/hw/PHASE · สัญญา metrics server (พอร์ต 9000 ใน container เปิดออกด้วย modal.forward): GET /metrics → JSON {utc, phase, nonce, tag, evidence_sha, gpus:[{index,util,mem_used,mem_total,temp,power}], train_log:[แถวล่าสุด], val_log:[...], eval_progress:{baseline:{done,errors,upstreams}, trained:{done,errors,upstreams}, total}} · POST /frame?name=<phase>_NNNN.jpg (body JPEG) → บันทึกที่ ~/evidence/evidence/live/timelapse/frames/<name> · POST /advance → ปล่อย gate ถัดไป · POST ทุกตัวต้องมี header X-Control-Token ที่ session พิมพ์ตอนเริ่ม

วางแผนเมื่อ 18/12/2026 22:22 · MAX_AGENTS 6 · บัญชี cyolo1, yolo1, yolo2 · ตัวปรับเวลา k {"cyolo": 0.1019, "debate": 0.3259, "yolo": 0.5716, "review": 0.5912, "*": 0.3188}

> แผนนี้ยังไม่ได้รันจริง — KC-QUEST เลือกบัญชีจากโควตา แล้วจำลองเวลาตาม dependency

## 1) โควตาของแต่ละบัญชี

| บัญชี | แพลน | ใช้ไป 5 ชม. | ใช้ไปสัปดาห์ | headroom | รีเซ็ต/หมดอายุ (ชม.) | U | slot | ที่มา |
|---|---|---|---|---|---|---|---|---|
| cyolo1 | go | 0% | 0% | **100%** | 719.0 | 0.032 | 3 | team.py quota |
| yolo1 | default | 77% | 90% | **10%** | 75.6 | 0.241 | 1 | team.py quota |
| yolo2 | default | 77% | 90% | **10%** | 75.6 | 0.241 | 1 | team.py quota |


## 2) DAG + สกิล + บัญชี

![DAG](dag.png)

**สายวิกฤต:** B02 → B06 → B07 → B08 → B09 → B12 → B13 · ยาว 11.1M tok

## 3) ตารางแจกงาน (เหตุผล KC-QUEST ทุกบล็อก)

| บล็อก | สกิล | ชื่อ | ขนาด · c | รอ | rank | บัญชี (บทบาท) | เริ่ม–จบ (นาที) | เหตุผล KC-QUEST |
|---|---|---|---|---|---|---|---|---|
| **B02** | ⚖️ debate | ตัดสินค่าเทรน + รุ่น GPU + ค่า vLLM | M · 1.5 | – | 11.1 | yolo1 (ตอบ), cyolo1 (ตอบ), yolo2 (ตัดสิน) | 0.0–7.3 | ตอบ: yolo1 28.5 (U=0.241 F=0.049 S=0.191 S=1.0 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% · อันดับ 2 yolo2 28.5 <br> ตอบ: cyolo1 26.3 (U=0.032 F=0.005 S=0.961 S=0.7 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% <br> ตัดสิน: yolo2 28.2 (U=0.241 F=0.015 S=0.218 S=1.0 L=0.0) · 0.45M ≈ 5ชม. 1.17% / สัปดาห์ 0.15% |
| B01 | ⚙️ cyolo | โครง Modal (common.py) | S · 0.6 | – | 10.2 | cyolo1 (ทำ) | 0.0–0.8 | ทำ: cyolo1 21.8 (U=0.032 F=0.002 S=0.945 S=0.643 L=0.333) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% |
| B03 | ⚙️ cyolo | แกนกลาง: prompt · แปลงคำตอบ · conf · R1–R4 · ตัวชี้วัด | M · 1.5 | B01 | 9.6 | cyolo1 (ทำ) | 0.8–2.7 | ทำ: cyolo1 20.7 (U=0.032 F=0.005 S=0.906 S=0.605 L=0.333) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| B11 | ⚙️ cyolo | Dashboard + timelapse + วิดีโอย้อนตรวจ (พอร์ตจากแทร็ก A) | S · 0.6 | B01 | 2.1 | cyolo1 (ทำ) | 0.8–1.5 | ทำ: cyolo1 10.0 (U=0.032 F=0.002 S=0.891 S=0.132 L=0.667) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% |
| B04 | ⚙️ cyolo | M1: split · DATA-CARD · ข้อมูลเทรน · prompt.md · K6 | M · 1.5 | B03 | 8.1 | cyolo1 (ทำ) | 2.7–4.6 | ทำ: cyolo1 18.5 (U=0.032 F=0.005 S=0.852 S=0.511 L=0.333) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| B10 | ⚙️ cyolo | เว็บ: Dispatcher สตรีม + SSE + หน้ารายละเอียด | L · 3 | B03 | 5.1 | cyolo1 (ทำ) | 2.7–6.5 | ทำ: cyolo1 11.2 (U=0.032 F=0.01 S=0.774 S=0.321 L=0.667) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% |
| B14 | ⚙️ cyolo | mock-ai แบบ OpenAI สตรีม ตามรูปแบบจำลองของโจทย์ | M · 1.5 | B03 | 3.6 | cyolo1 (ทำ) | 4.6–6.5 | ทำ: cyolo1 9.1 (U=0.032 F=0.005 S=0.735 S=0.227 L=0.667) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| **B06** | ⚙️ cyolo | Serving: vLLM 2 replica + NGINX (c1 · c2 · c3) | M · 1.5 | B01, B02 | 9.6 | cyolo1 (ทำ) | 7.3–9.2 | ทำ: cyolo1 20.9 (U=0.032 F=0.005 S=0.696 S=0.605 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| B05 | ⚙️ cyolo | สคริปต์เทรน LoRA/QLoRA ≤ 60 นาที | M · 1.5 | B02, B04 | 6.6 | cyolo1 (ทำ) | 7.3–9.2 | ทำ: cyolo1 14.1 (U=0.032 F=0.005 S=0.657 S=0.416 L=0.333) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| **B07** | ⚙️ cyolo | M3 + C2: client สตรีม · วัด validation และชุดลับ · COMPARE.md | M · 1.5 | B03, B06 | 8.1 | cyolo1 (ทำ) | 9.2–11.2 | ทำ: cyolo1 18.3 (U=0.032 F=0.005 S=0.618 S=0.511 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| **B08** | ⚙️ cyolo | C3 + C4: loadgen สตรีม 3 แบบ + failover | M · 1.5 | B07 | 6.6 | cyolo1 (ทำ) | 11.2–13.1 | ทำ: cyolo1 16.3 (U=0.032 F=0.005 S=0.579 S=0.416 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |
| **B09** | 🔍 review | Modal session: recorder + phase + ทุกขั้นในเครื่องเดียว | L · 3 | B04, B05, B06, B07, B08 | 5.1 | cyolo1 (ทำ), yolo2 (ตรวจ) | 13.1–39.7 | ทำ: cyolo1 13.8 (U=0.032 F=0.01 S=0.501 S=0.321 L=0.0) · 3.00M ≈ 5ชม. 7.8% / สัปดาห์ 0.98% <br> ตรวจ: yolo2 20.0 (U=0.241 F=0.03 S=0.195 S=0.459 L=0.0) · 0.90M ≈ 5ชม. 2.34% / สัปดาห์ 0.29% · อันดับ 2 yolo1 19.7 |
| **B12** | 🧠 yolo | RUNBOOK การรันบน Modal + ต่อเว็บโหมด GPU | S · 0.6 | B09, B10, B14 | 2.1 | yolo2 (ทำ) | 39.7–42.5 | ทำ: yolo2 15.6 (U=0.241 F=0.02 S=0.179 S=0.189 L=0.0) · 0.60M ≈ 5ชม. 1.56% / สัปดาห์ 0.2% · อันดับ 2 yolo1 15.5 |
| **B13** | ⚙️ cyolo | รวม + ทดสอบ static/CPU | M · 1.5 | B11, B12 | 1.5 | cyolo1 (ทำ) | 42.5–44.4 | ทำ: cyolo1 9.7 (U=0.032 F=0.005 S=0.462 S=0.095 L=0.0) · 1.50M ≈ 5ชม. 3.9% / สัปดาห์ 0.49% |

## 4) Gantt แผน

![Gantt](gantt-plan.png)

## 5) รอบแจกงาน

| นาทีที่ | บล็อกที่เริ่ม |
|---|---|
| 0 | B02→yolo1+cyolo1+yolo2, B01→cyolo1 |
| 0.8 | B03→cyolo1, B11→cyolo1 |
| 2.7 | B04→cyolo1, B10→cyolo1 |
| 4.6 | B14→cyolo1 |
| 7.3 | B06→cyolo1, B05→cyolo1 |
| 9.2 | B07→cyolo1 |
| 11.2 | B08→cyolo1 |
| 13.1 | B09→cyolo1+yolo2 |
| 39.7 | B12→yolo2 |
| 42.5 | B13→cyolo1 |

## 6) สรุป

- บล็อก 14 · แจกได้ 14 · agent พร้อมกันสูงสุด 5/6
- เวลาประมาณ 44.4 นาที (แท่ง Gantt) · ไฟล์ผลของทีม: `/workspace/plans/supporttriage/app/`


> หัวข้อ 7 และ 8 เขียนเพิ่มเมื่อ 19 ธ.ค. 2569 หลังทีมรันจบ ส่วนหัวข้อ 1–6 เป็นแผนก่อนรันที่ไม่ได้แก้

## 7) บล็อกที่เสี่ยงที่สุด

**B09 · Modal session** เสี่ยงที่สุด ด้วยเหตุผล 3 ข้อ:

1. อยู่บนสายวิกฤต (B02 → B06 → B07 → B08 → B09 → B12 → B13) และใช้เวลาตามแผน 26.6 จาก 44.4 นาที
2. ต้องรอผลของ 5 บล็อก (B04 B05 B06 B07 B08) ถ้าชื่อ argument หรือที่อยู่ไฟล์ไม่ตรงกันจุดเดียว session จะล้มกลางทาง
3. ทดสอบจริงไม่ได้ก่อนเช่า GPU และต้องเช่าต่อเนื่องครั้งเดียว ข้อผิดพลาดที่หลุดไปจึงเสียทั้งเงินและหลักฐาน

การลดความเสี่ยงในแผนคือใช้สกิล `review` ให้ผู้เขียนกับผู้ตรวจอยู่คนละค่าย (Codex เขียน · Claude ตรวจ) และให้ B13 ทดสอบโดยไม่เรียก Modal

## 8) What-if: บัญชีผู้ตรวจของ B09 โควตาหมดกลางทาง

| เรื่อง | ผล |
|---|---|
| B09 | รอบตรวจล้ม บล็อกเป็น `failed` งานที่ผู้เขียนทำไว้ยังอยู่ในโฟลเดอร์ |
| B12 และ B13 | เป็น `blocked` เพราะรอ B09 |
| บล็อกอื่น 11 บล็อก | ไม่กระทบ เพราะจบก่อนแล้ว |
| ย้ายบัญชี | ใช้บัญชีฝั่ง Claude อื่นตรวจแทนได้ ถ้าทุกบัญชีหมดต้องรอรอบรีเซ็ต 5 ชั่วโมง เพราะผู้ตรวจต้องอยู่คนละค่ายกับผู้เขียน |

**วิธีกู้:** เพิ่มบัญชีฝั่ง Claude หรือรอรีเซ็ต แล้วสั่ง `team.py run <graph> --resume <run_id>` ระบบรันใหม่เฉพาะ B09, B12 และ B13 กรณีนี้เกิดขึ้นจริง 2 ครั้ง ดูใน [REPORT.md](REPORT.md)
