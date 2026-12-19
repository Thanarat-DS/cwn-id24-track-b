# Bug Hunt · SupportTriage (โจทย์ 05 · แทร็ก B)

**จับได้ 3 จาก 3 ข้อ** ด้วยชุดทดสอบเดิมโดยไม่ได้แก้ให้เข้ากับบั๊ก และยังไม่ได้เปิดดู `../docs/BUGS-SECRET.md`

| รายการ | ค่า |
|---|---|
| เว็บที่ทดสอบ | `http://127.0.0.1:3441` · `BUG_MODE=1` · โค้ดชุดเดียวกับรอบสุดท้ายใน [TEST-REPORT.md](TEST-REPORT.md) |
| เวลารัน | 2026-12-19 18:03:50 ถึง 2026-12-19 18:14:23 (Asia/Bangkok) |
| ผล | รัน 77 ข้อ ผ่าน 71 ไม่ผ่าน 6 |
| หลักฐาน | [`evidence/bughunt/results.json`](evidence/bughunt/results.json) และภาพหน้าจอของข้อที่ไม่ผ่าน |

## ข้อที่จับได้

| ข้อ | กติกา | Test Case ที่จับได้ | ค่าที่ต้องได้ | ค่าที่ได้จริง | สรุปบั๊กจากอาการ |
|---|---|---|---|---|---|
| 1 | G3 ชุดด่วนไม่เกิน 5 | [TC-G3-3](evidence/bughunt/TC-G3-3.png) | ชุดด่วน 6 ข้อความถูกปฏิเสธ บันทึก 0 รายการ | จำนวนรายการที่บันทึก: คาด 0 ได้ 6 | เพดานของชุดด่วนเลื่อนจาก 5 เป็นอย่างน้อย 6 |
| 2 | R1 เรื่องเงิน | [TC-R1-2](evidence/bughunt/TC-R1-2.png) [TC-R1-4](evidence/bughunt/TC-R1-4.png) [TC-R1-5](evidence/bughunt/TC-R1-5.png) | `conf_pct` = 75 ได้ `ALERT` ทั้ง 3 หมวด | สถานะ: คาด "ALERT" ได้ "WARN" / สถานะ: คาด "ALERT" ได้ "WARN" / สถานะ: คาด "ALERT" ได้ "WARN" | เส้น `ALERT` ไม่รวมค่า 75 |
| 3 | R3 คำตอบร่างสั้น | [TC-R3-2](evidence/bughunt/TC-R3-2.png) [TC-G5-5](evidence/bughunt/TC-G5-5.png) | `reply_len` = 20 ได้ `OK` | สถานะ: คาด "OK" ได้ "WARN" / ผล: คาด ["OK","1","OK","2"] ได้ ["WARN","1","WARN","2"] | เส้น `WARN` รวมค่า 20 เข้าไปด้วย TC-G5-5 ใช้คำตอบยาว 20 ตัวอักษรจึงไม่ผ่านตามไปด้วย จำนวนครั้งที่ลองถูกต้อง กติกา G5 จึงไม่ได้ผิด |

## ข้อที่จับไม่ได้

ไม่มี จับได้ครบ 3 ข้อ

## วิธีทดสอบ

- ใช้ชุดทดสอบเดียวกับ [TEST-PLAN.md](TEST-PLAN.md) ไม่มีข้อใดเขียนขึ้นเพื่อบั๊กชุดนี้ ค่าขอบมาจากตารางในโจทย์
- เว้น TC-BUG, TC-ML, TC-SRV และ TC-SYS เพราะไม่ได้ทดสอบกติกาของเว็บ
- รันกับ stack แยกอีกชุดที่เปิดด้วย [`e2e/docker-compose.bug.yml`](e2e/docker-compose.bug.yml)
- ข้อจำกัด: Claude Code เคยเปิด `web/lib/rules.js` ของแทร็กนี้ขณะแก้โค้ดก่อนเขียนชุดทดสอบ ชุดทดสอบจึงยึดตารางค่าขอบของโจทย์ทุกข้อ และให้ผู้ตรวจต่างค่ายที่ไม่ได้เปิดไฟล์นั้นตรวจความครบถ้วนใน [PLAN-REVIEW.md](PLAN-REVIEW.md)

```bash
cd hw/test/e2e
BASE_URL=http://127.0.0.1:3441 COMPOSE_PROJECT=bughuntb NGINX_LOG=/tmp/bughunt-b-logs/nginx_access.log EXPECT_BUG_MODE=1 \
  node run.mjs --only '^TC-(?!BUG|ML|SRV|SYS)' --out ../evidence/bughunt
```
