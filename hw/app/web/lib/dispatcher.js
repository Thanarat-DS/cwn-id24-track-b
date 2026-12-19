import { pool, ensureDb } from "./db.js";
import { recordUpstreams } from "./upstream.js";
import { evaluateRoadCount, stripMockPrefix } from "./rules.js";
import { startDeadline } from "./deadline.js";
import prompt from "./prompt.json" with { type: "json" };

const AI_BASE_URL = (process.env.AI_BASE_URL || "http://nginx:8080").replace(/\/$/, "");
const AI_API_KEY = process.env.AI_API_KEY || "mock-dev-key";
const AI_MODEL = process.env.AI_MODEL || "trained";
const GPU_MODE = process.env.AI_MODE === "gpu";
const CONCURRENCY = 4;

// Streams are process-local because the Dispatcher and Next route run in the same web process.
function streams() {
  if (!globalThis.__supportTriageStreams) globalThis.__supportTriageStreams = new Map();
  return globalThis.__supportTriageStreams;
}

function emit(itemId, event) {
  const state = streams().get(String(itemId)) || { listeners: new Set(), snapshot: {} };
  // `reset` is a one-off signal: keeping it in the snapshot would make a late subscriber drop the reply.
  const { reset, ...kept } = event;
  state.snapshot = { ...state.snapshot, ...kept };
  streams().set(String(itemId), state);
  for (const listener of state.listeners) listener(event);
  if (event.done && !state.listeners.size) streams().delete(String(itemId));
}

export function subscribeItemStream(itemId, listener) {
  const key = String(itemId);
  const state = streams().get(key) || { listeners: new Set(), snapshot: {} };
  state.listeners.add(listener);
  streams().set(key, state);
  if (Object.keys(state.snapshot).length) listener({ ...state.snapshot, replay: true });
  return () => {
    state.listeners.delete(listener);
    if (!state.listeners.size && state.snapshot.done) streams().delete(key);
  };
}

function parseObject(text) {
  for (let i = 0; i < text.length; i++) {
    if (text[i] !== "{") continue;
    let depth = 0, inString = false, escaped = false;
    for (let j = i; j < text.length; j++) {
      const ch = text[j];
      if (inString) {
        if (escaped) escaped = false;
        else if (ch === "\\") escaped = true;
        else if (ch === '"') inString = false;
        continue;
      }
      if (ch === '"') inString = true;
      else if (ch === "{") depth++;
      else if (ch === "}" && --depth === 0) {
        try {
          const value = JSON.parse(text.slice(i, j + 1));
          if (value && typeof value === "object" && !Array.isArray(value)) return value;
        } catch {}
        break;
      }
    }
  }
  return null;
}

function partialReply(text) {
  const match = text.match(/"reply"\s*:\s*"((?:\\.|[^"\\])*)/s);
  if (!match) return "";
  let encoded = match[1];
  if (encoded.endsWith("\\")) encoded = encoded.slice(0, -1);
  try { return JSON.parse(`"${encoded}"`); } catch {
    return encoded.replace(/\\n/g, "\n").replace(/\\r/g, "\r").replace(/\\t/g, "\t").replace(/\\"/g, '"').replace(/\\\\/g, "\\");
  }
}

function categoryLogprobs(text, tokens) {
  const m = text.match(/"category"\s*:\s*"((?:\\.|[^"\\])*)"/);
  if (!m) return [];
  const start = m.index + m[0].lastIndexOf(m[1]);
  const end = start + m[1].length;
  let offset = 0;
  return (tokens || []).filter((entry) => {
    const token = String(entry.token || "");
    const next = offset + token.length;
    const selected = offset < end && next > start;
    offset = next;
    return selected;
  });
}

function answerFrom(text, tokens) {
  const obj = parseObject(text);
  if (!obj || !["category", "intent", "reply"].every((key) => typeof obj[key] === "string")) return null;
  const logs = categoryLogprobs(text, tokens);
  // No logprobs means no evidence of confidence: exp(0) would report 100%.
  const confidence = logs.length ? Math.exp(logs.reduce((sum, entry) => sum + Number(entry.logprob || 0), 0)) : 0;
  const reply = obj.reply;
  return {
    answer: {
      category: obj.category.trim().toUpperCase(),
      intent: obj.intent.trim().toLowerCase(),
      conf_pct: Math.max(0, Math.min(100, Math.floor(confidence * 100))),
      reply_len: Array.from(reply.trim()).length,
    },
    reply,
    raw: { text, logprobs: logs, completion_tokens: 0 },
  };
}

async function claimNextItem() {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const stRes = await client.query("SELECT paused, consecutive_urgent, next_seq FROM dispatcher_state WHERE id = 1 FOR UPDATE");
    const st = stRes.rows[0];
    if (!st || st.paused) { await client.query("COMMIT"); return null; }
    const normalWaitingRes = await client.query("SELECT COUNT(*)::int AS c FROM items WHERE status = 'QUEUED' AND urgent = FALSE");
    const hasNormal = normalWaitingRes.rows[0].c > 0;
    let item = null;
    let pickedUrgent = false;
    if (st.consecutive_urgent >= 4 && hasNormal) {
      const r = await client.query(`SELECT * FROM items WHERE status = 'QUEUED' AND urgent = FALSE ORDER BY created_at ASC, id ASC LIMIT 1 FOR UPDATE SKIP LOCKED`);
      item = r.rows[0] || null;
    } else {
      const ru = await client.query(`SELECT * FROM items WHERE status = 'QUEUED' AND urgent = TRUE ORDER BY created_at ASC, id ASC LIMIT 1 FOR UPDATE SKIP LOCKED`);
      if (ru.rows[0]) { item = ru.rows[0]; pickedUrgent = true; }
      else {
        const rn = await client.query(`SELECT * FROM items WHERE status = 'QUEUED' AND urgent = FALSE ORDER BY created_at ASC, id ASC LIMIT 1 FOR UPDATE SKIP LOCKED`);
        item = rn.rows[0] || null;
      }
    }
    if (!item) { await client.query("COMMIT"); return null; }
    const assignedSeq = item.seq ?? st.next_seq;
    const nextSeq = item.seq == null ? st.next_seq + 1 : st.next_seq;
    const nextConsecutive = pickedUrgent ? (hasNormal ? st.consecutive_urgent + 1 : 0) : 0;
    await client.query("UPDATE dispatcher_state SET consecutive_urgent = $1, next_seq = $2 WHERE id = 1", [nextConsecutive, nextSeq]);
    const upd = await client.query(`UPDATE items SET status = 'PROCESSING', seq = $1, updated_at = NOW() WHERE id = $2 RETURNING *`, [assignedSeq, item.id]);
    await client.query("COMMIT");
    return upd.rows[0];
  } catch (err) {
    await client.query("ROLLBACK").catch(() => {});
    console.error("[dispatcher] claimNextItem error:", err);
    return null;
  } finally { client.release(); }
}

async function processItem(item) {
  let lastError = "เว็บหยุดระหว่างส่งครั้งที่ 3";
  let lastUpstream = null;
  let lastReqId = null;
  emit(item.id, { status: "PROCESSING" });
  // An item that was interrupted by a restart keeps its count, so G5 never sends it a 4th time.
  for (let attempt = item.attempts + 1; attempt <= 3; attempt++) {
    await pool.query("UPDATE items SET attempts = $1, updated_at = NOW() WHERE id = $2", [attempt, item.id]);
    let tried = null; // X-Upstream of this attempt only
    const deadline = startDeadline();
    const startedAt = Date.now();
    try {
      const sourceText = String(item.input_text ?? "");
      const text = GPU_MODE ? sourceText : stripMockPrefix(sourceText);
      // Same template as training, evaluation and loadgen (ai/common/prompt.py).
      const userText = prompt.user_template.replace("{text}", () => sourceText);
      const resp = await fetch(`${AI_BASE_URL}/v1/chat/completions`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${AI_API_KEY}`,
          "X-Item-Attempt": String(attempt),
        },
        body: JSON.stringify({
          model: AI_MODEL,
          messages: [
            { role: "system", content: prompt.system_prompt },
            { role: "user", content: userText },
          ],
          temperature: 0,
          max_tokens: 256,
          stream: true,
          stream_options: { include_usage: true },
          logprobs: true,
          top_logprobs: 1,
        }),
        signal: deadline.signal,
      });
      tried = resp.headers.get("x-upstream");
      lastUpstream = tried || lastUpstream;
      lastReqId = resp.headers.get("x-request-id") || lastReqId;
      if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "", fullText = "", firstTextAt = null, completionTokens = 0;
      const tokenLogs = [];
      let lastDraft = "";
      async function consume(block) {
        for (const line of block.split(/\r?\n/)) {
          if (!line.startsWith("data:")) continue;
          const payload = line.slice(5).trim();
          if (!payload || payload === "[DONE]") continue;
          const chunk = JSON.parse(payload);
          if (chunk.usage?.completion_tokens != null) completionTokens = chunk.usage.completion_tokens;
          const choice = chunk.choices?.[0];
          const delta = choice?.delta?.content;
          if (typeof delta === "string" && delta.length) {
            if (firstTextAt == null) firstTextAt = Date.now();
            fullText += delta;
            const draft = partialReply(fullText);
            if (draft.length > lastDraft.length) {
              lastDraft = draft;
              emit(item.id, { delta: draft.slice((emit.lastLength?.[item.id] || 0)), reply: draft, ttft_ms: Math.max(1, firstTextAt - startedAt) });
              emit.lastLength ||= {};
              emit.lastLength[item.id] = draft.length;
            }
          }
          const entries = choice?.logprobs?.content || [];
          for (const entry of entries) if (entry && typeof entry.token === "string") tokenLogs.push({ token: entry.token, logprob: Number(entry.logprob) });
        }
      }
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split(/\r?\n\r?\n/);
        buffer = blocks.pop() || "";
        for (const block of blocks) await consume(block);
      }
      buffer += decoder.decode();
      if (buffer.trim()) await consume(buffer);
      deadline.clear();
      const result = answerFrom(fullText, tokenLogs);
      if (!result || firstTextAt == null) throw new Error("invalid or incomplete streamed JSON");
      result.raw.completion_tokens = completionTokens || tokenLogs.length;
      const ttftMs = Math.max(1, firstTextAt - startedAt);
      const textLen = Array.from(text.trim()).length;
      const finalStatus = evaluateRoadCount({ ...result.answer, text_len: textLen }, 640);
      await recordUpstreams(tried, true);
      await pool.query(`UPDATE items SET status = $1, original_status = $1, upstream = $2, request_id = $3, raw_json = $4, answer_json = $5, reply = $6, ttft_ms = $7, error_text = NULL, updated_at = NOW() WHERE id = $8`, [finalStatus, lastUpstream, lastReqId, JSON.stringify(result.raw), JSON.stringify(result.answer), result.reply, ttftMs, item.id]);
      emit.lastLength ||= {}; delete emit.lastLength[item.id];
      emit(item.id, { done: true, status: finalStatus, reply: result.reply, ttft_ms: ttftMs });
      return;
    } catch (err) {
      deadline.clear();
      lastError = err.name === "AbortError" ? "timeout 60s" : String(err.message || err);
      emit.lastLength ||= {}; delete emit.lastLength[item.id];
      if (attempt < 3) emit(item.id, { reset: true, delta: "", reply: "", ttft_ms: null });
      await recordUpstreams(tried, false);
    }
  }
  await pool.query(`UPDATE items SET status = 'ERROR', original_status = 'ERROR', upstream = $1, request_id = $2, error_text = $3, answer_json = NULL, raw_json = NULL, reply = NULL, updated_at = NOW() WHERE id = $4`, [lastUpstream, lastReqId, lastError, item.id]);
  emit.lastLength ||= {}; delete emit.lastLength[item.id];
  emit(item.id, { done: true, status: "ERROR", reply: "", ttft_ms: null });
}

export function startDispatcher() {
  if (globalThis.__rcDispatcherStarted) return;
  globalThis.__rcDispatcherStarted = true;
  let active = 0;
  let recovery = null;
  async function tick() {
    try {
      await ensureDb();
      // Before the first claim, every PROCESSING item was left behind by the previous process.
      // Ticks can overlap, so they all wait for the same single update.
      recovery ??= pool
        .query("UPDATE items SET status = 'QUEUED', updated_at = NOW() WHERE status = 'PROCESSING'")
        .catch((err) => { recovery = null; throw err; });
      await recovery;
      while (active < CONCURRENCY) {
        const item = await claimNextItem();
        if (!item) break;
        active++;
        processItem(item).finally(() => { active--; });
      }
    } catch (err) { console.error("[dispatcher] tick error:", err); }
  }
  setInterval(tick, 100);
}
