const http = require("http");

const PORT = Number(process.env.PORT || 8001);
const DELAY_MS = Number(process.env.MOCK_DELAY_MS || 200);
const UPSTREAM_NAME = process.env.UPSTREAM_NAME || `mock-ai:${PORT}`;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const fail2 = new Map();
let lastRequest = null; // read by TC-AI-1 to check what the web really sends

// Keep the prompt's taxonomy embedded here so this service is standalone in its container.
const INTENTS = {
  ACCOUNT: ["create_account", "delete_account", "edit_account", "recover_password", "registration_problems", "switch_account"],
  ORDER: ["cancel_order", "change_order", "place_order", "track_order"],
  REFUND: ["check_refund_policy", "get_refund", "track_refund"],
  CONTACT: ["contact_customer_service", "contact_human_agent"],
  INVOICE: ["check_invoice", "get_invoice"],
  PAYMENT: ["check_payment_methods", "payment_issue"],
  FEEDBACK: ["complaint", "review"],
  DELIVERY: ["delivery_options", "delivery_period"],
  SHIPPING: ["change_shipping_address", "set_up_shipping_address"],
  SUBSCRIPTION: ["newsletter_subscription"],
  CANCEL: ["check_cancellation_fee"],
};

function completionTokens(text) {
  // OpenAI counts generated tokens, not characters. This deterministic mock uses a
  // simple estimate, with at least one token for an otherwise empty completion.
  return Math.max(1, Math.ceil(Array.from(text).length / 4));
}

function sendJson(res, status, value) {
  res.writeHead(status, { "Content-Type": "application/json", "X-Upstream": UPSTREAM_NAME });
  res.end(JSON.stringify(value));
}

/** Streams fixed pieces as a finished answer. Used for badjson: HTTP 200 with JSON that is cut off. */
function sendEvents(res, pieces, model = "mock") {
  res.writeHead(200, { "Content-Type": "text/event-stream; charset=utf-8", "X-Accel-Buffering": "no", "X-Upstream": UPSTREAM_NAME });
  const base = { id: `chatcmpl-mock-${Date.now()}`, object: "chat.completion.chunk", created: Math.floor(Date.now() / 1000), model };
  pieces.forEach((content, i) => {
    const finish_reason = i === pieces.length - 1 ? "stop" : null;
    res.write(`data: ${JSON.stringify({ ...base, choices: [{ index: 0, delta: { content }, finish_reason }] })}\n\n`);
  });
  res.end("data: [DONE]\n\n");
}

http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/health") {
    res.writeHead(200, { "Content-Type": "application/json", "X-Upstream": UPSTREAM_NAME });
    return res.end(JSON.stringify({ status: "ok", upstream: UPSTREAM_NAME }));
  }
  if (req.method === "GET" && req.url === "/last-request") return sendJson(res, 200, lastRequest);
  if (req.method !== "POST" || req.url !== "/v1/chat/completions") {
    res.writeHead(404, { "X-Upstream": UPSTREAM_NAME });
    return res.end();
  }

  let body = "";
  try {
    for await (const chunk of req) body += chunk;
    const payload = JSON.parse(body || "{}");
    lastRequest = { at: Date.now(), body: payload };
    const messages = Array.isArray(payload.messages) ? payload.messages : [];
    const userMessage = [...messages].reverse().find((message) => message && message.role === "user");
    // The web wraps the message with prompt.json's user_template; the mock format starts after it.
    const text = String(userMessage?.content ?? "").replace(/^Customer message:\n/, "");

    if (/poison/i.test(text)) return sendJson(res, 500, { error: { message: "poison", type: "mock_error" } });
    // Extra words for the edges of G5: fail1 fails only the first attempt, slow59 answers it after 59 s.
    const first = Number(req.headers["x-item-attempt"] || 1) === 1;
    const slow = text.match(/slow(\d{1,2})/i);
    if (/fail1/i.test(text) && first) return sendJson(res, 500, { error: { message: "fail1", type: "mock_error" } });
    if (/fail2/i.test(text)) {
      // Two mock replicas do not share memory, so trust the Dispatcher's attempt number when present.
      const attempt = Number(req.headers["x-item-attempt"]) || (fail2.get(text) || 0) + 1;
      fail2.set(text, attempt);
      if (attempt <= 2) return sendJson(res, 500, { error: { message: "fail2", type: "mock_error" } });
    }

    if (/badjson/i.test(text)) return sendEvents(res, ['{"category":"ORDER"'], payload.model);

    const match = text.match(/^\[\[([^:\]]+):(\d+):(\d+)\]\]\s*([\s\S]*)$/);
    const category = match ? match[1].trim().toUpperCase() : "ORDER";
    const confidence = match ? Math.min(100, Math.max(0, Number(match[2]))) : 90;
    const replyLength = match ? Math.max(0, Number(match[3])) : 120;
    const reply = "x".repeat(replyLength);
    const intent = INTENTS[category]?.[0] || "unknown";
    const content = `{"category": "${category}", "intent": "${intent}", "reply": "${reply}"}`;
    const logprob = confidence === 100 ? 0 : Math.log((confidence + 0.5) / 100);
    // vLLM returns logprobs for every generated token, so cover the whole text and not only the category.
    const entry = (token, value) => ({ token, logprob: value, top_logprobs: [{ token, logprob: value }] });
    const prefixLogprobs = {
      content: [
        entry(`{"category": "`, -0.001),
        entry(category, logprob),
        entry(`", "intent": "${intent}", "reply": "`, -0.001),
      ],
    };
    const plainLogprobs = (token) => ({ content: [entry(token, -0.001)] });
    const id = `chatcmpl-mock-${Date.now()}`;
    const created = Math.floor(Date.now() / 1000);
    const model = payload.model || "mock";

    if (!payload.stream) {
      if (DELAY_MS > 0) await sleep(DELAY_MS);
      return sendJson(res, 200, {
        id, object: "chat.completion", created, model,
        choices: [{ index: 0, message: { role: "assistant", content }, finish_reason: "stop", logprobs: { content: [...prefixLogprobs.content, entry(`${reply}"}`, -0.001)] } }],
        usage: { prompt_tokens: 0, completion_tokens: completionTokens(content), total_tokens: completionTokens(content) },
      });
    }

    // The whole answer ends at the requested second: 100 ms per chunk of 10 characters comes after the wait.
    const waitMs = slow && first ? Number(slow[1]) * 1000 - Math.ceil(reply.length / 10) * 100 : DELAY_MS;
    res.writeHead(200, {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
      "X-Upstream": UPSTREAM_NAME,
    });
    const emit = (data) => res.write(`data: ${JSON.stringify(data)}\n\n`);
    if (waitMs > 0) await sleep(waitMs);
    const prefix = `{"category": "${category}", "intent": "${intent}", "reply": "`;
    emit({ id, object: "chat.completion.chunk", created, model, choices: [{ index: 0, delta: { content: prefix }, logprobs: prefixLogprobs, finish_reason: null }] });
    for (let offset = 0; offset < reply.length; offset += 10) {
      if (res.destroyed) return;
      await sleep(100);
      emit({ id, object: "chat.completion.chunk", created, model, choices: [{ index: 0, delta: { content: reply.slice(offset, offset + 10) }, logprobs: plainLogprobs(reply.slice(offset, offset + 10)), finish_reason: null }] });
    }
    const suffix = `"}`;
    emit({ id, object: "chat.completion.chunk", created, model, choices: [{ index: 0, delta: { content: suffix }, logprobs: plainLogprobs(suffix), finish_reason: "stop" }] });
    if (payload.stream_options?.include_usage) {
      const tokens = completionTokens(content);
      emit({ id, object: "chat.completion.chunk", created, model, choices: [], usage: { prompt_tokens: 0, completion_tokens: tokens, total_tokens: tokens } });
    }
    res.write("data: [DONE]\n\n");
    return res.end();
  } catch (error) {
    if (!res.headersSent) return sendJson(res, 400, { error: { message: "invalid request", type: "invalid_request_error" } });
    return res.end();
  }
}).listen(PORT, "0.0.0.0", () => console.log(`[mock-ai SupportTriage] :${PORT}`));
