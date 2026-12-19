# รายงานส่งมอบ · SupportTriage (ข้อ 5 · แทร็ก B)

**ข้อสรุป: ส่งมอบได้** · ผ่าน Exit Criteria ครบ 8 จาก 8 ข้อ · มี 1 เรื่องที่ยังยืนยันเองไม่ได้ คือคะแนนบนชุดวัดผลลับ ซึ่งผู้ตรวจเป็นผู้คำนวณจากเฉลย

## สรุปผู้บริหาร

SupportTriage อ่านข้อความของลูกค้า แยกเป็น 11 หมวด ร่างคำตอบให้เจ้าหน้าที่ แล้วบอกสถานะ `OK` · `WARN` · `ALERT` · `INVALID` ว่าเรื่องใดต้องให้คนดูก่อน

| เรื่อง | ผล | ที่มา |
|---|---|---|
| เว็บโหมดจำลอง | ผ่าน 82 จาก 82 Test Case · จับบั๊กที่ฝังไว้ได้ 3 จาก 3 | [TEST-REPORT](test/TEST-REPORT.md) · [BUG-HUNT](test/BUG-HUNT.md) |
| คุณภาพโมเดลบน validation 800 ข้อความ | macro-F1 ของหมวด **0.999** (เป้า ≥ 0.850) · สูงกว่า Baseline 0.843 อยู่ 0.156 (เป้า ≥ 0.050) | [COMPARE](results/train/COMPARE.md) |
| ชุดวัดผลลับ 200 ข้อความ | ตอบครบ 200 จาก 200 ไม่มี error · แบ่งงาน GPU 0 / GPU 1 = 100 / 100 | [predictions.jsonl](results/quality/predictions.jsonl) |
| ความจุภายใต้ SLO (p95 TTFT ≤ 2,000 ms) | **256 คนพร้อมกัน** บน 2 GPU · GPU ใบเดียวได้ 128 คน · แบบทำทีละคำขอได้ 2 คน | [SERVING](results/serving/SERVING.md) |
| Failover | หยุด GPU 1 กลางทาง ไม่มี error หลังผ่านไป 10 วินาที งานที่ส่งผ่านเว็บสำเร็จครบทุกรายการ | [SERVING](results/serving/SERVING.md#failover) |
| ใช้งานจริงผ่านเว็บ | 10 รายการแรกของ `ORDER` ได้สถานะครบ ทั้ง 2 GPU รับงาน | [E2E](results/deploy/E2E.md) |
| ค่าเครื่อง | **$7.94** สำหรับ 2 × NVIDIA L40S นาน 1 ชั่วโมง 38 นาที · รวม 2 รอบที่หยุดกลางทางเป็น $13.34 | [cost](results/cost.md) |

## ผลตาม Exit Criteria

เกณฑ์จาก [`test/TEST-PLAN.md`](test/TEST-PLAN.md)

| ข้อ | เงื่อนไข | ค่าที่ต้องได้ | ผลจริง | สรุป |
|---|---|---|---|---|
| 1 | Test Case ที่รันครบ | 82 จาก 82 ข้อ | 82 จาก 82 | ผ่าน |
| 2 | Test Case ขั้นต่ำของโจทย์ผ่าน | 18 จาก 18 ข้อ | 18 จาก 18 | ผ่าน |
| 3 | Test Case ทั้งหมดผ่าน | ≥ 95% และข้อที่ไม่ผ่านต้องไม่ใช่กติกา G หรือ R | 100% | ผ่าน |
| 4 | ข้อบกพร่องรุนแรงสูงที่ยังเปิดอยู่ | 0 ข้อ | 0 ข้อ (พบ 1 ข้อตอนสำรวจ แก้แล้ว) | ผ่าน |
| 5 | ข้อที่รุนแรงสูงจากการตรวจไขว้ที่ยังไม่แก้ | 0 ข้อ | 0 ข้อ (พบ 5 ข้อ แก้แล้วทั้งหมด) | ผ่าน |
| 6 | GIF ต่อ Test Case | 1 ไฟล์ · ≤ 3 MB · ≤ 20 วินาที · รวม ≤ 90 MB | 82 ไฟล์ · ใหญ่สุด 2.69 MB · รวม 75.7 MB | ผ่าน |
| 7 | คำตอบร่างยาวขึ้นก่อนสถานะสุดท้าย | ≥ 3 ครั้ง | TC-SSE-1 ผ่าน | ผ่าน |
| 8 | ชุด 30 ข้อความในโหมดจำลองเสร็จ | ≤ 60 วินาที | TC-G1-2 ผ่าน | ผ่าน |

## User Story → Requirement → Test Case → ผล

ครบทั้ง 17 เรื่องที่เป็น Must และเรื่องที่เหลือ · ผลจากรอบสุดท้ายใน [`test/TEST-REPORT.md`](test/TEST-REPORT.md) (82 จาก 82 ข้อผ่าน) · ทุก Test Case มี GIF ชื่อเดียวกันใน [`evidence/gif/`](evidence/gif/)

| User Story | ลำดับ | Requirement | Test Case | ผล |
|---|---|---|---|---|
| **US-01** **US-01** | Must | FR-01 FR-02 FR-14 G12 | TC-AUTH-1 TC-SSE-2 TC-G8-4 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 TC-AUTH-2 TC-SYS-1 | ผ่าน 9/9 |
| **US-02** **US-02** | Must | FR-03 FR-04 G1 | TC-G1-1 TC-G1-2 TC-G1-4 TC-G1-3 | ผ่าน 4/4 |
| **US-03** **US-03** | Must | FR-03 G2 | TC-G2-1 TC-G2-2 TC-G2-3 TC-G2-4 TC-G2-5 | ผ่าน 5/5 |
| **US-04** **US-04** | Must | FR-03 FR-04 FR-16 G3 | TC-G3-1 TC-G3-2 TC-G3-3 TC-G6-4 TC-BUG-1 | ผ่าน 5/5 |
| **US-05** **US-05** | Must | FR-04 FR-15 G4 | TC-G4-1 TC-G4-2 TC-G4-3 TC-SYS-1 TC-SYS-2 TC-SEC-1 TC-MOCK-1 TC-LB-1 | ผ่าน 8/8 |
| **US-06** **US-06** | Must | FR-03 FR-04 FR-15 G6 | TC-G6-1 TC-G6-2 TC-G6-3 TC-G6-4 TC-G6-5 TC-SYS-1 TC-SYS-2 TC-SEC-1 TC-MOCK-1 TC-LB-1 | ผ่าน 10/10 |
| **US-07** **US-07** | Must | FR-05 FR-08 FR-16 R1 G7 | TC-R1-1 TC-R1-2 TC-R1-3 TC-R1-4 TC-R1-5 TC-PRI-1 TC-PRI-2 TC-PRI-4 TC-PRI-3 TC-AI-1 TC-ERR-1 TC-SSE-1 TC-BUG-1 | ผ่าน 13/13 |
| **US-08** **US-08** | Must | FR-05 FR-08 R2 G7 | TC-R2-1 TC-R2-2 TC-R2-3 TC-PRI-1 TC-PRI-2 TC-PRI-3 TC-PRI-4 TC-AI-1 TC-ERR-1 TC-SSE-1 | ผ่าน 10/10 |
| **US-09** **US-09** | Must | FR-05 FR-08 FR-16 R3 G7 | TC-R3-1 TC-R3-2 TC-R3-3 TC-PRI-1 TC-PRI-3 TC-PRI-4 TC-PRI-2 TC-AI-1 TC-ERR-1 TC-SSE-1 TC-BUG-1 | ผ่าน 11/11 |
| **US-10** **US-10** | Must | FR-03 FR-05 FR-08 R4 G7 | TC-G2-5 TC-R4-1 TC-R4-2 TC-R4-3 TC-R4-4 TC-PRI-2 TC-PRI-3 TC-PRI-1 TC-PRI-4 TC-AI-1 TC-ERR-1 TC-SSE-1 | ผ่าน 12/12 |
| **US-11** **US-11** | Must | FR-05 FR-06 FR-09 FR-15 | TC-AI-1 TC-ERR-1 TC-SSE-1 TC-SSE-2 TC-G12-1 TC-UI-1 TC-LOG-1 TC-SYS-1 TC-SYS-2 TC-SEC-1 TC-MOCK-1 TC-LB-1 | ผ่าน 12/12 |
| **US-12** **US-12** | Must | FR-04 FR-05 FR-07 FR-15 G5 | TC-G5-1 TC-G5-2 TC-G5-3 TC-G5-4 TC-G5-5 TC-G5-6 TC-ERR-1 TC-OUT-2 TC-AI-1 TC-SSE-1 TC-SYS-1 TC-SYS-2 TC-SEC-1 TC-MOCK-1 TC-LB-1 | ผ่าน 15/15 |
| **US-13** **US-13** | Must | FR-02 FR-09 FR-14 G12 | TC-AUTH-1 TC-SSE-2 TC-G8-4 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 TC-SSE-1 TC-UI-1 TC-LOG-1 TC-SYS-1 | ผ่าน 11/11 |
| **US-14** **US-14** | Must | FR-02 FR-10 G8 G12 | TC-G8-1 TC-G8-2 TC-G8-3 TC-G8-4 TC-G8-5 TC-AUD-1 TC-AUTH-1 TC-SSE-2 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 | ผ่าน 12/12 |
| **US-15** **US-15** | Must | FR-02 FR-11 G9 G10 G12 | TC-G9-1 TC-G9-2 TC-G9-4 TC-G10-1 TC-G10-2 TC-G10-3 TC-AUTH-1 TC-SSE-2 TC-G8-4 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 | ผ่าน 13/13 |
| **US-16** **US-16** | Must | FR-02 FR-12 G11 G12 | TC-G11-1 TC-AUTH-1 TC-SSE-2 TC-G8-4 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 | ผ่าน 8/8 |
| **US-17** **US-17** | Must | FR-02 FR-13 FR-14 FR-15 G12 | TC-AUTH-1 TC-SSE-2 TC-G8-4 TC-G12-1 TC-G12-2 TC-G12-3 TC-G12-4 TC-G6-1 TC-LB-1 TC-FO-1 TC-FO-2 TC-SYS-1 TC-SYS-2 TC-SEC-1 TC-MOCK-1 | ผ่าน 15/15 |
| **US-18** **US-18** | Should | FR-17 | TC-ML-1 TC-SRV-1 | ผ่าน 2/2 |
| **US-19** **US-19** | Could | FR-17 | TC-ML-1 TC-SRV-1 | ผ่าน 2/2 |

## สิ่งที่ยังไม่ผ่านหรือยังไม่ได้ยืนยัน

| เรื่อง | สถานะ | ผลกระทบ |
|---|---|---|
| คะแนนบนชุดวัดผลลับ | ยังไม่ทราบ เพราะเฉลยอยู่กับผู้สอน | ค่าบน validation สูงกว่าเป้ามาก และโมเดลตอบชุดลับหมวดละ 18–19 ข้อความเท่า ๆ กัน จึงคาดว่าใกล้เคียง validation |
| รายการที่โมเดลตอบผิดในชุดลับ (M4b) | ยังไม่มี `id` ที่อ่านด้วยตาแล้วยืนยันว่าผิด จึงไม่ระบุ ([COMPARE ข้อ 5](results/train/COMPARE.md)) | ยังบอกไม่ได้ว่าโมเดลพลาดกับข้อความแบบใดในชุดลับ |
| ข้อความที่ไม่เหมือนชุดเทรน | ยังไม่ได้ทดสอบภาษาไทย คำสะกดผิด หรือหลายเรื่องในข้อความเดียว | ค่า 0.999 ใช้ได้กับข้อความแบบเดียวกับ Bitext เท่านั้น เจ้าหน้าที่แก้ผลในเว็บได้พร้อมเหตุผล (G8) |
| ความมั่นใจของโมเดล | ได้ 99% ทั้ง 200 ข้อความของชุดลับ | กติกา R2 (มั่นใจ < 60) แทบไม่ทำงานกับโมเดลนี้ ต้องปรับเทียบความมั่นใจก่อนพึ่งกติกานี้ |
| เมื่อเหลือ GPU ใบเดียว | ที่ 128 คน p95 TTFT เป็น 2,083 ms เกิน SLO 83 ms | ต้องรับรวมให้ต่ำกว่า 128 คน ถ้าต้องการให้อยู่ใน SLO แม้ GPU หายไป 1 ใบ |

## เงื่อนไขการใช้งานต่อ

- เครื่อง GPU ปิดแล้วหลังวัดเสร็จ ([หลักฐาน](results/cost.md)) เมื่อจะใช้งานจริงให้เปิดตาม [`app/RUNBOOK-MODAL.md`](app/RUNBOOK-MODAL.md) และใช้ `adapter.tar.gz` จาก Release `hw-final`
- รอบปรับปรุงถัดไปควรลอง `max-num-seqs` 128 และ 256 และทดสอบกับข้อความจริงของลูกค้า
