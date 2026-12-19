# board.md · run supporttriage-20261218-222315
กระดานความรู้กลาง: อ่านก่อนเริ่มงาน เพิ่มข้อค้นพบแบบต่อท้ายเท่านั้น (ระบุผู้เขียนและเวลา)

- [2026-12-18 22:24:14 · B02#A@yolo2] B02 decision = Modal L40S×2, LoRA bf16 r=16 alpha=32 all-linear, 2 epochs, bs8×accum2×DDP2 (eff 32), lr 2e-4, max_seq_len 640, est. ~32 min train; vLLM per GPU: max-model-len 2048, max-num-seqs 64, gpu-mem-util 0.90, max-lora-rank 16, prefix-caching; NGINX max_fails=1 fail_timeout=5s with proxy_next_upstream … non_idempotent (POST needs it for retry) and proxy_buffering off.

- B03 พบและยืนยันสูตร `nonce_order`: `sorted(ids, key=lambda i: sha256(f"{NONCE}:{i}"))`; SEED ใน `ai/modal/common.py` คือ 3087661545 ตรงสูตร SHA-256 ของ nonce (อ่านจาก README) · 2026-12-18 15:25:34 UTC

- [2026-12-18 22:25:45 · B03@cyolo1] `nonce_order` เรียง id ด้วย SHA-256 ของ `nonce:id`; SEED ใน B01 ตรงสูตร README.

- [2026-12-18 22:27:42 · B06@cyolo1] คอนฟิก NGINX ใช้ตัวแปร `$ai_key_valid` จาก `/root/hw/secrets/ai_key.conf`; `nginx.conf` คือ c3 ส่วน c1/c2 ใช้ไฟล์คอนฟิกแยก.

- [2026-12-18 22:28:01 · B04@cyolo1] B04 ใช้ Dataset revision `430d1a89bd93bd1fa23c16f29dd53e73f0087443`; split 8,000/800 สร้างซ้ำได้และ K6 ผ่าน.

- [2026-12-18 22:32:09 · B10@cyolo1] `mock-ai/server.js` ในชุดไฟล์ปัจจุบันยังรองรับ `/v1/detect` เท่านั้น ยังไม่มี `/v1/chat/completions` สำหรับสตรีม — ตรวจพบระหว่างทำ B10.

- [2026-12-18 22:32:18 · B07@cyolo1] `run_eval.py` เขียน validation แยกเป็น `val_predictions_baseline.jsonl` และ `val_predictions_trained.jsonl`; `compare.py` ใช้ไฟล์ทั้งคู่สร้าง `COMPARE.md`.

- [2026-12-18 22:33:18 · B05@cyolo1] B04 JSONL ใช้ฟิลด์ `messages` กับ `completion`; nonce นี้ให้ SEED `3087661545`.

- [2026-12-18 22:36:40 · B08@cyolo1] `launch_vllm_2gpu.sh` สลับ replica แต่แค่แสดงคำสั่ง reload NGINX; ผู้เรียกต้อง reload เอง.

- [2026-12-18 22:53:37 · B09#w1@cyolo1] `make_split.py` ใช้ revision ปัจจุบันของ Hugging Face แทน revision ที่ B04 บันทึกไว้; session ตรึงและตรวจ revision นั้น และกำหนด `ADAPTER_DIR` ให้ตรงกับผล B05.

- [2026-12-18 23:01:04 · B09#r1@yolo2] B09 review: `modal run ai/modal/session.py` จะ import `ai.modal.common` ใน container ไม่ได้ (Modal mount แค่ `/root/session.py` แต่ `ai` อยู่ที่ `/root/hwapp`) ต้องเพิ่ม sys.path ก่อน import

- [2026-12-18 23:01:04 · B09#r1@yolo2] B13: nginx ทั้ง 3 คอนฟิกของ B06 ตั้ง `listen 127.0.0.1:8080` ถ้า tunnel ของ Modal ต่อเข้าทางอินเทอร์เฟซของ container (ยังไม่ได้ยืนยันกับ Modal จริง) เว็บจะเข้าผ่าน `modal.forward(8080)` ไม่ได้ ควรเปลี่ยนเป็น `listen 8080;` หรือทำ relay

- [2026-12-18 23:01:04 · B09#r1@yolo2] `git clone --no-checkout` ตามด้วย `checkout --orphan` จะได้ branch ใหม่ที่มีไฟล์ทั้งหมดของ main ใน index ต้อง `git read-tree --empty` ก่อน commit แรก

- [2026-12-18 23:14:30 · B09#w2@cyolo1] ใช้ NGINX runtime copies ที่ฟัง `0.0.0.0:8080` เพื่อให้ `modal.forward(8080)` เข้าถึงได้ โดยไม่แก้คอนฟิกต้นฉบับของ B06.

- [2026-12-18 23:18:13 · team.py] บัญชี yolo2 หยุดรับงานใหม่: โควตา 100% ≥ เกณฑ์ 95% (งานที่รันอยู่ปล่อยให้จบ)

- [2026-12-19 00:23:04 · B09#r1@yolo3] `/frame` ของ `session.py` ต้องตอบ 200 และ 409 `already exists` เมื่อมีไฟล์อยู่แล้ว (ห้ามเขียนทับ) เพราะ `dashboard/capture_timelapse.mjs` เลื่อนเลขภาพเฉพาะเมื่อได้ 200 หรือ 409 แต่ตอนนี้ตอบ 201 จึงเหลือภาพเดียวที่ถูกเขียนทับซ้ำ ๆ และ K15 ไม่ผ่าน

- [2026-12-19 00:27:06 · B09#w2@cyolo1] แก้ `/frame` ให้เข้ากับ client สำหรับ timelapse แล้ว; ชื่อภาพซ้ำตอบ 409 และไม่ทับไฟล์เดิม ส่วนการบันทึกสำเร็จตอบ 200 พร้อม SHA-256.

- [2026-12-19 00:35:24 · B09#r2@yolo3] ไม่มีขั้นไหนในทีมสร้าง `results/train/val_predictions.jsonl` ตามที่ README (M3/M4a) กำหนด เพราะ `run_eval.py` เขียนแยกตามโมเดล ต้องให้ `session.py` รวมไฟล์บนเครื่องระหว่างช่วง eval เพราะถ้าสร้างทีหลัง hash จะไม่อยู่ใน heartbeat

- [2026-12-19 00:35:24 · B09#r2@yolo3] `compare.py` เขียน `COMPARE.md` ลง `~/hw/results/train` ซึ่ง recorder เฝ้าอยู่ แต่ M4b ต้องแก้ไฟล์นี้หลังรัน ทำให้ sha256 ไม่ตรงกับ heartbeat ควรเขียนร่างไว้นอกโฟลเดอร์ results แล้วใส่ `results/train/COMPARE.md` ทีหลังบนเครื่องเรา

- [2026-12-19 00:38:48 · B09#w3@cyolo1] B09 รอบ 3 รวม baseline และ trained เป็น `train/val_predictions.jsonl` ระหว่าง eval และเก็บ compare draft นอกโฟลเดอร์ที่ recorder เฝ้า เพื่อรองรับ M4a/M4b โดยไม่ทำให้ hash ใน heartbeat คลาดเคลื่อน.

- [2026-12-19 00:44:27 · team.py] บัญชี yolo3 หยุดรับงานใหม่: โควตา 100% ≥ เกณฑ์ 95% (งานที่รันอยู่ปล่อยให้จบ)

- [2026-12-19 00:44:27 · team.py] ย้ายงาน B12 จาก yolo3 ไป -: บัญชี yolo3 หยุดรับงาน: โควตา 100% ≥ เกณฑ์ 95%

- [2026-12-19 08:35:25 · B09#r1@yolo3] B09 ผ่านการตรวจรอบนี้ (yolo3): argument ของ make_split, train_qwen, run_eval, compare, run_loadgen, run_failover ตรงกับ argparse จริงทุกตัว และ `ADAPTER_DIR=train/weights/adapter` ตรงกับ train_qwen ระหว่างรันจริงให้ระวังเพดาน 60 นาทีของช่วง eval เพราะโค้ดไม่ได้บังคับไว้

- [2026-12-19 08:37:57 · B12@yolo3] RUNBOOK-MODAL.md ของ B12: `session.py` มี gate แค่ 2 ตัว (`serve/C1` และ `failover`) และ `/advance` ไม่รับ query ส่วน `gpu-load.gif` ต้องอัดระหว่าง load หลังปล่อย gate 1

- [2026-12-19 08:37:57 · B12@yolo3] `AI_BASE_URL` ของเว็บต้องเป็น URL forward 8080 แบบไม่มี `/v1/chat/completions` เพราะ `web/lib/dispatcher.js` ต่อ path เอง และ session พิมพ์ URL ที่มี path ต่อท้ายมา

- [2026-12-19 08:41:31 · B13@cyolo1] `node --test` ค้นหาอัตโนมัติติดเพราะไม่มี dependency `next`; Node smoke test แบบระบุไฟล์และ `node --check` ผ่าน.
