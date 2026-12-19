# REPORT · supporttriage

**run:** `supporttriage-20261218-222315` · `/workspace/.agent-team/supporttriage-20261218-222315` · โจทย์: ทำ SupportTriage (การบ้าน CWN ข้อ 05 · แทร็ก B · ผู้สอบ 24 · ป้าย hw-24b-hjtve1 · nonce hjtve19osqrc · SEED 3087661545) ให้ครบ 2 ส่วน: (1) pipeline ฝั่ง GPU รันบน Modal (ผู้สอนอนุมัติให้ใช้แทน Vast.ai) ใน container เดียวที่มี GPU รุ่นเดียวกัน 2 ใบ (≥ 24 GB ต่อใบ) ต่อเนื่องครั้งเดียว: recorder → M1 split → เทรน LoRA/QLoRA ของ Qwen/Qwen3-4B-Instruct-2507 ≤ 60 นาที → serve vLLM 2 replica หลัง NGINX → วัด validation + ชุดวัดผลลับ → ต่อเว็บ (C1) → loadgen → failover → teardown (2) เว็บส่วนสตรีมคำตอบร่าง (Dispatcher เรียก vLLM แบบ stream + logprobs · SSE ถึงเบราว์เซอร์ · mock-ai ที่เลียนแบบ API เดียวกัน) · ฐานโค้ดเดิม (Next.js + PostgreSQL + mock + กติกา R1–R4 ใน web/lib/rules.js ใช้ได้แล้ว แต่ Dispatcher ยังเรียก /v1/detect และไม่มีสตรีม) อยู่ที่ /workspace/cwn-id24-track-b/hw/app · กติกาเต็มอ่านที่ /workspace/_course/05_Final_Homework/README.md (หัวข้อ 2 แทร็ก · กติกากลาง · ค่าที่ได้จาก nonce · ระยะ M และ C · การวัดคุณภาพบนชุดวัดผลลับ · การวัด Serving · ระบบหลักฐาน · รูปแบบล็อก NGINX · schema ของ predictions.jsonl · ข้อกำหนดของเว็บเพื่อการตรวจ · รูปแบบของไฟล์ผล · K1–K15) และ /workspace/_course/05_Final_Homework/problems/05_supporttriage.md · ของ Modal แทน Vast: ป้ายเครื่อง = ชื่อ Modal app 'hw-24b-hjtve1' · instance id = MODAL_TASK_ID · หน้า Instances = หน้า Apps ของ Modal · billing = Modal Usage · สัญญา AI (ใช้ร่วมทุกบล็อก): POST /v1/chat/completions ผ่าน NGINX 127.0.0.1:8080 header Authorization: Bearer <AI_API_KEY> · body {model:'trained' (LoRA) หรือ 'baseline' (โมเดลตั้งต้นไม่มี adapter · vLLM ตัวเดียวกัน --served-model-name baseline --enable-lora --lora-modules trained=<adapter>), messages:[system=SYSTEM_PROMPT, user=ข้อความลูกค้า], temperature:0, max_tokens:256, stream:true, stream_options:{include_usage:true}, logprobs:true, top_logprobs:1} · คำตอบของโมเดล = JSON {"category","intent","reply"} · answer = {category (ตัวพิมพ์ใหญ่ ตัดช่องว่าง), intent (ตัวพิมพ์เล็ก), conf_pct = ⌊exp(ผลรวม logprob ของ token ที่ประกอบเป็นค่า category) × 100⌋, reply_len (จำนวน code point ของ reply หลังตัดช่องว่าง)} · แปลง JSON ไม่ได้ = answer null · raw = {text, logprobs:[{token, logprob}] เฉพาะ token ของค่า category, completion_tokens} · SYSTEM_PROMPT มีรายชื่อ 11 หมวดและ 27 เจตนา เก็บที่ ai/common/prompt.json ไฟล์เดียว ใช้ทั้ง Baseline · โมเดลที่เทรน · Serving benchmark · เว็บ · กติการ่วมทุกบล็อก: ห้ามแก้ /workspace/t0_kit/recorder.py (sha256 954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a) · ห้ามเปิดอ่านข้อความใน hidden_eval/*.txt หรือส่งออกนอก Modal (บนเครื่องเรามีเฉพาะ /workspace/t0_kit/p05/hidden_eval/manifest.csv: id,sha256) · ห้ามใช้แถว i mod 10 = 9 ของ Dataset · ห้ามใส่ token/key/รหัสผ่านในไฟล์ (GitHub ใช้ Modal Secret 'gh-evidence' ตัวแปร GH_EVIDENCE_TOKEN · AI_API_KEY สุ่มตอนเริ่ม session แล้วเขียนลงไฟล์ include ที่ไม่ commit) · ห้ามสั่ง modal run/deploy/serve หรือใช้ GPU จริงระหว่างสร้าง (ทดสอบแบบ static/CPU เท่านั้น) · ห้ามสร้าง/หยุด/ลบ docker container หรือ volume · โหลด Dataset สาธารณะ bitext/Bitext-customer-support-llm-chatbot-training-dataset จาก Hugging Face มาทดสอบบนเครื่องเราได้ (cache ที่ /workspace/datasets/hf-cache) · บน Modal: volume 'hw-data' mount ที่ /data (/data/hidden_eval_p05/<id>.txt + manifest.csv · /data/t0_kit/recorder.py · /data/hf = HF_HOME) · ผลทั้งหมดเขียนลง ~/hw/results/ ขณะรัน · phase file ~/hw/PHASE · สัญญา metrics server (พอร์ต 9000 ใน container เปิดออกด้วย modal.forward): GET /metrics → JSON {utc, phase, nonce, tag, evidence_sha, gpus:[{index,util,mem_used,mem_total,temp,power}], train_log:[แถวล่าสุด], val_log:[...], eval_progress:{baseline:{done,errors,upstreams}, trained:{done,errors,upstreams}, total}} · POST /frame?name=<phase>_NNNN.jpg (body JPEG) → บันทึกที่ ~/evidence/evidence/live/timelapse/frames/<name> · POST /advance → ปล่อย gate ถัดไป · POST ทุกตัวต้องมี header X-Control-Token ที่ session พิมพ์ตอนเริ่ม

## ตารางบล็อก (แผน vs จริง)

| บล็อก | สกิล | บัญชีแผน | บัญชีจริง | นาทีแผน | นาทีจริง | tokens (ไม่รวม cache read) | ครั้ง | สถานะ | ไฟล์ผล |
|---|---|---|---|---|---|---|---|---|---|
| B01 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 0.76 | 0.60 | 7,629 | 1 | ok | ✅ ai/modal/common.py |
| **B02** | ⚖️ debate | yolo1(ตอบ), cyolo1(ตอบ), yolo2(ตัดสิน) | cyolo1(ตอบ), yolo2(ตอบ), yolo1(ตัดสิน) | 7.33 | 1.38 | 65,008 | 3 | ok | ✅ ai/decision/TRAIN-DECISION.md |
| B03 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 1.80 | 40,932 | 1 | ok | ✅ ai/common/ |
| B04 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 2.25 | 25,095 | 1 | ok | ✅ ai/data/ |
| B05 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 5.27 | 43,670 | 1 | ok | ✅ ai/train/ |
| **B06** | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 2.97 | 39,487 | 1 | ok | ✅ ai/serve/ |
| **B07** | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 4.58 | 58,251 | 1 | ok | ✅ ai/eval/ |
| **B08** | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 4.37 | 45,824 | 1 | ok | ✅ ai/loadgen/ |
| **B09** | 🔍 review | cyolo1(ทำ), yolo2(ตรวจ) | cyolo1(ทำ), yolo2(ตรวจ), yolo3(ตรวจ) | 26.60 | 4.60 | 1,560,527 | 12 | ok | ✅ ai/modal/session.py |
| B10 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 3.82 | 6.38 | 85,706 | 1 | ok | ✅ web/ |
| B14 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 4.08 | 13,781 | 1 | ok | ✅ mock-ai/ |
| B11 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 0.76 | 1.38 | 22,631 | 1 | ok | ✅ dashboard/ |
| **B12** | 🧠 yolo | yolo2(ทำ) | yolo3(ทำ) | 2.86 | 2.52 | 109,313 | 1 | ok | ✅ RUNBOOK-MODAL.md |
| **B13** | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 1.91 | 3.55 | 62,524 | 1 | ok | ✅ SMOKE.md |

- tokens รวมของบล็อก **2,180,378** = ผลรวมจาก ledger ของ run (27 การเรียก) **2,180,378** ✅ ตรงกัน
- การเรียกที่ไม่ใช่บล็อก (ตรวจความพร้อม ฯลฯ): 0 ครั้ง · 0 tokens (ไม่นับในตาราง)
- เวลารวม: แผน 44.4 นาที · จริง 618.2 นาที
- บล็อกเสร็จ 14/14

## ภาพ

![Gantt จริง](gantt-actual.png)

![แผน vs จริง](compare.png)

## ความต่างระหว่างแผนกับของจริง

- B09: แผน cyolo1(ทำ), yolo2(ตรวจ) → จริง cyolo1(ทำ), yolo2(ตรวจ), yolo3(ตรวจ)
- B12: แผน yolo2(ทำ) → จริง yolo3(ทำ)
- (export ส่งเป็นฝั่ง yolo/cyolo ไม่ผูกบัญชี เพื่อให้ failover ของ agent-team ทำงาน → agent-team เลือกบัญชีในฝั่งเองตามโหลด/โควตา ดู references/run.md)
- event worker_stop:  → โควตา 100% ≥ เกณฑ์ 95%
- event worker_stop:  → โควตา 100% ≥ เกณฑ์ 95%
- event worker_switch: B12 yolo3→ บัญชี yolo3 หยุดรับงาน: โควตา 100% ≥ เกณฑ์ 95%

## ตัวปรับเวลา k (calib.json)

`/workspace/plans/calib.json`: {"cyolo": 0.1839, "debate": 0.0615, "review": 0.1022, "yolo": 0.5035}

k = นาทีจริง ÷ นาทีแผน (ก่อนคูณ k) แยกตามสกิล · `plan` ครั้งถัดไปคูณเวลาแต่ละบล็อกด้วย k ของสกิลนั้น

## บล็อกที่คลาดจากแผนมากที่สุด

**B09** คลาดมากที่สุด: แผน 26.6 นาที แต่เวลาทำงานจริงรวม 78.2 นาที จากการเรียก 12 ครั้ง และใช้ 1,560,527 token หรือ 72% ของทั้ง run ตารางด้านบนแสดง 4.60 นาที เพราะ `state.json` เก็บเฉพาะการรันครั้งสุดท้าย

**สาเหตุ:** ผู้ตรวจ (Claude) โควตาหมดกลางการตรวจ 2 ครั้ง agent-team จึงเริ่มวงจรเขียนและตรวจใหม่ทุกครั้งที่ resume รวม 3 ชุด ส่วนการตรวจที่จบพบจุดผิดจริงและต้องแก้ 3 รอบ

| ชุด | เวลา (UTC+7) | รอบ | ผล |
|---|---|---|---|
| 1 | 18 ธ.ค. 22:36–23:18 | เขียน 2 · ตรวจ 2 | รอบ 1 ให้แก้ · รอบ 2 ล้มเพราะโควตาของ `yolo2` หมด |
| 2 | 19 ธ.ค. 00:12–00:44 | เขียน 3 · ตรวจ 3 | รอบ 1 และ 2 ให้แก้ · รอบ 3 ล้มเพราะโควตาของ `yolo3` หมด |
| 3 | 19 ธ.ค. 08:30–08:35 | เขียน 1 · ตรวจ 1 | ผ่านในรอบแรก |

เวลารวมจริง 618.2 นาทีนับช่วงที่รอโควตารีเซ็ตและช่วงพักกลางคืนด้วย

**สิ่งที่ควรทำต่างไป:** บล็อก review ขนาดใหญ่ควรเริ่มเมื่อบัญชีผู้ตรวจมีโควตาเหลือพอสำหรับ 2 รอบ หรือแบ่ง `session.py` เป็นไฟล์ย่อยก่อนให้ตรวจ

## เหตุการณ์ระหว่างรัน

| เวลา (UTC+7) | เหตุการณ์ | สิ่งที่ทำ |
|---|---|---|
| 18 ธ.ค. 23:18 | `yolo2` โควตา 5 ชั่วโมงหมด B09 `failed` B12 และ B13 `blocked` | ผู้สอบล็อกอินบัญชี `yolo3` เพิ่ม |
| 19 ธ.ค. 00:12 | resume ด้วย `yolo3` | ผู้ตรวจพบจุดผิดของ `/frame`, `val_predictions.jsonl` และที่เก็บร่าง `COMPARE.md` แล้วแก้ครบ |
| 19 ธ.ค. 00:44 | `yolo3` โควตา 5 ชั่วโมงหมด | รอรีเซ็ต |
| 19 ธ.ค. 08:30 | resume ครั้งสุดท้าย ลดความยากของ B09 จาก 4 เป็น 3 เพื่อใช้โควตาน้อยลง | B09, B12 และ B13 เสร็จ 08:41 |

## สิ่งที่แก้เองหลังทีมส่งงาน (พบจากการทดสอบและอ่านโค้ด)

| ไฟล์ | ปัญหา | ผลถ้าไม่แก้ | วิธีแก้ | พบจาก |
|---|---|---|---|---|
| `ai/serve/launch_vllm_2gpu.sh` | `local a=… b=$a` ในบรรทัดเดียวภายใต้ `set -u` ทำให้ `port: unbound variable` | เปิด vLLM ไม่ได้เลย หลังเทรนเสร็จแล้ว | แยกบรรทัด | ซ้อม C1–C4 |
| `ai/modal/common.py` | เรียก `.env()` หลัง `add_local_dir()` · ไม่มี matplotlib ใน image | Modal ไม่ยอม build · เทรนจบแล้วล้มตอนวาดกราฟ | ย้ายลำดับ · เพิ่ม package | อ่านโค้ด + ซอร์ส Modal |
| `ai/loadgen/run_loadgen.py` | `nginx -s reload -c <ไฟล์อื่น>` ไม่สลับไฟล์ config | C1 และ C2 วัดด้วย config ของ C3 | ใช้ `nginx_active.conf` ไฟล์เดียวแล้วเขียนทับก่อน reload | ซ้อม C1–C4 |
| `ai/loadgen/run_failover.py` | เปิด vLLM กลับทั้ง 2 ตัวขณะคำขอยังค้าง · เรียกคำสั่งแบบ block event loop · ไม่ย้ายคำขอที่ค้างตอนหยุดไปช่วง [30,40) | เสีย C4c · ตัวเลขไม่ตรง K10 | เปิดกลับเฉพาะ GPU 1 หลังคำขอจบทั้งหมด · ใช้ thread · นับตามนิยามโจทย์ | อ่านโค้ด |
| `ai/eval/run_eval.py` · `ai/loadgen/run_loadgen.py` | ชุดวัดผลลับไม่ได้ใช้ prompt template เดียวกับตอนเทรน | คะแนนของโมเดลที่เทรนอาจต่ำกว่าจริง | ใช้ `build_messages()` ร่วมกัน | อ่านโค้ด |
| `ai/loadgen/run_loadgen.py` | สรุปผลจากเวลาที่ละเอียดกว่าไฟล์ดิบ | ต่างจากที่คำนวณซ้ำได้เกิน 1% เมื่อ ttft ต่ำ (K10) | คำนวณจากเวลาที่เขียนลงไฟล์ | อ่านโค้ด |
| `ai/common/triage.py` · `web/lib/dispatcher.js` | ไม่มี logprobs แล้วได้ความมั่นใจ 100% | ข้อความเรื่องเงินขึ้น ALERT โดยไม่มีหลักฐาน | ไม่มีข้อมูล = 0 | ทดสอบเว็บ |
| `mock-ai/server.js` | ส่ง logprobs เฉพาะ token ของหมวด ไม่เหมือน vLLM | V2, V3, V12, V13 ไม่ผ่าน | ส่งครบทุก token | ทดสอบเว็บ |
| `ai/modal/session.py` | ตรวจ GPU ว่างครั้งเดียวทันทีหลังเทรน · ไม่คัดลอก nginx conf 3 ไฟล์ไป `results/serving/` | อาจยกเลิกทั้งรอบ · ขาดหลักฐาน C3 | รอได้ถึง 90 วินาที · คัดลอกไฟล์ | อ่านโค้ด |
| `docker-compose.yml` | NGINX จำ IP เดิมหลัง mock ถูกสร้างใหม่ | ทุกคำขอได้ 502 | `restart: true` ใน `depends_on` | ทดสอบเว็บ |
| `nginx/nginx.conf` | จุดข้างบนคุมเฉพาะตอนสั่ง compose สร้างใหม่ ถ้า mock หยุดแล้วเปิดใหม่และ IP สลับกันยังได้ 502 | งานทุกชิ้นเป็น `ERROR` จนกว่าจะรีสตาร์ต NGINX | ถามที่อยู่จาก DNS ซ้ำด้วย `resolve` และ `resolver_timeout 1s` | สำรวจเว็บ (D1) |
| `web/app/api/batches/route.js` · `web/lib/*.js` · `mock-ai/server.js` | เพดาน 500 ตัวอักษรนับส่วนนำ · prompt ไม่ตรงกับตอนเทรน · `fail2` นับแยกตาม mock | V7, V10 และ TC-SSE-1 เสี่ยงไม่ผ่าน | แก้ตามกติกาโจทย์ | อ่านโค้ด |

ผลทดสอบเมื่อ 18 ธ.ค. 2569: เว็บโหมดจำลอง 62/62 ข้อ · ซ้อม C1–C4 ด้วย NGINX จริงและ vLLM ปลอม 20/20 ข้อ · tokenize ข้อมูลจริง 8,800 แถว ไม่มีแถวที่ถูกตัดทิ้ง · **ยังไม่ได้รันบน GPU จริง**

ข้อบกพร่องที่พบในระยะ D (19 ธ.ค.) อยู่ใน [`../test/EXPLORATION.md`](../test/EXPLORATION.md) และ [`../test/TEST-REPORT.md`](../test/TEST-REPORT.md)
