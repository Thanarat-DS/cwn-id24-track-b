# SupportTriage (ข้อ 05 · แทร็ก B) — Modal runbook

สำหรับผู้รันจริงของ `hw-24b-hjtve1` (ผู้สอบ `24b`, nonce `hjtve19osqrc`, seed `3087661545`) ใช้ Modal app `hw-24b-hjtve1` และ GPU `L40S:2` (ค่าอยู่ที่ `ai/modal/common.py` ที่เดียว) ใน container เดียวต่อเนื่อง ขั้นนี้เช่า GPU จริงและมีค่าใช้จ่าย **ประมาณ $11.7 ต่อรอบ (เพดาน $13.5) ต้องขออนุมัติเจ้าของก่อนรันทุกครั้ง** · ผู้สอนอนุมัติให้ใช้ Modal แทน Vast.ai

คำสั่งทั้งหมดรันจากโฟลเดอร์ `app/` ของ repo (`/workspace/cwn-id24-track-b/hw/app`) บนเครื่องเรา ยกเว้นที่ระบุ

## 0. สิ่งที่ session ทำเองและลำดับ gate

session (`ai/modal/session.py`) ทำต่อเนื่อง: recorder → ดาวน์โหลดโมเดล + Dataset → M1 split → เทรน LoRA (`--max-minutes 52`) → เปิด vLLM 2 replica + NGINX (เฟส `eval`) → validation baseline/trained → `COMPARE.draft.md` → ชุดวัดผลลับ baseline/trained → เฟส `serve` **รอ gate 1** → load c1, c2, c3 → ทำ MP4 timelapse → **รอ gate 2** → failover (C4) → teardown

มี **2 gate เท่านั้น** และ `POST /advance` ไม่มี query ตัวไหนปล่อย gate ที่รออยู่ตอนนั้น (ตอบ 409 ถ้าไม่มี gate รอ):

| gate | log ที่ขึ้น | สิ่งที่ผู้รันทำก่อนปล่อย | หลังปล่อย |
|---|---|---|---|
| 1 `serve / C1` | `Serving is ready for C1…` | C1 + อัด `gpu-e2e.gif` (หัวข้อ 4) | session ทำ load c1→c2→c3 เอง (หัวข้อ 5) |
| 2 `failover` | `C1, C2, C3 load measurements are complete. POST /advance…` | เตรียมหน้า `/telemetry` ให้พร้อมอัด | session ทำ C4 แล้ว teardown (หัวข้อ 6) |

ไม่มี gate คั่นระหว่าง C3 กับ load: `gpu-load.gif` ต้องอัดระหว่างที่ load กำลังรันหลังปล่อย gate 1 (ไม่ต้องรอ gate เพิ่ม) · gate หมดเวลา → session เดินต่อเองและเริ่ม teardown

## 1. เตรียมครั้งเดียว

```bash
cd /workspace/cwn-id24-track-b/hw/app
python3 -m pip install modal
modal setup                       # ผูก CLI กับ workspace; สถานะเก็บโดย Modal CLI ไม่อยู่ใน repo
modal app list
```

**Secret** `gh-evidence` (ใช้ร่วมกับแทร็ก A ถ้ามีอยู่แล้วและ token มีสิทธิ์ push `evidence-live` ของ repo แทร็ก B ข้ามขั้นนี้ได้) · ผู้รันสร้าง token เอง (fine-grained, repo ของแทร็ก B เท่านั้น, Contents: Read and write) ค่ารับจาก prompt ไม่ฝังใน history:

```bash
read -rsp 'GitHub token for evidence-live: ' GH_EVIDENCE_TOKEN; echo
modal secret create gh-evidence GH_EVIDENCE_TOKEN="$GH_EVIDENCE_TOKEN"
unset GH_EVIDENCE_TOKEN
modal secret list                 # ต้องเห็น gh-evidence
```

**Volume `hw-data`** อัปโหลดแล้ว (`/t0_kit/recorder.py` และ `/hidden_eval_p05`) · ให้ตรวจ ไม่ต้องอัปโหลดซ้ำ:

```bash
modal volume ls hw-data /
modal volume ls hw-data /t0_kit              # ต้องมี recorder.py
modal volume ls hw-data /hidden_eval_p05     # manifest.csv + <id>.txt
```

อัปโหลดซ้ำเฉพาะกรณีขาด (ห้ามแก้ recorder; sha256 ต้องเป็น `954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a` — session ตรวจเองและหยุดถ้าไม่ตรง):

```bash
sha256sum /workspace/t0_kit/recorder.py
modal volume put hw-data /workspace/t0_kit/p05/hidden_eval /hidden_eval_p05
modal volume put hw-data /workspace/t0_kit/recorder.py /t0_kit/recorder.py
```

(ถ้าอัปโหลดซ้ำ ต้องใช้โฟลเดอร์ที่มีไฟล์ `<id>.txt` จริง ซึ่งอยู่เฉพาะที่ผู้สอนแจก/บน volume · เครื่องเรามีแค่ `manifest.csv`)

ติดตั้งสคริปต์ของ dashboard:

```bash
npm --prefix dashboard install && (cd dashboard && npx playwright install chromium)     # ใช้กับทุกสคริปต์ใน dashboard/ (GIF ต้องมี ffmpeg และ gifsicle ด้วย)
```

**Playwright storage state ของ modal.com** ล็อกอินเองหนึ่งครั้งบนเครื่องที่มีหน้าจอ (ใน container ไม่มี) แล้วปิดหน้าต่างเพื่อบันทึก จากนั้นคัดลอกไฟล์ไปไว้ที่ `/workspace/secrets/modal_state.json` ซึ่งอยู่นอก repo (หรือกำหนด `MODAL_STATE`) ห้าม commit และห้ามคัดลอกขึ้น Modal:

```bash
npx -y playwright codegen --channel=msedge --save-storage=modal_state.json https://modal.com/login   # รันนอก repo
```

เตรียมเว็บบนเครื่องเรา (ปิดเว็บแทร็ก A ก่อน หรือใช้ `WEB_PORT` อื่น — ค่าเริ่มต้น 3430) และตรวจ ffmpeg สำหรับทำ GIF: `ffmpeg -version`

## 2. เริ่ม session หนึ่งครั้ง (หลังได้รับอนุมัติค่าใช้จ่าย)

อย่าสั่ง `modal deploy` / `modal serve`:

```bash
modal run --detach ai/modal/session.py
modal app list                         # เห็น hw-24b-hjtve1 สถานะ running
modal app logs hw-24b-hjtve1           # รอจนขึ้น 4 บรรทัดด้านล่าง
```

log จะพิมพ์ (ต้องผ่านการเช็ก CUDA 2 ใบก่อน):

```
Metrics URL: https://<..>/metrics
AI API URL: https://<..>/v1/chat/completions
X-Control-Token: <token>
AI_API_KEY=<key>
```

เก็บค่าไว้ใน shell ของผู้รันเท่านั้น (ห้ามเขียนลงไฟล์/ภาพ/GIF/`git`):

```bash
export METRICS_URL='https://<..>'               # ตัด /metrics ท้ายออก
export AI_BASE_URL_GPU='https://<..>'           # ตัด /v1/chat/completions ท้ายออก (เว็บต่อ path เอง)
export CONTROL_TOKEN='<X-Control-Token>'
export AI_API_KEY_GPU='<AI_API_KEY>'
curl -fsS "$METRICS_URL/metrics" | head -c 600  # phase ต้องเป็น setup/train
```

ถ้า client หลุด session ยังรันต่อ (detach) · ห้ามสั่งซ้ำเพราะจะเปิดอีก run และค่าใช้จ่ายซ้ำ ห้ามรันหลาย session

## 3. Dashboard + timelapse (train และ eval)

เปิด dashboard (พอร์ต 3499) และ Modal Apps ใน browser อีกแท็บ:

```bash
NONCE=hjtve19osqrc TAG=hw-24b-hjtve1 METRICS_URL="$METRICS_URL" node dashboard/dashboard_server.mjs
```

จับ timelapse ทุก 20 วินาที (เฟรมส่งเข้า `/frame` ของ session ได้เฉพาะตอนที่ `phase` ตรงกับ `PHASE` ของสคริปต์ → ชื่อ `train_NNNN.jpg` / `eval_NNNN.jpg`) เปิดสคริปต์ train เมื่อ `phase=train` ขึ้น แล้วสคริปต์ eval เมื่อเข้า `eval` (ถ้าเริ่มใหม่ ใส่ `START_INDEX=<เลขถัดไป>`; ไม่เกิน 180 เฟรมต่อเฟส):

```bash
PHASE=train METRICS_URL="$METRICS_URL" CONTROL_TOKEN="$CONTROL_TOKEN" STOP_WHEN_PHASE_ENDS=1 node dashboard/capture_timelapse.mjs
PHASE=eval  METRICS_URL="$METRICS_URL" CONTROL_TOKEN="$CONTROL_TOKEN" STOP_WHEN_PHASE_ENDS=1 node dashboard/capture_timelapse.mjs
```

ตอบ 200 = บันทึกแล้ว · 409 = ชื่อซ้ำ/phase ไม่ตรง (สคริปต์เลื่อนเลขเอง) · session ทำ `train.mp4` / `eval.mp4` เองก่อน gate 2 (ขาดเฟรมของเฟสใด → ขึ้น `TEARDOWN ERROR: timelapse MP4` ตอนจบ)

ช่วงเทรน/eval ใช้เวลารอ: ติดตาม `curl -fsS "$METRICS_URL/metrics"` (`train_log`, `val_log`, `eval_progress`) หรือหน้า dashboard · ชุดวัดผลลับแต่ละโมเดลต้องครบตาม `eval_progress.total`; ช่วง `eval` ต้องไม่เกิน 60 นาที (โค้ดไม่ได้บังคับ — ถ้าเกินให้แจ้งเจ้าของ)

## 4. Gate 1 — C1: เว็บโหมด GPU + `gpu-e2e.gif`

รอ log `Serving is ready for C1` (`phase=serve`) ก่อน

### 4.1 ตั้ง `.env` ของเว็บ (บนเครื่องเรา)

```bash
cp .env.example .env     # ไฟล์ .env ห้าม commit
```

แก้ค่าใน `.env` (ใช้ค่าที่ session พิมพ์; อย่าส่ง key ลงแชท/ภาพ):

| ตัวแปร | ค่าในโหมด GPU | หมายเหตุ |
|---|---|---|
| `AI_MODE` | `gpu` | โหมดจำลอง = `mock` |
| `AI_BASE_URL` | `https://<..>` (URL ของ forward 8080 **ไม่มี** `/v1/chat/completions`) | dispatcher ต่อ `/v1/chat/completions` เอง · เปลี่ยนทุก run |
| `AI_API_KEY` | `<AI_API_KEY ที่ session พิมพ์>` | ส่งเป็น `Authorization: Bearer` |
| `AI_MODEL` | `trained` | LoRA ที่เทรน (`baseline` = โมเดลตั้งต้น) |
| `STUDENT_TAG` | `hw-24b-hjtve1` | แสดงใน build-stamp |
| `VAST_INSTANCE_ID` | `MODAL_TASK_ID` ของ container (ดู `modal container list`; ต้องตรงกับ `instance_id` ใน `modal_instance_start.json`) | ชื่อตัวแปรเดิมของโค้ด แสดงเป็น `instance=` ใน build-stamp |
| `GIT_COMMIT_SHORT` | `$(git rev-parse --short HEAD)` ของ checkout | build-stamp |
| `WEB_PORT` | `3430` (ปิดเว็บแทร็ก A ก่อน หรือใช้พอร์ตอื่น) | พอร์ตบนเครื่องเรา |
| `ENABLE_TEST_API` `TEST_KEY` `BUG_MODE` | ปล่อยตาม `.env.example` | |

```bash
docker compose up -d --build db web       # nginx/mock ที่ depends_on จะขึ้นด้วย แต่โหมด gpu ไม่เรียกใช้
curl -fsS http://127.0.0.1:${WEB_PORT:-3430}/api/health
# ตรวจว่าเว็บเรียก Modal ได้และ key ถูก (HTTP 200 หรือ 4xx ของ vLLM, ไม่ใช่ 401 จาก NGINX):
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$AI_BASE_URL_GPU/v1/chat/completions" \
  -H "Authorization: Bearer $AI_API_KEY_GPU" -H 'Content-Type: application/json' \
  -d '{"model":"trained","messages":[{"role":"user","content":"ping"}],"max_tokens":1}'
```

### 4.2 ส่ง 10 รายการแรกของ `ORDER` ผ่านเว็บ

`ORDER` = id ของ `manifest.csv` เรียงตาม `sha256("hjtve19osqrc:<id>")` (`nonce_order` ใน `ai/common/triage.py`) · ข้อความของชุดลับห้ามพิมพ์ออกจอ/ล็อก/history: สคริปต์ด้านล่างดึงเฉพาะ 10 ไฟล์ลงโฟลเดอร์ชั่วคราวสิทธิ์ 0700 ส่งเข้าเว็บแล้วลบทิ้ง และพิมพ์แค่ id/สถานะ (ข้อยกเว้นที่ README กำหนดไว้เฉพาะ C1 — ห้ามใช้กับรายการอื่น)

```bash
umask 077; WORK=$(mktemp -d)
modal volume get hw-data /hidden_eval_p05/manifest.csv "$WORK/manifest.csv"   # id,sha256 เท่านั้น
IDS=$(python3 -I - "$WORK/manifest.csv" <<'PY'
import csv, hashlib, sys
rows = [r["id"] for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))]
order = sorted(rows, key=lambda i: hashlib.sha256(f"hjtve19osqrc:{i}".encode()).hexdigest())
print(" ".join(order[:10]))
PY
)
echo "ORDER[:10] = $IDS"
for id in $IDS; do modal volume get hw-data "/hidden_eval_p05/$id.txt" "$WORK/$id.txt" >/dev/null; done
WEB=http://127.0.0.1:${WEB_PORT:-3430}
python3 -I - "$WORK" "$WEB" $IDS <<'PY'
import json, sys, urllib.request, http.cookiejar
work, web, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def post(path, body):
    req = urllib.request.Request(web + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return op.open(req, timeout=60).status
post("/api/auth/login", {"username": "staff1", "password": "Hw-test-pass"})
texts = [open(f"{work}/{i}.txt", encoding="utf-8").read().strip() for i in ids]   # ไม่ print
print("submit status:", post("/api/batches", {"texts": texts, "urgent": False}))
PY
rm -rf "$WORK"; unset WORK IDS
```

(ถ้าข้อความใดเกิน 500 ตัวอักษร เว็บตอบ 400 ตามกติกา G2 — รายงานเจ้าของ ห้ามตัดข้อความเอง)

### 4.3 อัด `gpu-e2e.gif` และเก็บ `E2E.md`

1. เปิดเว็บด้วย Playwright (`recordVideo`) แล้วล็อกอิน `staff1` / `Hw-test-pass` ที่ `/results` → ดูการสตรีมคำตอบร่างของแต่ละรายการจนมีสถานะครบ 10 รายการ → ล็อกอิน `admin1` เปิด `/telemetry` ให้เห็น upstream ของ **ทั้ง 2 กลุ่ม GPU** สถานะ `up` · build-stamp ที่มุมล่างต้องเห็น tag `hw-24b-hjtve1`, `mode=gpu`, commit, `instance=<MODAL_TASK_ID>`, เวลา UTC · ห้ามให้ key/token ปรากฏบนภาพ
2. แปลงเป็น GIF ตามเพดาน 10 fps · กว้าง 960 px · ≤ 3 MB · ≤ 20 วินาที (ตัดช่วงว่างก่อน):

```bash
ffmpeg -i gpu-e2e.webm -t 20 -vf "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" gpu-e2e.gif
ls -l gpu-e2e.gif        # ต้อง ≤ 3 MB; ถ้าเกินลด fps/ความยาว
```

3. เขียน `results/deploy/E2E.md` (10 แถว: `id`, `request_id`, `x_upstream`, `status`) จาก `/api/results` ของเว็บ (login `reviewer1`) — เว็บบันทึก `request_id`/`upstream` ตามที่ NGINX ตอบกลับ ไม่สร้างเอง · ตรวจภายหลังว่าทุก `request_id` พบใน `results/serving/nginx_access.log` และมี upstream ทั้ง 2 พอร์ต (8001 / 8002)
4. ปล่อย gate 1 หลังอัดเสร็จ:

```bash
curl -fsS -X POST -H "X-Control-Token: $CONTROL_TOKEN" "$METRICS_URL/advance"     # {"advanced": true}
```

## 5. Load (C3 ตามกติกา) + `gpu-load.gif`

หลังปล่อย gate 1 session ยิง load c1 → c2 → c3 เองต่อเนื่อง (`phase=load`; NGINX สลับ config โดยเขียนทับ `nginx_active.conf` แล้ว reload) ช่วงที่รัน load ให้อัด `/telemetry` (admin1) เห็นตัวนับของทั้ง 2 กลุ่ม GPU เพิ่มขึ้น + build-stamp · ติดตาม `modal app logs hw-24b-hjtve1` จนขึ้นข้อความรอ gate 2

ตัวนับใน `/telemetry` นับเฉพาะคำตอบของงานที่ส่งผ่านเว็บ ส่วน loadgen ยิงเข้า NGINX บนเครื่อง GPU โดยตรง สคริปต์ `dashboard/record_gpu_scene.mjs` จึงส่งงานตัวอย่าง (ไม่ใช่ชุดลับ) ผ่านเว็บไปพร้อมกับอัดหน้า `/telemetry` · อัดตอน c3 เริ่มขั้นแรก ๆ (N ≤ 8) เพื่อให้งานที่ส่งเพิ่มไม่กระทบขั้นที่ใกล้เพดาน SLO:

```bash
node dashboard/record_gpu_scene.mjs record --name gpu-load --seconds 25 --feed 4
node dashboard/record_gpu_scene.mjs cut --name gpu-load --from 3 --seconds 20 --out ../evidence/gif/gpu-load.gif
```

## 6. Gate 2 — C4 failover + `gpu-failover.gif`

ให้สคริปต์เริ่มอัดและปล่อย gate เอง (อ่าน `METRICS_URL` และ `CONTROL_TOKEN` จาก environment):

```bash
node dashboard/record_gpu_scene.mjs record --name gpu-failover --seconds 110 --advance failover
# หลังได้ failover_timeline.json: ตัดวินาทีที่ 25–45 นับจาก t0_utc
node dashboard/record_gpu_scene.mjs cut --name gpu-failover --from 25 --seconds 20 \
  --timeline <results>/serving/failover_timeline.json --out ../evidence/gif/gpu-failover.gif
```

ถ้าต้องปล่อย gate ด้วยมือ ให้เริ่มอัดก่อนแล้วใช้คำสั่งนี้ (คำขอเริ่มทันที; session หยุด GPU 1 ที่วินาที ~30 และเปิดกลับเฉพาะ GPU 1 หลังครบ 90 วินาทีและคำขอค้างจบ):

```bash
curl -fsS -X POST -H "X-Control-Token: $CONTROL_TOKEN" "$METRICS_URL/advance"
```

ภาพที่ตัดต้องเห็นกลุ่ม GPU 1 เป็น `down` และกลุ่ม GPU 0 ยังรับงาน · หลังนั้น session ทำ teardown เอง (หยุด vLLM/NGINX, คัดลอกผลลง volume `hw-results`, หยุด recorder และต้องได้ `exit on signal 15 final_push=ok`)

## 7. ดึงผล ตรวจ และหยุด/ลบแอป

รอ `modal app logs hw-24b-hjtve1` จบ (ไม่มี `TEARDOWN ERROR`) แล้ว:

```bash
modal volume ls hw-results hw-24b-hjtve1
modal volume get hw-results hw-24b-hjtve1 ./supporttriage-results
```

- ตรวจ `SESSION.json`/`logs/recorder.log` (final push ok), `results/` ครบ: `train/` (`train-log.csv`, `val-log.csv`, `val_predictions.jsonl`, `split.json`, ฯลฯ), `quality/`, `serving/` (รวม `nginx.conf` `nginx_c1.conf` `nginx_c2.conf`, `nginx_access.log`, `loadgen_raw.jsonl`, `summary.json`, `failover_timeline.json`)
- คัดลอก `COMPARE.draft.md` (อยู่นอก `results/` ที่ recorder เฝ้า เพื่อให้ hash ใน heartbeat ไม่คลาด) เป็น `results/train/COMPARE.md` **ก่อน** เติม M4b (หัวข้อ 8)
- ใส่ GIF 3 ไฟล์ใน `evidence/gif/` และ `E2E.md` ใน `results/deploy/` ของ repo ที่จะส่ง; ห้าม push `evidence-live` จากเครื่องเรา (recorder บน Modal push เอง; ลำดับ 3–6 ของ "ปิดงาน" ที่เป็นไฟล์ปิดงานจากเครื่องเรา push เป็น commit ปิดงานตามกติกา README)

จากนั้นหยุดแอปและยืนยันว่าไม่มีอะไรเหลือรัน (**ห้ามหยุดก่อน session จบ** — จะตัด recorder/final push):

```bash
modal app list
modal app stop hw-24b-hjtve1
modal app list | tee ./modal_apps_empty.txt
date -u +%Y-%m-%dT%H:%M:%SZ | cat - ./modal_apps_empty.txt > ./tmp && mv ./tmp ./modal_apps_empty.txt   # UTC บรรทัดแรก
```

ผล → `evidence/live/modal_apps_empty.txt` (แทน `instances_empty.txt`) · "ลบแอป" ของ Modal = `modal app stop` + ไม่มี app/function ทำงานในหน้า Apps

## 8. ค่าใช้จ่ายและวิดีโอย้อนตรวจ

Modal Dashboard → Settings → Usage: เลือกช่วงเวลา run → export CSV เก็บต้นฉบับเป็น `evidence/live/modal_usage.csv` (usage อาจขึ้นช้า ถ้ายังไม่มีแถวของ run ให้รอแล้ว export ใหม่ ห้ามประมาณตัวเลข) · เขียน `results/cost.md` เป็นตารางตามที่ README กำหนด: `MODAL_TASK_ID` · ป้ายเครื่อง (app `hw-24b-hjtve1`) · GPU `L40S:2` · อัตราต่อชั่วโมงที่แสดงใน Usage · เวลาเริ่ม/จบ UTC (จาก `modal_instance_start/end.json`) · ค่า GPU · ค่า CPU/memory/volume · ค่ารับส่งข้อมูล (ถ้ามีรายการ) · **ยอดรวม USD 2–4 ตำแหน่ง** ต้องต่างจากแถวใน `modal_usage.csv` ไม่เกิน 1% (K12) · app/ container ที่เปิดไม่ขึ้นให้แยกแถว

วิดีโอ backcheck ต่อเนื่อง ≤ 60 วินาที ภายใน 60 นาทีหลังหยุดแอป (Usage → Apps ว่าง, นาฬิกา UTC + nonce, เบลออีเมล/ยอด/key):

```bash
node dashboard/record_modal_backcheck.mjs --help
NONCE=hjtve19osqrc node dashboard/record_modal_backcheck.mjs          # ผล .evidence_tools/modal_backcheck.mp4
cp .evidence_tools/modal_backcheck.mp4 evidence/live/modal_backcheck.mp4
```

จากนั้นลบ fine-grained token ที่ GitHub (Settings → Developer settings → Fine-grained tokens) ถ้าไม่ใช้แล้ว (token ใช้ร่วมแทร็ก A: ลบเมื่อแทร็ก A เสร็จด้วย) และทำ Release `hw-final` ตาม README ขั้นที่ 7 (แทร็ก B: asset `adapter.tar.gz` จาก `results/train/weights/adapter`)

## 9. M4b — ใส่ id ชุดลับที่ตอบผิด (3–10 id) ใน `COMPARE.md`

เติมในหัวข้อ `Hidden set errors (M4b)` ของ `results/train/COMPARE.md` (สำเนาจาก draft) · ต้องผิดจริง ≥ 80% ของ id ที่ระบุ เฉลยอยู่กับผู้สอน — **ห้ามเปิดอ่านข้อความ `hidden_eval/*.txt`** (กติการ่วม) จึงเลือกจากสัญญาณใน `results/quality/predictions.jsonl` ของโมเดล `trained` เท่านั้น เรียงความน่าเชื่อถือ:

1. `answer: null` / มี `error` (นับเป็นตอบผิดตามกติกา)
2. `category` ไม่อยู่ใน 11 หมวด หรือ `intent` ไม่อยู่ใน 27 เจตนา หรือ intent ไม่อยู่ในหมวดนั้นตามตารางใน `ai/common/prompt.json`
3. `trained` ≠ `baseline` และ `conf_pct` ต่ำสุด (ดู `baseline_predictions.jsonl` ประกอบ)

```bash
python3 -I - results/quality/predictions.jsonl <<'PY'     # พิมพ์เฉพาะ id/ตัวเลข ไม่พิมพ์ข้อความ
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
bad = [r["id"] for r in rows if r.get("answer") is None]
low = sorted((r for r in rows if r.get("answer")), key=lambda r: r["answer"]["conf_pct"])[:15]
print("null/error:", bad)
print("lowest conf:", [(r["id"], r["answer"]["category"], r["answer"]["conf_pct"]) for r in low])
PY
```

ระบุ id ที่เชื่อมั่นสุดอย่างน้อย 3 และไม่เกิน 10 พร้อมสาเหตุที่สังเกตได้จากข้อมูลโครงสร้าง (เช่น JSON แปลงไม่ได้, intent ไม่ตรงหมวด, ความมั่นใจต่ำ) ถ้ามีไม่ถึง 3 ที่มั่นใจ ให้แจ้งเจ้าของว่าต้องตัดสินใจเรื่องการดูข้อความ — อย่าเดา

## 10. ตารางเทียบหลักฐาน Vast.ai → Modal

| ของเดิม (Vast.ai) | ของ Modal | หมายเหตุ |
|---|---|---|
| label = ป้ายเครื่อง `hw-24b-hjtve1` | ชื่อ Modal app `hw-24b-hjtve1` (`TAG` ใน `common.py`) | ผู้สอนอนุมัติ |
| instance id | `MODAL_TASK_ID` (ใน `modal_instance_*.json`, log, `SESSION.json`) | build-stamp แสดงเป็น `instance=` |
| `vast_instance_start.json` | `evidence/live/modal_instance_start.json` | session เขียน (app, tag, nonce, instance_id, gpu, ts_utc) ก่อน recorder hash |
| `vast_instance_end.json` | `evidence/live/modal_instance_end.json` | เขียนตอน teardown |
| หน้า Instances / `instances_empty.txt` | หน้า Apps / `evidence/live/modal_apps_empty.txt` | จาก `modal app list` หลัง `modal app stop` + UTC บรรทัดแรก |
| หน้า Billing / `vast_billing.csv` | หน้า Usage / `evidence/live/modal_usage.csv` | export จาก Usage; 1–24 ชม. หลังจบ ถ้ายังไม่ขึ้นแถว |
| `vast_backcheck.mp4` (`record_vast_backcheck.mjs`) | `evidence/live/modal_backcheck.mp4` (`record_modal_backcheck.mjs`) | Usage → Apps ว่าง, ≤ 60 วินาที, ภายใน 60 นาที |
| `results/cost.md` อ้าง billing | `results/cost.md` อ้าง Modal Usage | ผิดไม่เกิน 1% (K12) |
| `~/hw/PHASE` | `/root/hw/PHASE` (`PHASE_FILE`) | session เขียน |
| ~/hw/results/ | `/root/hw/results` → สำเนาที่ volume `hw-results/hw-24b-hjtve1` | ดึงด้วย `modal volume get` |
| เช่า/ลบเครื่องด้วยสกิล `vastai` | `modal run --detach ai/modal/session.py` / `modal app stop` | ห้าม deploy/serve |
| 2× GPU ≥ 24 GB รุ่นเดียวกัน | `L40S:2` (48 GB ต่อใบ) | |
| copy token บนเครื่องเช่า | Modal Secret `gh-evidence` (`GH_EVIDENCE_TOKEN`) | ห้ามเขียน token ในไฟล์ |
| ตรวจ GPU ด้วย nvidia-smi | session เช็ก CUDA 2 ใบและ GPU ว่างก่อน train/serve | ล้มแล้วหยุดทั้งรอบ |

## 11. ห้ามทำ

- แก้ `/workspace/t0_kit/recorder.py` · เปิดอ่าน/ส่งออกข้อความชุดลับนอก Modal (ยกเว้น 10 รายการของ C1 ตามหัวข้อ 4.2 ที่ไม่พิมพ์ออกจอและลบหลังใช้) · ใช้แถว `i mod 10 = 9` ของ Dataset
- push `evidence-live` จากเครื่องเรา · ใส่ token/key/รหัสผ่านใน repo, ล็อก, GIF, screenshot
- `modal deploy` / `modal serve` · เริ่มซ้ำหรือรันหลาย session · หยุดแอปก่อน session จบ
- เริ่มรันโดยไม่ได้รับอนุมัติค่าใช้จ่าย (~$11.7/รอบ · เพดาน $13.5)
