# Test Data Specification · โจทย์ 5 · SupportTriage

> **จุดประสงค์:** กำหนดข้อมูลทดสอบทุกค่าขอบของกติกาเฉพาะข้อ (**R1–R4**), ลำดับความสำคัญ (**G7**), การสตรีม SSE (`TC-SSE-1`), พฤติกรรมโหมดจำลอง/ข้อผิดพลาด, และกติกากลาง (**G1–G12**) เพื่อใช้สร้างชุดทดสอบอัตโนมัติ (Unit Test + Playwright E2E) ในโหมดจำลอง (`AI_MODE=mock`)  
> **อ้างอิง:** [05_supporttriage.md §4, §5, §9](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/problems/05_supporttriage.md) · [REQUIREMENTS.md](REQUIREMENTS.md)

---

## 1. ข้อมูลทดสอบค่าขอบเฉพาะข้อ SupportTriage (R1–R4 · G7 · SSE · Mock · Error — 21 กรณี)

> **รูปแบบจำลอง (`AI_MODE=mock`):** `[[<CATEGORY>:<conf_pct>:<reply_len>]] <message>` (ส่วนนำและช่องว่าง 1 ตัวที่ตามมาไม่นับใน `L` และไม่นับในเพดาน 500 ตัวอักษร; ถ้าไม่มีส่วนนำใช้ค่าตั้งต้น `ORDER:90:120`)

| รหัส | กติกา | ข้อความที่วางใน `submit-text` | `L` (ตัวอักษร) | ค่าที่เว็บแปลงจากคำตอบ mock (`category`, `intent`, `conf_pct`, `reply_len`) | สถานะ / ผลที่คาดหวัง |
|---|---|---|---:|---|---|
| **TC-R1-1** | R1 (เรื่องเงิน ต่ำกว่าเส้น) | `[[REFUND:74:120]] refund please` | 13 | `REFUND`, `check_refund_policy`, `74`, `120` | `WARN` |
| **TC-R1-2** | R1 (เรื่องเงิน เท่ากับเส้น) | `[[REFUND:75:120]] refund please` | 13 | `REFUND`, `check_refund_policy`, `75`, `120` | `ALERT` |
| **TC-R1-3** | R1 (เรื่องเงิน สูงกว่าเส้น) | `[[REFUND:76:120]] refund please` | 13 | `REFUND`, `check_refund_policy`, `76`, `120` | `ALERT` |
| **TC-R1-4** | R1 (เรื่องเงิน `CANCEL` เท่ากับเส้น) | `[[CANCEL:75:120]] check cancel fee` | 16 | `CANCEL`, `check_cancellation_fee`, `75`, `120` | `ALERT` |
| **TC-R1-5** | R1 (เรื่องเงิน `PAYMENT` เท่ากับเส้น) | `[[PAYMENT:75:120]] payment failed` | 14 | `PAYMENT`, `check_payment_methods`, `75`, `120` | `ALERT` |
| **TC-R2-1** | R2 (หมวดอื่น ต่ำกว่าเส้น) | `[[ORDER:59:120]] where is it` | 11 | `ORDER`, `cancel_order`, `59`, `120` | `WARN` |
| **TC-R2-2** | R2 (หมวดอื่น เท่ากับเส้น) | `[[ORDER:60:120]] where is it` | 11 | `ORDER`, `cancel_order`, `60`, `120` | `OK` |
| **TC-R2-3** | R2 (หมวดอื่น สูงกว่าเส้น) | `[[ORDER:61:120]] where is it` | 11 | `ORDER`, `cancel_order`, `61`, `120` | `OK` |
| **TC-R3-1** | R3 (คำตอบร่าง ต่ำกว่าเส้น) | `[[ORDER:90:19]] where is it` | 11 | `ORDER`, `cancel_order`, `90`, `19` (`"x"*19`) | `WARN` |
| **TC-R3-2** | R3 (คำตอบร่าง เท่ากับเส้น) | `[[ORDER:90:20]] where is it` | 11 | `ORDER`, `cancel_order`, `90`, `20` (`"x"*20`) | `OK` |
| **TC-R3-3** | R3 (คำตอบร่าง สูงกว่าเส้น) | `[[ORDER:90:21]] where is it` | 11 | `ORDER`, `cancel_order`, `90`, `21` (`"x"*21`) | `OK` |
| **TC-R4-1** | R4 (ข้อความสั้น ต่ำกว่าเส้น) | `help` | 4 | `ORDER`, `cancel_order`, `90`, `120` (default) | `INVALID` |
| **TC-R4-2** | R4 (ข้อความสั้น เท่ากับเส้น) | `helps` | 5 | `ORDER`, `cancel_order`, `90`, `120` (default) | `OK` |
| **TC-R4-3** | R4 (ข้อความสั้น สูงกว่าเส้น) | `help!!` | 6 | `ORDER`, `cancel_order`, `90`, `120` (default) | `OK` |
| **TC-R4-4** | R4 (หมวดนอก 11 หมวด) | `[[BILLING:90:120]] refund please` | 13 | `BILLING`, `unknown_intent`, `90`, `120` | `INVALID` |
| **TC-PRI-1** | G7 (`ALERT` ชนะ `WARN`: R1+R3) | `[[PAYMENT:90:10]] card declined` | 13 | `PAYMENT`, `check_payment_methods`, `90`, `10` | `ALERT` |
| **TC-PRI-2** | G7 (`INVALID` ชนะ `ALERT`: R4+R1) | `[[REFUND:90:120]] hi` | 2 | `REFUND`, `check_refund_policy`, `90`, `120` | `INVALID` |
| **TC-PRI-3** | G7 (`INVALID` จากหมวดนอกรายการ + คำตอบสั้น) | `[[BILLING:90:10]] refund please` | 13 | `BILLING`, `unknown_intent`, `90`, `10` | `INVALID` |
| **TC-SSE-1** | SSE Streaming & TTFT | `[[ORDER:90:120]] where is it` | 11 | `ORDER`, `cancel_order`, `90`, `120` (12 chunks × 10 `x`, ห่าง 100 ms) | ข้อความใน `reply-draft` ยาวขึ้นอย่างน้อย 3 ครั้งก่อนสถานะสุดท้ายปรากฏ · `data-ttft-ms` เป็นจำนวนเต็ม > 0 · สถานะสุดท้าย `OK` |
| **TC-MOCK-1** | Mock Default (ไม่มีส่วนนำ) | `where is my package please` | 26 | `ORDER`, `cancel_order`, `90`, `120` | `OK` |
| **TC-ERR-1** | G5 (JSON เสียจากโมเดล) | `badjson please check my order` | 29 | `{"category":"ORDER"` → `answer = null` | `ERROR` (`data-attempts="3"`) |

*(หมายเหตุ: กรณี `TC-R4-1` ทดสอบร่วมกับช่องว่างหัวท้ายด้วย เช่น `"   help   "` หลังตัดช่องว่างหัวท้ายยังมี `L = 4` → `INVALID`)*

---

## 2. ข้อมูลทดสอบค่าขอบของกติกากลาง (G1–G12)

| กติกา | ชุดข้อมูลทดสอบ | เงื่อนไขตั้งต้น / การเตรียม | ผลที่คาดหวัง |
|---|---|---|---|
| **G1** | ชุดข้อความขนาด `0` (ว่าง), `1`, `2`, `29`, `30`, `31` บรรทัด (แต่ละบรรทัดคือ `[[ORDER:90:120]] order message #i`) | ล็อกอิน `staff1` ที่ `/submit` | `0` และ `31` ปฏิเสธทั้งชุด (`submit-error`, ไม่บันทึกแถวใด); `1`, `2`, `29`, `30` รับสำเร็จ |
| **G2** | 1) บรรทัดว่าง `""` หรือ `"   "` แทรกระหว่างข้อความถูกต้อง (0 ตัวอักษร)<br>2) ข้อความยาว `1` ตัวอักษร (`"a"`) และ `2` ตัวอักษร (`"ab"`) → รับเข้าคิวได้ตาม G2 (แล้วค่อยได้ `INVALID` ตาม R4)<br>3) ข้อความยาว `499` ตัวอักษร (`"a" * 499`)<br>4) ข้อความยาว `500` ตัวอักษร (`"a" * 500`, และทดสอบแบบมีส่วนนำ `[[ORDER:90:120]] ` + `"a" * 500` ด้วย)<br>5) ข้อความยาว `501` ตัวอักษร (`"a" * 501`) ส่งคู่กับข้อความถูกต้องอีก 1 บรรทัด | ล็อกอิน `staff1` ที่ `/submit` | บรรทัดว่างและ `501` ตัวอักษรปฏิเสธทั้งชุด (`submit-error`, ไม่บันทึกแม้แต่บรรทัดที่ถูกต้อง); `1`, `2`, `499`, `500` รับได้ตาม G2 (ส่วนนำ mock ไม่นับใน 500 ตัวอักษร) |
| **G3** | ติ๊ก `submit-urgent` แล้วส่งชุดข้อความขนาด `4`, `5`, `6` บรรทัด (`[[ORDER:90:120]] urgent chat #i`) | ล็อกอิน `staff2` | `4` และ `5` รับสำเร็จ (`data-urgent="true"`); `6` ปฏิเสธทั้งชุด (`submit-error`, ไม่บันทึกแถวใด) |
| **G4** | 1) `POST /api/test/dispatcher {"paused":true}`<br>2) ส่งชุดปกติ 10 บรรทัด (`[[ORDER:90:120]] normal #01`..`#10`)<br>3) ส่งชุดด่วน 5 บรรทัด + ชุดด่วน 5 บรรทัด (`[[ORDER:90:120]] urgent #01`..`#10`)<br>4) `POST /api/test/dispatcher {"paused":false}` | ล็อกอิน `staff1` หลัง `POST /api/test/reset` | ลำดับ `data-seq` 1..20: `1–4` ด่วน, `5` ปกติ #1, `6–9` ด่วน, `10` ปกติ #2, `11–12` ด่วน, `13–20` ปกติ #3..#10 (ไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ และด่วนทั้ง 10 ถูกหยิบก่อนปกติ #3) |
| **G4** | หลัง reset หยุด Dispatcher แล้วส่งชุดด่วน 5 ข้อความ + ชุดด่วน 1 ข้อความ โดยไม่มีงานปกติรอ | เปิด Dispatcher แล้วตรวจลำดับ `data-seq` | หยิบด่วนทั้ง 6 ข้อความต่อเนื่องตามลำดับ FIFO ได้ครบ |
| **G5** | ชุด 3 บรรทัด:<br>1) `[[ORDER:90:120]] normal item good`<br>2) `[[ORDER:90:120]] please fail2 retry me`<br>3) `[[ORDER:90:120]] please poison fail all` | ล็อกอิน `staff1` | บรรทัด 1 → `OK` (`attempts=1`); บรรทัด 2 (`fail2`) → `OK` (`attempts=3`); บรรทัด 3 (`poison`) → `ERROR` (`attempts=3`, ไม่มีครั้งที่ 4) |
| **G5** | จำลองนาฬิกาที่ตอบ HTTP 200 และ JSON ถูกต้องจบที่ `59`, `60`, `61` วินาที และกรณีล้มเหลวครั้งที่ 1 แล้วครั้งที่ 2 สำเร็จ | Unit test ของ Dispatcher | `59s` และ `60s` รับผลในครั้งที่ 1; `61s` หมดเวลาและนับว่าล้มเหลวเพื่อลองใหม่; กรณีสำเร็จครั้งที่ 2 มี `attempts=2` |
| **G6** | 1) หยุด Dispatcher (`paused: true`)<br>2) ส่งชุดปกติ 30×6 + 19 = `199` ข้อความ → รับ<br>3) ส่งชุดปกติ `1` ข้อความ (`P+n=200`) → รับ<br>4) ส่งชุดปกติ `1` ข้อความ (`P+n=201`) → `429` + `Retry-After: 60`<br>5) ส่งชุดปกติ `7` และ `8` ข้อความเมื่อ `P=200` (`P+n=207, 208`) → `429` + `Retry-After: 60`<br>6) ส่งชุดปกติ `9` ข้อความเมื่อ `P=200` (`P+n=209`) → `429` + `Retry-After: 120`<br>7) ส่งชุดด่วน `5` ข้อความเมื่อ `P=200` → รับ `201` | ใช้ `POST /api/test/dispatcher` คุมคิว | ชุดที่เกินเพดานถูกปฏิเสธด้วย `429` + `Retry-After` ตามสูตร และคง `P = 200`; ชุดด่วนผ่านได้เสมอ |
| **G8** | แยก 3 กรณี ใช้เหตุผล `" 123456789 "` (9), `" 1234567890 "` (10), `" 12345678901 "` (11) รวมถึงภาษาไทย `"ตรวจสอบแล้ว"` (11 code points) | `reviewer1` เปิดรายการ `WARN` แล้วแก้เป็น `OK` | 9 ตัวอักษรปฏิเสธ (`override-error`, คง `WARN`); 10 และ 11 รับสำเร็จ (`data-status="OK"`, `data-original-status="WARN"`) |
| **G9** | เริ่มด้วย 1 `INVALID` (`help`) + 1 `ERROR` (`poison`) → เพิ่ม 1 `OK` (`[[ORDER:90:120]] order ok`) → เพิ่ม 1 `WARN` (`[[ORDER:59:120]] order warn`) ในทีม `U1` วันเดียวกัน | เปิด `/report` ด้วย `reviewer1` | ตัวหาร 0, 1, 2 แสดง `NA`, `100.0`, `50.0` ตามลำดับ โดย `total` เป็น `2`, `3`, `4` |
| **G9** | Unit test ตัวหาร 10,000 ให้ `OK` เป็น `5,994` / `5,995` / `5,996` รายการ (ที่เหลือ `WARN`) | คำนวณปัดครึ่งขึ้นทศนิยม 1 ตำแหน่ง | `59.94%` → `59.9`, `59.95%` → `60.0`, `59.96%` → `60.0` |
| **G9 · G10** | ทดสอบหน้าเว็บ 3 กรณีแยกกัน ยอด `(OK, WARN)` = `(100, 67)`, `(3, 2)`, `(104, 69)` ด้วย `[[ORDER:90:120]] ok msg` และ `[[ORDER:59:120]] warn msg` | reset ก่อนแต่ละกรณี ส่งผ่าน `staff1` ชุดละไม่เกิน 30 ข้อความ รอเสร็จ แล้วเปิด `/report` ด้วย `reviewer1` | `data-ok-rate` / `data-alert` = `59.9/red`, `60.0/none`, `60.1/none` ตามลำดับ; ในกรณี `(3, 2)` แก้ 1 `OK` เป็น `WARN` แล้วอัตราเปลี่ยนเป็น `40.0/red` (`total=5`) |
| **G11** | กดปุ่ม `report-export-csv` ที่หน้า `/report` | หลังมีข้อมูลของทั้ง `U1` และ `U2` | บรรทัดแรก = `date,unit,total,ok,warn,alert,invalid,error,ok_rate` และตัวเลขตรงกับ `report-row` ทุกช่อง |
| **G12** | บัญชีทั้ง 4 (`staff1`, `staff2`, `reviewer1`, `admin1` รหัส `Hw-test-pass`) + รหัสผิด `Wrong-Pass` | ทดสอบทุกหน้า `/submit`, `/results`, `/report`, `/telemetry` | `staff1`/`staff2` เห็นเฉพาะทีมตนและเข้า `/report`, `/telemetry` ไม่ได้; `reviewer1` เห็นทุกทีม แก้ผลและดูรายงานได้แต่เข้า `/telemetry` ไม่ได้; `admin1` เข้าได้เฉพาะ `/telemetry` |

---

## 3. ชุดข้อมูลทดสอบ Load Balancing & Failover ในโหมดจำลอง (V15–V16)

1. **V15 (Load Balancing 2 Upstreams):** ส่งชุดข้อความปกติขนาด 30 บรรทัด (`[[ORDER:90:20]] lb check #01` … `#30`) หลัง `POST /api/test/reset` → รอจนเสร็จครบ 30 รายการ → ตรวจ `/telemetry` ว่า `upstream-row` ทั้ง 2 แถวมี `data-count > 0` และตรวจ `hw/app/logs/nginx_access.log` ว่ามี `$upstream_addr` ครบ 2 ที่อยู่
2. **V16 (Passive Failover):** รัน `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่งชุดข้อความ 20 บรรทัด (`[[ORDER:90:20]] failover check #01` … `#20`) → รอจนเสร็จครบ 20 รายการ → ทุกรายการต้องได้สถานะสุดท้ายที่ไม่ใช่ `ERROR` (`OK` ครบ 20 รายการ) และเปิด `mock-ai-1` กลับคืนหลังจบการทดสอบ

### คำเพิ่มในข้อความสำหรับค่าขอบของ G5

| คำในข้อความ | สิ่งที่ mock ทำ | ใช้ใน |
|---|---|---|
| `fail1` | ล้มเฉพาะครั้งแรก | TC-G5-4 |
| `slowNN` เช่น `slow59` | ครั้งแรกตอบจบเมื่อครบ NN วินาที ครั้งต่อไปตอบตามปกติ | TC-G5-5 |

mock ยังเก็บคำขอล่าสุดไว้ที่ `GET /last-request` ซึ่งเข้าถึงได้เฉพาะภายในเครือข่ายของ Docker ใช้ใน TC-AI-1
