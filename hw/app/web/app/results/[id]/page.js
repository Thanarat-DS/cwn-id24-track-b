"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "../../../components/AppShell.js";

export default function ResultDetailPage({ params }) {
  const [item, setItem] = useState(null);
  const [reply, setReply] = useState("");
  const [ttft, setTtft] = useState("");
  const [status, setStatus] = useState("กำลังเชื่อมต่อ…");
  const [refused, setRefused] = useState(false);

  useEffect(() => {
    let source;
    let cancelled = false;
    Promise.resolve(params).then(({ id }) => {
      if (cancelled) return;
      source = new EventSource(`/api/items/${encodeURIComponent(id)}/stream`);
      source.addEventListener("snapshot", (event) => {
        const data = JSON.parse(event.data);
        const next = data.item;
        setItem(next);
        setReply(next.reply || "");
        setTtft(next.ttft_ms ?? "");
        setStatus(next.status);
      });
      source.addEventListener("delta", (event) => {
        const data = JSON.parse(event.data);
        if (data.status) setStatus(data.status);
        if (data.reset) { setReply(""); setTtft(""); return; }
        if (typeof data.reply === "string") setReply(data.reply);
        if (Number.isInteger(data.ttft_ms)) setTtft(data.ttft_ms);
      });
      source.addEventListener("done", (event) => {
        const data = JSON.parse(event.data);
        if (typeof data.reply === "string") setReply(data.reply);
        setTtft(data.ttft_ms ?? "");
        setStatus(data.status || "เสร็จแล้ว");
        source.close();
      });
      source.onerror = () => {
        // The browser retries by itself when the web restarts. CLOSED means the server refused this item.
        if (source.readyState === EventSource.CLOSED) { setRefused(true); setStatus("เปิดรายการนี้ไม่ได้ อาจไม่มีรายการนี้หรือเป็นของทีมอื่น"); }
      };
    }).catch(() => setStatus("ไม่พบรายการ"));
    return () => { cancelled = true; source?.close(); };
  }, [params]);

  return (
    <AppShell requiredRoles={["staff", "reviewer"]} narrow>
      <p><Link href="/results">← กลับไปหน้าผลลัพธ์</Link></p>
      <section className="card" style={{ padding: 24 }}>
        <h1 style={{ marginTop: 0 }}>รายละเอียดรายการ {item ? `#${item.item_name}` : ""}</h1>
        <p>สถานะ: <strong>{status}</strong></p>
        <h2 style={{ fontSize: 16 }}>ข้อความลูกค้า</h2>
        <div style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", background: "var(--bg)", borderRadius: 8, padding: 12 }}>
          {item?.input_text || (refused ? "—" : "กำลังโหลด…")}
        </div>
        <h2 style={{ fontSize: 16, marginTop: 24 }}>คำตอบร่าง</h2>
        <div
          data-testid="reply-draft"
          data-ttft-ms={ttft === "" ? "" : String(ttft)}
          style={{ minHeight: 52, whiteSpace: "pre-wrap", overflowWrap: "anywhere", background: "var(--bg)", borderRadius: 8, padding: 12 }}
        >{reply || (status === "PROCESSING" ? "กำลังร่างคำตอบ…" : "—")}</div>
        {item?.answer && <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", marginTop: 20 }}>{JSON.stringify(item.answer, null, 2)}</pre>}
        {item?.error && <p role="alert">{item.error}</p>}
      </section>
    </AppShell>
  );
}
