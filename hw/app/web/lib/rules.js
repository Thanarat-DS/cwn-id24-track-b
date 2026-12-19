export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_BATCH_SIZE = 30;
export const MAX_NORMAL_PENDING = 200;
export const OK_RATE_RED_THRESHOLD = 60.0; // G10: ok rate < 60.0 -> red

export function isBugMode() {
  return process.env.BUG_MODE === "1";
}

export function imageInfo(buf) {
  if (!buf || buf.length < 24) return null;
  // PNG
  if (buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47) {
    return { type: "png", width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
  }
  // JPEG
  if (buf[0] === 0xff && buf[1] === 0xd8) {
    let i = 2;
    while (i + 9 < buf.length) {
      if (buf[i] !== 0xff) {
        i++;
        continue;
      }
      const marker = buf[i + 1];
      if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) {
        i += 2;
        continue;
      }
      const len = buf.readUInt16BE(i + 2);
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        return { type: "jpeg", height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
      }
      i += 2 + len;
    }
    return { type: "jpeg", width: 0, height: 0 };
  }
  return null;
}

export function validateBatchMeta(count, urgent, bugMode = isBugMode()) {
  if (count < 1 || count > MAX_BATCH_SIZE) {
    return `ขนาดชุดต้องอยู่ระหว่าง 1–${MAX_BATCH_SIZE} รายการ (G1)`;
  }
  // G3: urgent max 5 (BUG-03 when BUG_MODE=1: allows 6)
  const urgentLimit = bugMode ? 6 : 5;
  if (urgent && count > urgentLimit) {
    return `ชุดด่วนส่งได้ไม่เกิน 5 รายการ (G3)`;
  }
  return null;
}

const CATEGORIES = new Set(["ACCOUNT","CANCEL","CONTACT","DELIVERY","FEEDBACK","INVOICE","ORDER","PAYMENT","REFUND","SHIPPING","SUBSCRIPTION"]);
const MONEY = new Set(["CANCEL", "REFUND", "PAYMENT"]); // spec: หมวดเรื่องเงิน

export function evaluateRoadCount(answer, _shortSide, bugMode = isBugMode()) {
  const cat = String(answer?.category || "");
  const conf = Number(answer?.conf_pct ?? 0);
  const rLen = Number(answer?.reply_len ?? Array.from(String(answer?.reply || "")).length);
  const L = Number(answer?.text_len ?? 0);
  // R4: L < 5 || cat not in 11 -> INVALID
  if (L < 5 || !CATEGORIES.has(cat)) return "INVALID";
  let rank = 0;
  // R1: MONEY & conf >= 75 -> ALERT (BUG-01: > 75), else WARN
  if (MONEY.has(cat)) {
    rank = Math.max(rank, (bugMode ? conf > 75 : conf >= 75) ? 2 : 1);
  } else {
    // R2: other 8 & conf < 60 -> WARN, else OK
    if (conf < 60) rank = Math.max(rank, 1);
  }
  // R3: reply_len < 20 -> at least WARN (BUG-02: <= 20)
  if (bugMode ? rLen <= 20 : rLen < 20) rank = Math.max(rank, 1);
  return ["OK", "WARN", "ALERT"][rank];
}

// Mock mode only: drop the `[[CATEGORY:conf:len]] ` prefix, which never counts toward L or the 500 limit.
export function stripMockPrefix(text) {
  return String(text || "").replace(/^\[\[[^:\]]+:\d+:\d+\]\] /, "");
}

export function unicodeLength(str) {
  return Array.from(String(str || "").trim()).length;
}

export function computeOkRate(ok, warn, alert) {
  const denom = ok + warn + alert;
  if (denom === 0) return "NA";
  // Half-up rounding to 1 decimal place
  const scaled = Math.floor((ok * 1000) / denom + 0.5);
  return (scaled / 10).toFixed(1);
}

export function isReportRed(okRateStr) {
  if (okRateStr === "NA") return false;
  // Compare as integer tenths to avoid float drift (70.0 -> 700)
  const tenths = Math.round(Number(okRateStr) * 10);
  return tenths < Math.round(OK_RATE_RED_THRESHOLD * 10);
}

export function bangkokToday() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Bangkok",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

// Which R1–R4 rules this answer triggers, for the results page. Mirrors evaluateRoadCount (without BUG_MODE).
export function explainStatus(answer) {
  const cat = String(answer?.category || "");
  const conf = Number(answer?.conf_pct ?? 0);
  const rLen = Number(answer?.reply_len ?? Array.from(String(answer?.reply || "")).length);
  const L = Number(answer?.text_len ?? 0);
  if (L < 5) return [{ rule: "R4", level: "INVALID", text: `ข้อความยาว ${L} < 5 ตัวอักษร` }];
  if (!CATEGORIES.has(cat)) return [{ rule: "R4", level: "INVALID", text: `หมวด "${cat}" ไม่อยู่ใน 11 หมวด` }];
  const out = [];
  if (MONEY.has(cat)) out.push({ rule: "R1", level: conf >= 75 ? "ALERT" : "WARN", text: `เรื่องเงิน ${cat} conf ${conf}% ${conf >= 75 ? "≥" : "<"} 75` });
  else if (conf < 60) out.push({ rule: "R2", level: "WARN", text: `conf ${conf}% < 60` });
  if (rLen < 20) out.push({ rule: "R3", level: "WARN", text: `คำตอบร่างยาว ${rLen} < 20` });
  return out;
}
