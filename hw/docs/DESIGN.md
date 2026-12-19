# System Design Document · โจทย์ 5 · SupportTriage

> **โปรเจกต์:** SupportTriage — จัดหมวดคำขอความช่วยเหลือและร่างคำตอบ (แทร็ก B: `Qwen/Qwen3-4B-Instruct-2507` + LoRA/QLoRA + vLLM + NGINX + SSE Streaming)  
> **ผู้สอบ:** เลขผู้สอบ `24` · รหัสพนักงาน `33634` · ชื่อ-นามสกุล `ธนรัฐ ศรีหาผล` · Repository `cwn-id24-track-b`  
> **ป้ายเครื่อง:** `hw-24b-hjtve1` *(nonce `hjtve19osqrc` · SEED `3087661545`)*  
> **อ้างอิง:** [README.md](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/README.md) · [05_supporttriage.md](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/problems/05_supporttriage.md) · [REQUIREMENTS.md](REQUIREMENTS.md)

---

## 1. แผนภาพสถาปัตยกรรมและการออกแบบ (Mermaid 4 ภาพ)

### 1.1 Architecture Diagram (ระบบ 2 ฝั่ง: เครื่องเรา ↔ เครื่องที่เช่า 2× GPU + SSE Streaming)

ระบบแยกเป็น 2 ฝั่งที่สื่อสารกันด้วย HTTP Streaming (SSE) โดยตรง (**ไม่มี message broker**): ฝั่งเครื่องเราเก็บฐานข้อมูล PostgreSQL, คิว Outbox, กติกาธุรกิจ R1–R4 และ G1–G12 พร้อมส่งต่อสตรีมคำตอบร่างไปยังเบราว์เซอร์แบบเรียลไทม์ ส่วนฝั่ง GPU (หรือโหมดจำลอง `mock-ai-0`/`mock-ai-1`) คืนผลทำนายดิบแบบ SSE ผ่าน NGINX `least_conn` ที่มี `proxy_buffering off`

```mermaid
flowchart LR
    subgraph Local["เครื่องเรา (Docker Compose · โหมดจำลองและโหมดจริง)"]
        U["ผู้ใช้ 3 บทบาท (Browser)"]
        W["Next.js Web App :3430 · Auth · Submit · Rules R1-R4 · SSE · Results · Report · Telemetry"]
        PG[("PostgreSQL 16 · Users · Batches · Outbox Items · Overrides · Stats")]
        D["Dispatcher Worker · G4 4:1 · G5 Retry 3x · SSE Stream & Logprobs Parser"]
        U -->|"HTTP :3430 + SSE /api/items/:id/stream"| W
        W <-->|"SQL + Atomic Tx"| PG
        D <-->|"FOR UPDATE SKIP LOCKED + Stream Buffer"| PG
        D -.->|"Push reply chunks + ttft_ms"| W
    end

    subgraph MockMode["โหมดจำลอง (AI_MODE=mock · ใน Docker Compose เดียวกัน)"]
        MN["NGINX 1.27 :8080 · least_conn · proxy_buffering off · log_format hw"]
        M0["mock-ai-0 :8001 · Deterministic SSE Mock"]
        M1["mock-ai-1 :8002 · Deterministic SSE Mock"]
        MN -->|"least_conn"| M0
        MN -->|"least_conn"| M1
    end

    subgraph GpuNode["เครื่องที่เช่า 1 โหนด x 2 GPU (AI_MODE=gpu)"]
        GN["NGINX 1.27 :8080 · Bearer Auth · least_conn · proxy_buffering off"]
        V0["vLLM Replica GPU 0 · 127.0.0.1:8001 (CUDA 0) · Qwen3-4B + Adapter"]
        V1["vLLM Replica GPU 1 · 127.0.0.1:8002 (CUDA 1) · Qwen3-4B + Adapter"]
        GN -->|"least_conn + proxy_buffering off"| V0
        GN -->|"least_conn + proxy_buffering off"| V1
    end

    D -->|"POST /v1/chat/completions stream=true (AI_MODE=mock)"| MN
    D -->|"POST /v1/chat/completions stream=true + Bearer Key (AI_MODE=gpu)"| GN
```

---

### 1.2 Entity-Relationship Diagram (PostgreSQL Schema)

ฐานข้อมูลเก็บผู้ใช้, session, ชุดข้อความ (`batches`), รายการข้อความที่ทำหน้าที่เป็น Outbox ในตัว (`items` พร้อมคอลัมน์สำหรับข้อความ, `reply_draft`, `ttft_ms`, และผลทำนาย), ประวัติการแก้ป้ายสถานะ (`item_overrides`), สถิติสุขภาพของ upstream (`upstream_stats`), และสถานะระบบ (`system_state`)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "has"
    USERS ||--o{ BATCHES : "submits"
    USERS ||--o{ ITEM_OVERRIDES : "overrides"
    BATCHES ||--|{ ITEMS : "contains"
    ITEMS ||--o{ ITEM_OVERRIDES : "has_history"

    USERS {
        uuid id PK
        text username UK
        text password_hash
        text display_name
        text role "staff | reviewer | admin"
        text unit "U1 | U2 | NULL"
    }

    SESSIONS {
        text token PK
        uuid user_id FK
        timestamptz expires_at
    }

    BATCHES {
        uuid id PK
        uuid submitted_by FK
        text unit "U1 | U2"
        boolean urgent
        integer item_count
        timestamptz created_at
    }

    ITEMS {
        uuid id PK
        uuid batch_id FK
        text unit "U1 | U2"
        boolean urgent
        bigint enqueue_order UK "Order accepted into the outbox"
        integer batch_line_no "Line index in submit-text starting at 1"
        text raw_input_line "Original line including mock prefix if any"
        text message_text "Customer message without mock prefix"
        integer message_len "L: trimmed Unicode code point length"
        text status "QUEUED | PROCESSING | OK | WARN | ALERT | INVALID | ERROR"
        text original_status "NULL until first final status"
        bigint dispatch_seq "First pickup seq starting at 1"
        integer attempts "0..3"
        text pred_category "Uppercase trimmed category or NULL"
        text pred_intent "Lowercase intent or NULL"
        integer conf_pct "0..100 or NULL"
        text reply_draft "Streamed and final reply text"
        integer reply_len "0..2000 or NULL"
        integer ttft_ms "First chunk latency in ms or NULL"
        jsonb raw_response
        text x_upstream
        text request_id
        text error_message
        timestamptz created_at
        timestamptz completed_at
    }

    ITEM_OVERRIDES {
        uuid id PK
        uuid item_id FK
        text prev_status
        text new_status
        text reason
        uuid overridden_by FK
        timestamptz created_at
    }

    UPSTREAM_STATS {
        text upstream PK "Same value as X-Upstream"
        integer response_count
        timestamptz last_response_at
        integer ok_count
        integer err_count
        boolean last_ok
        timestamptz last_ok_at
        timestamptz last_err_at
        timestamptz updated_at
    }

    SYSTEM_STATE {
        text key PK "dispatcher_paused | urgent_streak | last_dispatch_seq | vast_instance_id"
        text value
        timestamptz updated_at
    }
```

---

### 1.3 Sequence Diagram (เส้นทางของชุดข้อความ 1 ชุด ตั้งแต่ส่งงาน สตรีมคำตอบร่าง จนดูผลและรายงาน)

```mermaid
sequenceDiagram
    actor Staff as "เจ้าหน้าที่ (staff1 / staff2)"
    participant Web as "Next.js Web (:3430)"
    participant DB as "PostgreSQL Outbox"
    participant Disp as "Dispatcher"
    participant Nginx as "NGINX least_conn (:8080)"
    participant AI as "vLLM (GPU 0/1) หรือ mock-ai-0/1"
    actor Reviewer as "หัวหน้ากะ (reviewer1)"

    Staff->>Web: "1. POST /api/batches (lines[], urgent)"
    Web->>Web: "2. ตรวจ G12, G1 (1-30), G2 (1-500 ไม่ว่าง), G3 (urgent <= 5), คำนวณ L"
    Web->>DB: "3. Tx LOCK batches/items -> ตรวจ G6 (P + n <= 200 หรือ 429 + Retry-After)"
    DB-->>Web: "บันทึก batches + items (QUEUED)"
    Web-->>Staff: "201 Created (รับทั้งชุด)"

    loop "วนจนกว่า Outbox ว่าง (เมื่อ dispatcher_paused = false)"
        Disp->>DB: "4. Tx Advisory Lock -> หยิบ 1 แถวตาม G4 (ด่วน 4 : ปกติ 1) + กำหนด seq ครั้งแรก -> PROCESSING"
        Disp->>Nginx: "5. POST /v1/chat/completions (stream=true, logprobs=true) + Bearer Key"
        Nginx->>AI: "6. least_conn + proxy_buffering off"
        loop "SSE chunks จนถึง [DONE]"
            AI-->>Nginx: "SSE delta chunk (text + token logprob)"
            Nginx-->>Disp: "7. Stream chunk + X-Request-Id + X-Upstream"
            Disp->>Web: "8. อัปเดต ttft_ms (chunk แรก) และส่งส่วน reply ไปยัง SSE channel"
            Web-->>Staff: "SSE event อัปเดต reply-draft และ data-ttft-ms"
        end
        alt "HTTP 200 และแปลง JSON {category, intent, reply} สำเร็จ"
            Disp->>Disp: "9. คำนวณ conf_pct (จาก category logprobs), reply_len -> ตัดสิน R1-R4 & G7"
            Disp->>DB: "10. บันทึก status, original_status, reply_draft, ttft_ms, raw, x_upstream, request_id"
        else "HTTP != 200 หรือ timeout > 60s หรือสตรีมขาด หรือ JSON เสีย"
            Disp->>DB: "11. G5: attempts < 3 -> คืน QUEUED | attempts == 3 -> ERROR (answer=null)"
        end
    end

    Staff->>Web: "12. เปิด /results และหน้ารายละเอียดรายการ"
    Web->>DB: "SELECT items WHERE unit = user.unit ORDER BY created_at DESC"
    DB-->>Web: "รายการทั้งหมดในหน้าเดียว"
    Web-->>Staff: "แสดง result-row และ reply-draft พร้อม data-ttft-ms"
    Reviewer->>Web: "13. เปิด /report สำหรับวันที่ส่งตาม Asia/Bangkok"
    Web->>DB: "รวมสถานะล่าสุดของรายการที่เสร็จแล้วแยกทีม U1 / U2"
    Web-->>Reviewer: "ยอดรายวัน อัตราปกติ และปุ่มส่งออก CSV"
```

---

### 1.4 State Diagram (วงจรชีวิตสถานะของ 1 รายการ)

```mermaid
stateDiagram-v2
    [*] --> QUEUED : "รับทั้งชุดตาม G1-G3 และ G6"
    QUEUED --> PROCESSING : "หยิบตาม G4 และเพิ่ม attempts"
    PROCESSING --> QUEUED : "ล้มเหลวครั้งที่ 1 หรือ 2 (คง seq เดิม)"
    PROCESSING --> ERROR : "ล้มเหลวครั้งที่ 3 (เก็บ answer เป็น null)"
    PROCESSING --> INVALID : "R4 (L < 5 หรือ category นอก 11 หมวด)"
    PROCESSING --> ALERT : "ผ่าน R4 และหมวดเรื่องเงินที่ conf_pct >= 75"
    PROCESSING --> WARN : "ผ่าน R4 และเข้าเงื่อนไข WARN โดยไม่มี ALERT"
    PROCESSING --> OK : "ผ่าน R4 หมวดทั่วไป conf_pct >= 60 และ reply_len >= 20"
    WARN --> OK : "ตัวอย่าง G8 หัวหน้ากะแก้ผลพร้อมเหตุผล >= 10 ตัวอักษร"
    note right of OK : "รายงานใช้สถานะล่าสุดและเก็บผลแรกใน data-original-status"
```

---

## 2. API Contract ระหว่าง Dispatcher ↔ NGINX

ฝั่ง Dispatcher เรียก NGINX ด้วยมาตรฐาน OpenAI Chat Completions API ของ vLLM แบบ **SSE Streaming (`stream: true`)** ชุดเดียวกันทั้งโหมด GPU (`AI_MODE=gpu`) และโหมดจำลอง (`AI_MODE=mock`)

### 2.1 Endpoints ที่ NGINX เปิดบนพอร์ต `8080`

| Method & Path | การยืนยันตัวตน | หน้าที่ |
|---|---|---|
| `POST /v1/chat/completions` | ต้องมี `Authorization: Bearer <AI_API_KEY>` (ไม่มี/ผิด → `401`) | ส่งข้อความลูกค้า 1 ข้อความแบบ `stream: true` เพื่อรับ SSE chunks ของ JSON `{category, intent, reply}` พร้อม `logprobs` |
| `GET /v1/models` | ต้องมี `Authorization: Bearer <AI_API_KEY>` | ตรวจความพร้อมของ upstream vLLM / mock-ai |
| `GET /lb-health` | ต้องมี `Authorization: Bearer <AI_API_KEY>` | ตรวจว่า NGINX ทำงานอยู่ (`200 {"status":"ok",...}`) |

### 2.2 Request Contract (`POST /v1/chat/completions`)

**Headers:**
- `Content-Type: application/json`
- `Accept: text/event-stream`
- `Authorization: Bearer <AI_API_KEY>`
- `X-Item-Id: <uuid>` (สำหรับติดตามรายการในโหมดจำลอง เช่น นับจำนวนครั้งของ `fail2`; vLLM เพิกเฉยอย่างปลอดภัย)
- `X-Item-Attempt: <1|2|3>` (จำนวนครั้งปัจจุบันสำหรับ `fail2`; vLLM เพิกเฉยอย่างปลอดภัย)

**JSON Body (ใช้ system prompt และพารามิเตอร์ชุดเดียวกันทั้ง Baseline, Trained, และ Serving):**
```json
{
  "model": "<AI_MODEL เช่น supporttriage-llm>",
  "stream": true,
  "stream_options": { "include_usage": true },
  "temperature": 0,
  "max_tokens": 256,
  "logprobs": true,
  "top_logprobs": 1,
  "messages": [
    {
      "role": "system",
      "content": "You are a customer support triage assistant. Classify the English customer message into one of the 11 categories (ACCOUNT, ORDER, REFUND, CONTACT, INVOICE, PAYMENT, FEEDBACK, DELIVERY, SHIPPING, SUBSCRIPTION, CANCEL) and 27 intents, and draft a concise helpful reply. Respond with a single valid JSON object with keys in this exact order: {\"category\": \"...\", \"intent\": \"...\", \"reply\": \"...\"}."
    },
    {
      "role": "user",
      "content": "I want my money back for order {{Order Number}}"
    }
  ]
}
```
*(หมายเหตุ: ใน `AI_MODE=mock` Dispatcher ส่ง `raw_input_line` ที่มีส่วนนำ `[[<CATEGORY>:<conf_pct>:<reply_len>]]` ไปให้ `mock-ai-0`/`mock-ai-1` ตีความ ส่วนใน `AI_MODE=gpu` ส่ง `message_text` จริง)*

### 2.3 Response Contract จาก NGINX (SSE Stream)

**Response Headers (NGINX แนบทุกคำขอด้วย `always`):**
- `Content-Type: text/event-stream; charset=utf-8`
- `Cache-Control: no-cache`
- `X-Request-Id`: ค่า `$request_id` ความยาว 32 ตัวอักษรฐาน 16 ที่ NGINX สร้าง
- `X-Upstream`: ค่า `$upstream_addr` (เช่น `127.0.0.1:8001` หรือ `127.0.0.1:8002` ในโหมด GPU, หรือ IP:port ของ `mock-ai-0`/`mock-ai-1` ในโหมดจำลอง)

**Response Body (HTTP 200 · SSE Stream):**
```text
data: {"id":"chatcmpl-...","model":"supporttriage-llm","choices":[{"index":0,"delta":{"role":"assistant","content":"{\"category\": \""},"logprobs":{"content":[{"token":"{\"category\": \"","logprob":-0.0002}]}}]}

data: {"id":"chatcmpl-...","model":"supporttriage-llm","choices":[{"index":0,"delta":{"content":"REFUND"},"logprobs":{"content":[{"token":"REFUND","logprob":-0.0943}]}}]}

data: {"id":"chatcmpl-...","model":"supporttriage-llm","choices":[{"index":0,"delta":{"content":"\", \"intent\": \"get_refund\", \"reply\": \""},"logprobs":{"content":[{"token":"\", \"intent\": \"get_refund\", \"reply\": \"","logprob":-0.0050}]}}]}

data: {"id":"chatcmpl-...","model":"supporttriage-llm","choices":[{"index":0,"delta":{"content":"We are sorry"},"logprobs":{"content":[{"token":"We are sorry","logprob":-0.0120}]}}]}

...

data: [DONE]
```

### 2.4 การสตรีมคำตอบร่าง (`reply-draft`), การวัด `ttft_ms`, และการดึง `logprobs` ของช่อง `category`

1. **การวัด `ttft_ms`:** Dispatcher บันทึก `t_start = Date.now()` ก่อนส่ง HTTP และบันทึก `ttft_ms = Math.max(1, Math.round(Date.now() - t_start))` ทันทีที่ได้รับ SSE data chunk แรกที่มีเนื้อหา แล้วส่งค่า `ttft_ms` ไปยังช่อง SSE ของรายการ (`GET /api/items/:id/stream`) และบันทึกลงฐานข้อมูล
2. **การสตรีม `reply` ระหว่างที่โมเดลยังตอบไม่จบ:**
   - ระหว่างอ่าน SSE stream ของ vLLM / mock-ai Dispatcher จะสะสมข้อความดิบ (`buffer`) และสกัดส่วนข้อความที่อยู่ในค่าของคีย์ `"reply": "` แบบ incremental (รองรับ JSON escape เช่น `\"`, `\n`) ทันทีที่มีตัวอักษรใหม่เพิ่มขึ้นจะเผยแพร่ event `reply_delta` พร้อม `ttft_ms` ไปยังเบราว์เซอร์ที่เปิดหน้ารายละเอียดรายการอยู่ผ่าน `GET /api/items/:id/stream` (SSE)
   - หน้ารายละเอียดรายการอัปเดตข้อความใน `data-testid="reply-draft"` และแอตทริบิวต์ `data-ttft-ms` ทันทีที่ได้รับแต่ละ event
3. **การแปลง JSON หลังรับ `[DONE]`:**
   - แปลงข้อความเต็ม (`raw.text`) ด้วย `JSON.parse` ต้องเป็น JSON object ที่มีคีย์ `category` (string), `intent` (string), `reply` (string)
   - หากแปลง JSON ไม่ได้ หรือโครงสร้างขาดคีย์จำเป็น ถือว่า `answer = null` และเข้าสู่กลไกลองซ้ำตาม **G5**
   - **ข้อสำคัญสำหรับ R4:** ค่า `category` หลังทำ `trim().toUpperCase()` ที่ไม่อยู่ใน 11 หมวดของร้าน (เช่น `BILLING`) **ไม่ถือว่า `answer = null`** แต่ให้เก็บค่าตามจริงเพื่อส่งเข้ากติกา **R4 (`INVALID`)**
4. **การดึง token `logprobs` เฉพาะค่าของ `category`:**
   - สะสมรายการ `{token, logprob}` จากทุก SSE chunk ที่ได้รับ พร้อมช่วง offset `[start, end)` ในข้อความเต็ม
   - หาช่วงตำแหน่ง `[valStart, valEnd)` ของค่า `"category"` ด้วย regex `/"category"\s*:\s*"([^"]*)"/` (ไม่รวมเครื่องหมายคำพูด)
   - คัดเลือกทุก token ที่ซ้อนทับภายใน `[valStart, valEnd)` เก็บใน `raw.logprobs` แล้วคำนวณ `conf = Math.exp(sum(logprob))` และ `conf_pct = Math.max(0, Math.min(100, Math.floor(conf * 100)))`
5. **การคำนวณ `reply_len` และ `L`:**
   - `reply_len = Array.from(reply.trim()).length` (จำนวน Unicode code point ของ `reply` หลังตัดช่องว่างหัวท้าย, อยู่ในช่วง `0–2,000`)
   - `L = Array.from(message_text.trim()).length` (คำนวณตั้งแต่รับเข้า ไม่นับส่วนนำจำลอง `[[...]] `)

### 2.5 รูปแบบล็อกและการตั้งค่า NGINX (ใช้เหมือนกันทั้งโหมด GPU และโหมดจำลอง)

```nginx
log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|$request_method|$uri|hw-24b-hjtve1';
access_log /root/hw/results/serving/nginx_access.log hw;   # โหมดจำลอง mount ออกที่ hw/app/logs/nginx_access.log
error_log  /root/hw/results/serving/nginx_error.log warn;
add_header X-Request-Id $request_id always;
add_header X-Upstream   $upstream_addr always;
```

- **พอร์ต upstream โหมด GPU (ตายตัวตามแทร็ก B):** GPU 0 = `127.0.0.1:8001` (`CUDA_VISIBLE_DEVICES=0`) · GPU 1 = `127.0.0.1:8002` (`CUDA_VISIBLE_DEVICES=1`)
- **การตั้งค่า Failover และ Streaming (`c3`):** `least_conn`, `proxy_buffering off`, `proxy_http_version 1.1`, `proxy_set_header Connection ""`, `max_fails=1 fail_timeout=30s`, `proxy_connect_timeout 2s`, `proxy_read_timeout 60s`, `proxy_next_upstream error timeout http_502 http_503 http_504 non_idempotent`

---

## 3. การออกแบบ Outbox และ Dispatcher สำหรับ G3, G4, G5, G6

### 3.1 การรับชุดข้อความแบบ Atomic (G1, G2, G3, G6)

เมื่อ `POST /api/batches` ได้รับคำขอจาก `staff1` (`U1`) หรือ `staff2` (`U2`):
1. **ตรวจเบื้องต้นก่อนเปิดธุรกรรมฐานข้อมูล:**
   - แยกข้อความจาก `submit-text` ด้วยการขึ้นบรรทัดใหม่ (`\r?\n`); หากข้อความทั้งหมดว่างเปล่า → ปฏิเสธ (G1: `0` รายการ)
   - **G1:** จำนวนบรรทัด `n` ต้องอยู่ในช่วง `1..30` (หาก `0` หรือ `> 30` → HTTP `422` ปฏิเสธทั้งชุด)
   - **G2:** ตรวจทุกบรรทัด หากเป็นโหมด `AI_MODE=mock` ให้แยกส่วนนำ `^\[\[([^:\]]+):(\d+):(\d+)\]\] (.*)$` ก่อน (ส่วนนำและช่องว่าง 1 ตัวที่ตามมาไม่นับในความยาว); ข้อความลูกค้าหลังตัดช่องว่างหัวท้ายต้องมีจำนวน Unicode code point `1..500` (ห้ามบรรทัดว่าง `0` ตัวอักษร และห้ามเกิน `500` ตัวอักษร; มีบรรทัดใดผิด → HTTP `422` ปฏิเสธทั้งชุด)
   - **G3:** หาก `urgent = true` จำนวนบรรทัดต้อง `<= 5` (หาก `> 5` → HTTP `422` ปฏิเสธทั้งชุด) *(ใน `BUG_MODE=1` BUG-03 ตรวจ `< 5` ทำให้ชุดด่วน 5 ข้อความถูกปฏิเสธ)*
2. **เปิดธุรกรรม PostgreSQL (`BEGIN`) เพื่อตรวจ G6 และเขียน Outbox แบบ Atomic:**
   - `LOCK TABLE batches, items IN SHARE ROW EXCLUSIVE MODE` เพื่อป้องกัน race condition เมื่อส่งพร้อมกันหลายคำขอ
   - **G6 (เฉพาะชุดปกติ `urgent = false`):**
     - นับ `P = SELECT count(*) FROM items WHERE urgent = false AND status IN ('QUEUED', 'PROCESSING')`
     - หาก `P + n > 200`: คำนวณ `retryAfter = Math.max(60, Math.ceil((P + n - 200) / 8) * 60)` → `ROLLBACK` → ตอบ HTTP `429` พร้อม header `Retry-After: <retryAfter>` และ JSON ข้อความผิดพลาด
     - ชุดด่วน (`urgent = true`) ข้ามการตรวจ G6 และไม่ถูกนับรวมใน `P`
   - ผ่านทุกเงื่อนไข → `INSERT INTO batches` + `INSERT INTO items` (สถานะ `QUEUED`, `attempts = 0`, `dispatch_seq = NULL`, `batch_line_no = 1..n`) ให้ฐานข้อมูลออก `enqueue_order` เพิ่มขึ้นตามลำดับระหว่างถือ lock → `COMMIT` → ตอบ `201`

### 3.2 การหยิบงานจาก Outbox ตามลำดับ 4 : 1 (G4)

Dispatcher ทำงานเป็น worker pool (4 concurrent HTTP streaming requests เพื่อให้ชุด 30 ข้อความในโหมดจำลองเสร็จภายใน 60 วินาที) โดยแยกขั้นตอน **Pick (Serialized ใน DB Tx)** ออกจาก **Stream AI (Concurrent HTTP)**:

1. เปิดธุรกรรมสั้นและรับ `pg_advisory_xact_lock(42005)` ทุก worker รวมถึง API หยุด/เปิด Dispatcher ใช้ lock เดียวกัน หาก `dispatcher_paused = true` จบธุรกรรมโดยไม่หยิบงาน
2. เลือกแถว `QUEUED` ด้วย `FOR UPDATE SKIP LOCKED`:
   - ถ้ามีแถวรอลองซ้ำ (`dispatch_seq IS NOT NULL`) ให้หยิบไปลองซ้ำโดยคง `dispatch_seq` เดิม (ไม่นับเปลี่ยนลำดับ G4)
   - สำหรับแถวที่ยังไม่เคยหยิบ ให้เลือกงานด่วนก่อน ยกเว้นเมื่อมีงานปกติรออยู่และ `urgent_streak >= 4` ให้เลือกงานปกติ; หากคิวที่เลือกว่างให้หยิบจากอีกคิว ในแต่ละคิวเรียงตาม `ORDER BY enqueue_order ASC` (FIFO)
   - เมื่อหยิบด่วนครั้งแรกให้เพิ่ม `urgent_streak` ทีละ 1; เมื่อหยิบปกติให้ตั้ง `urgent_streak = 0` จึงหยิบด่วนต่อเนื่องได้ตราบที่ไม่มีปกติรอ
   - เมื่อหยิบครั้งแรกให้เพิ่ม `system_state['last_dispatch_seq']` จากค่าเริ่มต้น 0 ทีละ 1 แล้วใช้เป็น `dispatch_seq` ในธุรกรรมเดียวกัน
   - ตั้ง `status = 'PROCESSING'` และเพิ่ม `attempts = attempts + 1` ก่อนส่ง HTTP
3. `COMMIT` แล้วส่ง HTTP Streaming ไปยัง NGINX ทันที

### 3.3 การลองซ้ำ 3 ครั้งและอัปเดต Telemetry (G5)

- เรียก `POST ${AI_BASE_URL}/v1/chat/completions` ด้วย timeout รวม `60 วินาที` จนกว่าจะได้รับ `[DONE]` ครบ
- อ่าน header `X-Upstream` และ `X-Request-Id` จาก NGINX (ห้ามสร้าง `request_id` เอง)
- **กรณีสำเร็จ (HTTP 200 + สตรีมจบถึง `[DONE]` + แปลง JSON และดึง `logprobs` สำเร็จ):**
  - คำนวณ `conf_pct`, `reply_len` และประเมินกติกา R1–R4 + G7 ด้วย `web/lib/rules.ts`
  - บันทึก `status`, `original_status = status`, `pred_category`, `pred_intent`, `conf_pct`, `reply_draft`, `reply_len`, `ttft_ms`, `raw_response`, `x_upstream`, `request_id`, `completed_at = now()`
  - ส่ง event `done` ไปยัง SSE subscribers ของรายการนั้น
  - อัปเดต `upstream_stats`: `ok_count = ok_count + 1`, `last_ok = true`, `last_ok_at = now()`
- **กรณีล้มเหลว (HTTP ≠ 200, timeout > 60s, สตรีมขาดก่อน `[DONE]`, เครือข่ายล้ม, หรือ JSON แปลงไม่ได้):**
  - อัปเดต `upstream_stats` (หากทราบ upstream): `err_count = err_count + 1`, `last_ok = false`, `last_err_at = now()`
  - ถ้า `attempts < 3`: ตั้ง `status = 'QUEUED'`, ล้าง `reply_draft` ชั่วคราวของรอบที่ล้มเหลว, คง `dispatch_seq` และ `attempts` เดิมเพื่อให้ลองซ้ำ
  - ถ้า `attempts >= 3`: ตั้ง `status = 'ERROR'`, `original_status = 'ERROR'`, `pred_category = NULL`, `pred_intent = NULL`, `conf_pct = NULL`, `reply_len = NULL`, `completed_at = now()` และหยุดไม่ส่งครั้งที่ 4

### 3.4 นิยามสถานะ `up` / `down` ของหน้า `/telemetry`

- แสดง 1 แถว (`upstream-row`) ต่อ upstream ที่กำหนดไว้ (`mock-ai-0`, `mock-ai-1` ในโหมดจำลอง หรือ `127.0.0.1:8001`, `127.0.0.1:8002` ในโหมด GPU) เริ่มต้น `response_count = 0`
- เมื่อได้รับ HTTP response จาก upstream ให้เพิ่ม `response_count` และอัปเดต `last_response_at`
- `data-state="down"` เมื่อคำขอล่าสุดที่ส่งไป upstream นั้นล้มเหลว หรือไม่มีคำตอบจาก upstream นั้นใน 30 วินาทีล่าสุดขณะที่ upstream อื่นมีคำตอบในช่วงเดียวกัน; กรณีอื่นแสดง `up`
- `data-count` แสดงจำนวนคำตอบที่ได้จาก upstream นั้นตั้งแต่ reset

---

## 4. ข้อกำหนดของเว็บเพื่อการตรวจ (ครบทั้ง 5 ส่วน)

> นำมาจาก [README.md §ข้อกำหนดของเว็บเพื่อการตรวจ](https://github.com/Tuchsanai/Teaching_CWN2026/blob/main/05_Final_Homework/README.md#ข้อกำหนดของเว็บเพื่อการตรวจ) และปรับรายละเอียดเฉพาะโจทย์ 5 · SupportTriage

### ส่วนที่ 1 · การเปิดระบบ

ชุดทดสอบอัตโนมัติจะเปิดระบบด้วยคำสั่ง 3 บรรทัดโดยไม่แก้ไขไฟล์ใด:

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

- หลังคำสั่งที่ 3 จบ `GET http://127.0.0.1:3430/api/health` ต้องตอบ HTTP `200` พร้อม `{"status":"ok"}` ภายใน **600 วินาที**
- ค่าเริ่มต้นใน `hw/app/.env.example` (โหมดจำลอง):
  - `AI_MODE=mock`
  - `AI_BASE_URL=http://nginx:8080`
  - `AI_API_KEY=hw-mock-key`
  - `AI_MODEL=supporttriage-llm`
  - `ENABLE_TEST_API=1`
  - `TEST_KEY=hw-test-key`
  - `BUG_MODE=0`
  - `MOCK_DELAY_MS=200`
  - `STUDENT_TAG=hw-24b-hjtve1`
- ชื่อ service ใน `hw/app/docker-compose.yml` ต้องใช้ชื่อตายตัว: **`web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1`**
- NGINX ของโหมดจำลองใช้ `least_conn` + `proxy_buffering off` + Passive Failover และ `log_format hw` ป้าย `hw-24b-hjtve1` เขียนล็อกออกมาที่ `hw/app/logs/nginx_access.log` (bind mount)
- ชุดขนาด 30 ข้อความต้องได้สถานะสุดท้ายครบภายใน **60 วินาที**

### ส่วนที่ 2 · บัญชีทดสอบ

รหัสผ่านของทุกบัญชีในโหมดจำลองคือ **`Hw-test-pass`** (seed อัตโนมัติในฐานข้อมูลและคงไว้เมื่อเรียก `POST /api/test/reset`):

| ชื่อผู้ใช้ | บทบาท | หน่วยงาน | สิทธิ์ |
|---|---|---|---|
| `staff1` | ผู้ส่งงาน (`staff`) | `U1` (ทีมอีเมล) | ส่งงาน `/submit` และดูผล `/results` ของทีมอีเมล (`U1`) เท่านั้น |
| `staff2` | ผู้ส่งงาน (`staff`) | `U2` (ทีมแชต) | ส่งงาน `/submit` และดูผล `/results` ของทีมแชต (`U2`) เท่านั้น |
| `reviewer1` | ผู้ตรวจทาน (`reviewer`) | ทุกหน่วยงาน (`U1`, `U2`) | ดูผล `/results` ทุกทีม, แก้ผลตาม G8, ดูรายงาน `/report` และส่งออก CSV |
| `admin1` | ผู้ดูแลระบบ (`admin`) | — | ดูหน้า `/telemetry` อย่างเดียว |

### ส่วนที่ 3 · ตัวประมวลผลจำลองและ API สำหรับทดสอบ

**กติกาของ `mock-ai-0` และ `mock-ai-1`** (ใช้ API contract เดียวกับ vLLM และตอบแบบ SSE `stream: true`):
1. ตรวจข้อความที่ส่งเข้ามาตามลำดับ:
   - มีคำว่า `poison` (ไม่สนตัวพิมพ์เล็ก/ใหญ่) → ตอบ HTTP `500` ทันทีทุกครั้ง
   - มีคำว่า `fail2` และเป็นครั้งที่ `1` หรือ `2` ของรายการนั้น → ตอบ HTTP `500` ทันที; ครั้งที่ `3` ดำเนินการต่อตามข้อถัดไป
   - มีคำว่า `badjson` (กรณีทดสอบ JSON เสีย) → ตอบ HTTP `200` พร้อมเนื้อหา JSON ที่แปลงไม่ได้ `{"category":"ORDER"` (เข้า G5)
2. ตรวจส่วนนำรูปแบบ `[[<CATEGORY>:<conf_pct>:<reply_len>]]` ตามด้วยช่องว่าง 1 ตัวและข้อความ เช่น `[[REFUND:90:120]] I want my money back`:
   - ข้อความที่ไม่มีส่วนนำ → ใช้ค่าตั้งต้น `category = "ORDER"`, `conf_pct = 90`, `reply_len = 120`
   - `intent` ในโหมดจำลอง = เจตนาแรกของหมวดตามตารางในหัวข้อ 2 ของ `05_supporttriage.md` (`ACCOUNT` → `create_account`, `ORDER` → `cancel_order`, `REFUND` → `check_refund_policy`, `CONTACT` → `contact_customer_service`, `INVOICE` → `check_invoice`, `PAYMENT` → `check_payment_methods`, `FEEDBACK` → `complaint`, `DELIVERY` → `delivery_options`, `SHIPPING` → `change_shipping_address`, `SUBSCRIPTION` → `newsletter_subscription`, `CANCEL` → `check_cancellation_fee`; หมวดนอก 11 หมวดเช่น `BILLING` → `unknown_intent`)
   - ส่วนนำและช่องว่าง 1 ตัวที่ตามมา **ไม่นับ** ใน `L` และ **ไม่นับ** ในเพดาน 500 ตัวอักษรของ G2
   - สร้าง token `logprobs` สำหรับค่า `category`: `logprob = ln((conf_pct + 0.5) / 100)` เมื่อ `conf_pct < 100` หรือ `0.0` เมื่อ `conf_pct = 100` เพื่อให้ `floor(100 * exp(sum(logprob))) === conf_pct`
3. **การสตรีมคำตอบร่างในโหมดจำลอง:**
   - หน่วงเวลาเริ่มต้น (เช่น `MOCK_DELAY_MS` หรือเล็กน้อยก่อน chunk แรก) แล้วสตรีม JSON ส่วนหัว `{"category":"<CAT>","intent":"<INTENT>","reply":"`
   - สตรีมเนื้อหา `reply` เป็นตัวอักษร `x` จำนวน `reply_len` ตัว แบ่งเป็น **chunk ละ 10 ตัวอักษร ห่างกัน 100 ms** (เช่น `reply_len = 120` จะได้ 12 chunks ห่างกัน 100 ms) แล้วปิดด้วย `"}` และ `data: [DONE]`

**Test API** (เปิดเมื่อ `ENABLE_TEST_API=1` และตรวจ header `X-Test-Key: hw-test-key` ไม่เช่นนั้นตอบ `403`/`404`):

| API | พฤติกรรม |
|---|---|
| `POST /api/test/reset` | หยุดหยิบงานและรอคำขอที่ส่งแล้วจบก่อนล้างชุดงาน รายการ ประวัติแก้ไข และยอดรายงาน รีเซ็ตสถิติของ upstream ทั้งสอง คงบัญชีผู้ใช้ทั้ง 4 แล้วตั้ง `dispatcher_paused = false`, `urgent_streak = 0`, `last_dispatch_seq = 0` เลขหยิบครั้งถัดไปคือ 1 |
| `POST /api/test/dispatcher` | รับ body `{"paused": true}` หรือ `{"paused": false}` เพื่อหยุดหรือเปิดการทำงานของ Dispatcher (ใช้ทดสอบ G4 และ G6) |

### ส่วนที่ 4 · หน้าเว็บ, `data-testid` และ `data-*` Attributes

| หน้า | เส้นทาง | `data-testid` ที่ต้องมี |
|---|---|---|
| เข้าสู่ระบบ | `/login` | `login-username` · `login-password` · `login-submit` · `login-error` |
| ส่งงาน | `/submit` | `submit-text` (`<textarea>` 1 บรรทัดต่อ 1 ข้อความ) · `submit-urgent` (`<input type="checkbox">`) · `submit-send` · `submit-error` |
| ผล | `/results` | `result-row` (1 แถวต่อ 1 รายการ) · ปุ่ม `override-open` ในแถว (แสดงเฉพาะ `reviewer1`) |
| รายละเอียดรายการ | `/results/[id]` (หรือแผงรายละเอียดที่เปิดจากแถว) | `reply-draft` (แสดงคำตอบร่างที่สตรีมเพิ่มขึ้นทีละส่วนผ่าน SSE พร้อมแอตทริบิวต์ `data-ttft-ms`) |
| แก้ผล | กล่องโต้ตอบ | `override-status` (`<select>`) · `override-reason` · `override-submit` · `override-error` |
| รายงานรายวัน | `/report` | `report-date` (`<input type="date">`) · `report-row` (1 แถวต่อ 1 หน่วยงาน) · `report-export-csv` |
| สถานะระบบ | `/telemetry` | `telemetry-pending` (จำนวนรายการปกติ `QUEUED` + `PROCESSING`) · `upstream-row` (1 แถวต่อ 1 upstream) |
| ทุกหน้า | ท้ายหน้า | `build-stamp` แสดง `STUDENT_TAG` (`hw-24b-hjtve1`) · `AI_MODE` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ (และ Vast.ai instance id เมื่ออยู่ในโหมด GPU) |

**แอตทริบิวต์บังคับ:**

| องค์ประกอบ | แอตทริบิวต์ที่ต้องมีครบ |
|---|---|
| `result-row` | `data-item` (ลำดับของข้อความในชุด เริ่มที่ `1`) · `data-unit` (`U1`/`U2`) · `data-urgent` (`true`/`false`) · `data-status` · `data-original-status` · `data-seq` (เลขลำดับการหยิบครั้งแรกเริ่มที่ 1 เพิ่มทีละ 1 ทั้งระบบ ว่างเมื่อยังไม่ถูกหยิบ) · `data-attempts` (`0`–`3`) · `data-upstream` · `data-request-id` |
| `reply-draft` | `data-ttft-ms` (เวลาเป็นจำนวนเต็มมิลลิวินาที > 0 จากที่ Dispatcher ส่งคำขอถึง chunk แรก) |
| `report-row` | `data-unit` (`U1`/`U2`) · `data-ok-rate` (เช่น `60.0` หรือ `NA`) · `data-alert` (`red`/`none`) · `data-total` · `data-n-ok` · `data-n-warn` · `data-n-alert` · `data-n-invalid` · `data-n-error` |
| `upstream-row` | `data-upstream` (ค่าเดียวกับ `X-Upstream`) · `data-state` (`up`/`down`) · `data-count` (จำนวนคำตอบที่ได้จาก upstream นี้ตั้งแต่ reset) |

**พฤติกรรมบังคับเพิ่มเติม:**
- `/results` แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว **ไม่แบ่งหน้า** (รองรับอย่างน้อย 300 แถว) เรียงรายการใหม่อยู่ด้านบน
- `/report` เปิดมาเป็นวันที่ปัจจุบันตามเวลา `Asia/Bangkok`; `total = ok + warn + alert + invalid + error` (เฉพาะรายการที่ได้สถานะสุดท้ายแล้ว)
- คำขอที่ถูกปฏิเสธต้องแสดงข้อความใน `submit-error` หรือ `override-error` และ **ไม่บันทึกรายการใดในชุดนั้น**; การปฏิเสธตาม G6 ต้องตอบ HTTP `429` พร้อม header `Retry-After`
- ผู้ใช้ที่ไม่มีสิทธิ์เข้าหน้าใดต้องถูกพากลับ `/login` หรือได้รหัส `403`

### ส่วนที่ 5 · สิ่งที่ชุดทดสอบของผู้สอนตรวจ (หมวด V · 22 คะแนน · K14)

| รหัส | สิ่งที่ชุดทดสอบตรวจ | กติกา | คะแนน |
|---|---|---|---:|
| **V1** | เปิดระบบได้ · `/api/health` ตอบ 200 · ล็อกอินครบ 4 บัญชี · รหัสผิดเข้าไม่ได้ · รายการปกติได้ `OK` | — | 1 |
| **V2** | ค่าขอบ 3 จุดของหมวดเรื่องเงิน (`[[REFUND:74:120]]`, `[[REFUND:75:120]]`, `[[REFUND:76:120]]` รวมถึง `CANCEL`/`PAYMENT` ที่ `75`) | R1 | 2 |
| **V3** | ค่าขอบ 3 จุดของหมวดทั่วไป 8 หมวด (`[[ORDER:59:120]]`, `[[ORDER:60:120]]`, `[[ORDER:61:120]]`) | R2 | 2 |
| **V4** | ค่าขอบ 3 จุดของความยาวคำตอบร่าง (`[[ORDER:90:19]]`, `[[ORDER:90:20]]`, `[[ORDER:90:21]]`) | R3 | 2 |
| **V5** | ค่าขอบ 3 จุดของความยาวข้อความ (`help` L=4, `helps` L=5, `help!!` L=6) และหมวดนอก 11 หมวด (`[[BILLING:90:120]]`) | R4 | 2 |
| **V6** | รายการที่เข้าหลายเงื่อนไขได้สถานะตามลำดับความสำคัญ (`INVALID > ALERT > WARN > OK`) | G7 | 1 |
| **V7** | ขนาดชุด `30` รับ / `31` ปฏิเสธ · ความยาวข้อความ `500` รับ / `501` ปฏิเสธ · บรรทัดว่างปฏิเสธ | G1 · G2 | 1 |
| **V8** | ชุดด่วน `5` ข้อความรับ / `6` ข้อความปฏิเสธ · `data-urgent` ถูก | G3 | 1 |
| **V9** | หยุด Dispatcher → ส่งปกติ 10 + ด่วน 5 + 5 → เปิด → ตรวจ `data-seq` ไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ และด่วนทุกรายการถูกหยิบก่อนปกติรายการที่ 3 | G4 | 1 |
| **V10** | `fail2` ได้ผลปกติ `data-attempts="3"` · `poison` ได้ `ERROR` `data-attempts="3"` · รายการอื่นในชุดได้ผลครบ | G5 | 1 |
| **V11** | หยุด Dispatcher → ค้างปกติ 200 รับ · รายการที่ 201 ได้ 429 + `Retry-After: 60` · ชุดด่วนยังรับได้ | G6 | 1 |
| **V12** | การแก้ผล: สิทธิ์ · เหตุผล `9` ปฏิเสธ / `10` รับ / `11` รับ · `data-original-status` ยังคงเดิม | G8 | 1 |
| **V13** | อัตราปกติและสีแดงที่ค่าขอบ `59.9`/`60.0`/`60.1` · ไม่นับ `INVALID` · เปลี่ยนตามการแก้ผล (1) · ไฟล์ CSV คอลัมน์และตัวเลขตรง `report-row` (1) | G9 · G10 · G11 | 2 |
| **V14** | `staff2` ไม่เห็นรายการ `U1` · `admin1` ส่งงานและแก้ผลไม่ได้ · `staff1` เปิด `/telemetry` ไม่ได้ | G12 | 1 |
| **V15** | ส่ง 30 รายการ → `upstream-row` 2 แถว `data-count > 0` ทั้งคู่ และ `nginx_access.log` มี upstream 2 ที่อยู่ | — | 1 |
| **V16** | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง 20 รายการ → ได้สถานะสุดท้ายที่ไม่ใช่ `ERROR` ครบ 20 | — | 1 |
| **V17** | เปิดเว็บด้วย `BUG_MODE=1` แล้วชุดทดสอบของผู้สอนไม่ผ่านอย่างน้อย 3 กติกา (ในกลุ่ม R1–R4 และ G3–G6) | — | 1 |
| | **รวมหมวด V** | | **22** |

ผู้สอนให้ V2–V5 ข้อละ 2 คะแนนเมื่อถูกครบ 3 จุด ผิด 1 จุดได้ 1 คะแนน ผิดตั้งแต่ 2 จุดได้ 0 ส่วน V13 แบ่ง 1 คะแนนให้รายงานและ 1 คะแนนให้ CSV ข้ออื่นต้องผ่านทุกเงื่อนไขของแถวนั้น
