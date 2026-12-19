# C1 · 10 รายการแรกของ ORDER ผ่านเว็บ (โหมด GPU)

- ป้ายเครื่อง: `hw-24b-hjtve1` · build-stamp ขณะอัด: `SupportTriage (ข้อ 5) · tag=hw-24b-hjtve1 · mode=gpu · commit=642c487 · instance=ta-01MA6SHS6E86DR23Q7CPK24FYR UTC 2026-12-19 10:17:54`
- เวลาเขียนไฟล์: 2026-12-19T10:18:14.952Z · batch `a757f958914b` · ภาพ: `evidence/gif/gpu-e2e.gif`
- `request_id` และ `x_upstream` คือค่าที่ NGINX บนเครื่อง GPU ตอบกลับมา และเว็บบันทึกไว้ ตรวจซ้ำได้ใน `results/serving/nginx_access.log`
- จำนวนรายการต่อกลุ่ม GPU: GPU 0 = 6 · GPU 1 = 4

| # | id | request_id | x_upstream | status |
|--:|---|---|---|---|
| 1 | 2ea9c220 | 7977052e132c42dad63e805d928113e1 | 127.0.0.1:8001 | OK |
| 2 | a078cd64 | f38e7e74eabc47b144b95fbbc7aec0ca | 127.0.0.1:8002 | OK |
| 3 | 223e8312 | 204a5a35240c822892de28ad00cc641e | 127.0.0.1:8002 | ALERT |
| 4 | f7f0b8fb | 325734be94599288423b5d977c1f2565 | 127.0.0.1:8001 | OK |
| 5 | 4b07c5cc | 20296af566ad76035411be61d9a4c117 | 127.0.0.1:8001 | OK |
| 6 | a17ca71c | 9bc63b612214d12c644faca9664c2dbd | 127.0.0.1:8002 | OK |
| 7 | 45a21947 | 7da9317e171ca3c942be054ae68957c9 | 127.0.0.1:8001 | ALERT |
| 8 | cfdf5974 | 6ce7d0b66846579aa3fd04035cdb8bec | 127.0.0.1:8001 | ALERT |
| 9 | 189db90e | 06eeee30c1d03c0e030a47a237a58179 | 127.0.0.1:8002 | OK |
| 10 | 5dcc5c32 | 1e50a59fdb1e18efdf92edbc300c6280 | 127.0.0.1:8001 | OK |
