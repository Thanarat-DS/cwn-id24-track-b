import { NextResponse } from "next/server";
import { ensureDb, pool } from "../../../../../lib/db.js";
import { getSession } from "../../../../../lib/auth.js";
import { startDispatcher, subscribeItemStream } from "../../../../../lib/dispatcher.js";

export const runtime = "nodejs";

export async function GET(request, { params }) {
  await ensureDb();
  startDispatcher();
  const user = await getSession();
  if (!user) return NextResponse.json({ error: "กรุณาเข้าสู่ระบบ" }, { status: 401 });
  if (user.role === "admin") return NextResponse.json({ error: "ผู้ดูแลระบบดูได้เฉพาะหน้า /telemetry (G12)" }, { status: 403 });

  const { id } = await params;
  const result = await pool.query(
    `SELECT id, unit, item_name, input_text, status, answer_json, raw_json, reply, error_text, ttft_ms, attempts, upstream, request_id
     FROM items WHERE id = $1`,
    [id]
  );
  const item = result.rows[0];
  if (!item || (user.role === "staff" && item.unit !== user.unit)) {
    return NextResponse.json({ error: "ไม่พบรายการ" }, { status: 404 });
  }

  const encoder = new TextEncoder();
  let unsubscribe;
  let keepAlive;
  const body = new ReadableStream({
    start(controller) {
      const send = (event, data) => {
        try { controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`)); }
        catch { cleanup(); }
      };
      const cleanup = () => {
        clearInterval(keepAlive);
        if (unsubscribe) unsubscribe();
        try { controller.close(); } catch {}
      };
      send("snapshot", {
        item: {
          id: item.id, item_name: item.item_name, input_text: item.input_text,
          status: item.status, answer: item.answer_json, reply: item.reply, raw: item.raw_json,
          error: item.error_text, ttft_ms: item.ttft_ms, attempts: item.attempts,
          upstream: item.upstream, request_id: item.request_id,
        },
      });
      if (!["QUEUED", "PROCESSING", "PENDING"].includes(item.status)) {
        send("done", { done: true, status: item.status, reply: item.reply || "", ttft_ms: item.ttft_ms });
        cleanup();
        return;
      }
      unsubscribe = subscribeItemStream(id, (event) => queueMicrotask(() => {
        if (event.reset) send("delta", event);
        else if (event.done) { send("done", event); cleanup(); }
        else send("delta", event);
      }));
      keepAlive = setInterval(() => {
        try { controller.enqueue(encoder.encode(": keep-alive\n\n")); } catch { cleanup(); }
      }, 15_000);
      request.signal.addEventListener("abort", cleanup, { once: true });
    },
    cancel() {
      clearInterval(keepAlive);
      if (unsubscribe) unsubscribe();
    },
  });
  return new Response(body, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
