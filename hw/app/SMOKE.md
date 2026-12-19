# B13 — รวมและทดสอบแบบ static/CPU

รันจาก `/workspace/plans/supporttriage/app` วันที่ 2026-12-19 โดยไม่เรียก GPU, Modal CLI, `modal.forward` หรือสร้าง/หยุด/ลบ container

## ผลที่ B13 รันเอง

| รายการ | ผล |
|---|---|
| `python3 -m py_compile` ทุกไฟล์ `ai/**/*.py` | ผ่าน 14 ไฟล์ |
| unittest | ผ่าน 14 tests: `ai.common.test_triage`, `ai.eval.test_stream_client`, `ai.loadgen.test_loadgen` |
| `node --check` | ผ่านไฟล์ `.js`/`.mjs`/`.cjs` ใน `dashboard/`, `mock-ai/`, `web/` |
| `node --test` | ผ่าน smoke test ชั่วคราวที่ระบุด้วย `node --test .smoke-node.test.mjs` (1 test, R1–R4) แล้วลบไฟล์ทดสอบออก |
| `nginx/nginx.conf` | ไม่มี nginx executable ในเครื่อง จึงตรวจโครงสร้างและ directive ด้วยสคริปต์: วงเล็บปีกกาสมดุล, `least_conn`, `proxy_buffering off`, `proxy_http_version 1.1`, retry POST แบบ `non_idempotent` และฟิลด์ log เดิมครบ |
| `ai/data/make_split.py` กับ Dataset สาธารณะจริง + `/workspace/t0_kit/p05/hidden_eval/manifest.csv` | ผ่าน K6; split 8,000 train / 800 val, revision `430d1a89bd93bd1fa23c16f29dd53e73f0087443`; ไม่มีแถว `i mod 10 = 9`; อ่านเฉพาะ manifest ไม่เปิดไฟล์ข้อความ hidden; ลบผลชั่วคราวหลังตรวจ |
| `ai/common/prompt.json` กับ `web/lib/prompt.json` | เหมือนกันทุกไบต์ (`cmp`) |
| `mock-ai/server.js` + `ai/eval/stream_client.py` | รัน mock บนพอร์ตว่าง 48761 แล้วรับ SSE สำเร็จ; `build_answer` ให้ REFUND / `check_refund_policy`, reply length 20, conf_pct 75 ตรงกับ logprob; completion usage มีค่า; ปิด mock หลังทดสอบ |
| Python/JavaScript R1–R4 | parity ผ่าน 9 กรณีขอบ รวม conf 74/75, 59/60, reply length 19/20, input length 4/5, หมวดไม่รู้จัก และไม่มี logprobs |
| import `ai.modal.session` | ผ่านโดยไม่เริ่ม session หรือเรียก Modal/GPU |
| สแกน secret | ไม่พบ credential-like values; placeholder สำหรับ mock ในไฟล์ตัวอย่างได้รับอนุญาต |
| `.env.example` และ `nginx/nginx.conf` | `AI_MODEL=trained`, `proxy_buffering off`, `proxy_http_version 1.1` มีอยู่แล้ว จึงไม่แก้ซ้ำ |

ข้อจำกัด Node: `node --test` แบบค้นหาอัตโนมัติจาก root พยายาม import `web/app/api/test/*` และล้มเพราะไม่มี dependency `next` ในเครื่องนี้; ไม่มี Node dependency install หรือแก้ package manifest เพื่อหลบผลดังกล่าว การทดสอบ Node แบบระบุไฟล์ smoke ข้างต้นผ่าน และ `node --check` ผ่านทั้งหมด

## ผลที่อ้างจากการทดสอบก่อนหน้า (ไม่ได้รันซ้ำใน B13)

อ้างอิง `/workspace/tools/track-b/reportB_fixes.md`: เว็บโหมดจำลอง 62/62, ซ้อม C1–C4 ด้วย NGINX จริงและ vLLM ปลอม 20/20, และ tokenize ข้อมูลจริง 8,800 แถว

## ยังไม่ได้ทดสอบ

GPU จริงและการเทรน/serve บน Modal, recorder บน Modal, การเข้าถึงผ่าน `modal.forward`, และ `nginx -t` ด้วย NGINX executable (ไม่มี executable ในเครื่อง)
