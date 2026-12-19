/** Test Cases of SupportTriage (problem 05 · track B). The same list generates TEST-PLAN.md and TEST-REPORT.md. */
import fs from "node:fs";
import { tc, api, reset, pause, compose, terminal, shell, showText, expect, equal, until, sleep, tid, BASE, FINAL } from "./lib.mjs";

const APP = new URL("../../app/", import.meta.url).pathname;
const sql = (q) => compose(["exec", "-T", "db", "psql", "-U", "postgres", "-d", "hw", "-At", "-c", `"${q}"`]).trim().split("\n");
const HERE = new URL(".", import.meta.url).pathname;
const OK = "[[ORDER:90:120]] ", WARN = "[[ORDER:59:120]] ";
const pad = (n) => String(n).padStart(2, "0");
const lines = (text, n, from = 1) => Array.from({ length: n }, (_, i) => `${text} #${pad(i + from)}`);

async function pick(s, texts, urgent = false) {
  await s.open("/submit");
  await s.page.fill(tid("submit-text"), texts.join("\n"));
  if (urgent) await s.page.check(tid("submit-urgent"));
  await sleep(300);
}
/** Presses send and returns the API answer; on success the page has moved to /results. */
async function press(s) {
  const [res] = await Promise.all([s.page.waitForResponse("**/api/batches"), s.page.click(tid("submit-send"))]);
  if (res.status() === 201) await s.page.waitForURL("**/results");
  return res;
}
async function send(s, texts, urgent = false) {
  await pick(s, texts, urgent);
  const res = await press(s);
  equal(res.status(), 201, "HTTP");
}
const sendApi = (client, texts, urgent = false) => client.json("/api/batches", { texts, urgent });
const settled = (client, n, timeout = 90_000) => until(async () => {
  const items = await client.items();
  return items.length >= n && items.every((x) => FINAL.includes(x.status)) ? items : null;
}, `${n} รายการได้สถานะสุดท้าย`, timeout, 250);
const table = (s) => s.page.getByRole("button", { name: "ตาราง" }).click();
const byText = (items, part) => items.find((x) => x.input_text.includes(part));

// ───────────── ระบบและการเข้าสู่ระบบ
tc("TC-SYS-1", "Health check และ build-stamp ทุกหน้า", {
  refs: ["FR-14", "FR-15", "NFR-06", "NFR-08"], pre: "เปิดโหมดจำลองด้วย .env.example",
  steps: "เรียก /api/health · เปิดทุกหน้ารวมหน้ารายละเอียดด้วยบัญชีที่มีสิทธิ์ · อ่าน build-stamp",
  expected: "health ตอบ ok · ทุกหน้ามีป้ายเครื่อง mode=mock commit และเวลา UTC",
}, async (s) => {
  const h = await fetch(`${BASE}/api/health`);
  equal([h.status, (await h.json()).status], [200, "ok"], "health");
  await reset(); const c = await api("staff1"); await sendApi(c, [`${OK}stamp`]); const id = (await settled(c, 1))[0].id;
  for (const [user, page] of [["staff1", "/login"], ["staff1", "/submit"], ["staff1", "/results"], ["staff1", `/results/${id}`], ["reviewer1", "/report"], ["admin1", "/telemetry"]]) {
    await s.as(user);
    await s.open(page);
    await until(async () => {
      const t = await s.page.locator(tid("build-stamp")).innerText();
      const at = t.match(/UTC (\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d)/);
      return /tag=hw-24b-hjtve1/.test(t) && /mode=mock/.test(t) && /commit=\S+/.test(t) && at && Math.abs(Date.parse(`${at[1]}T${at[2]}Z`) - Date.now()) < 10_000;
    }, `build-stamp ของ ${page}`, 8000);
    await sleep(500);
  }
});

tc("TC-SYS-2", "งานเก่าที่ค้างอยู่ตอนล้างข้อมูลไม่เขียนทับรายการใหม่", {
  refs: ["FR-04", "FR-15"], pre: "มีงานกำลังประมวลผล", steps: "ส่ง 20 ข้อความ · ล้างข้อมูลทันที · หยุด Dispatcher · ส่งใหม่ 4 ข้อความ · รอ 4 วินาที",
  expected: "ทั้ง 4 รายการยังเป็น QUEUED และ seq ว่าง",
}, async (s) => {
  await reset(); const c = await api("staff1");
  await sendApi(c, lines("[[REFUND:90:120]] old refund", 20)); await sleep(150);
  await reset(); await pause(true);
  await s.as("staff1"); await send(s, lines(`${OK}new message`, 4)); await sleep(4000);
  equal((await c.items()).map((x) => [x.status, x.seq]), Array(4).fill(["QUEUED", null]), "สถานะและ seq");
  await pause(false); await settled(c, 4); await sleep(700);
});

tc("TC-AUTH-1", "ล็อกอินได้ครบ 4 บัญชี", {
  refs: ["FR-01", "G12"], pre: "อยู่หน้า /login", steps: "กรอกชื่อและรหัสผ่านของ staff1 staff2 reviewer1 admin1 ทีละบัญชี",
  expected: "staff ไป /submit · reviewer1 ไป /results · admin1 ไป /telemetry",
}, async (s) => {
  for (const [user, dest] of [["staff1", "/submit"], ["staff2", "/submit"], ["reviewer1", "/results"], ["admin1", "/telemetry"]]) {
    await s.loginForm(user, "Hw-test-pass");
    await s.page.waitForURL(`**${dest}`);
    await sleep(500);
    await s.context.clearCookies();
  }
});

tc("TC-AUTH-2", "รหัสผ่านผิดเข้าไม่ได้", {
  refs: ["FR-01", "NFR-07"], pre: "อยู่หน้า /login", steps: "กรอก staff1 กับรหัสผ่านผิด แล้วกดเข้าสู่ระบบ",
  expected: "แสดง login-error · ยังอยู่หน้า /login",
}, async (s) => {
  await s.loginForm("staff1", "Wrong-Pass");
  const text = await s.errorText("login-error");
  expect(s.page.url().endsWith("/login"), `ไปหน้า ${s.page.url()}`);
  return `login-error: ${text}`;
});

tc("TC-SEC-1", "Test API ต้องมีกุญแจ และ cookie เป็น HttpOnly", {
  refs: ["FR-15", "NFR-07"], pre: "ENABLE_TEST_API=1", steps: "เรียก /api/test/reset แบบไม่มี header และแบบกุญแจผิด · ดู cookie หลังล็อกอิน",
  expected: "ไม่มีกุญแจหรือกุญแจผิดถูกปฏิเสธ · cookie มี HttpOnly และ SameSite=Lax",
}, async (s) => {
  const codes = [];
  for (const headers of [{}, { "X-Test-Key": "wrong" }]) codes.push((await fetch(`${BASE}/api/test/reset`, { method: "POST", headers })).status);
  expect(codes.every((c) => c === 401 || c === 403), `ได้ HTTP ${codes}`);
  await s.loginForm("staff1", "Hw-test-pass");
  await s.page.waitForURL("**/submit");
  const c = (await s.context.cookies())[0];
  equal([c.httpOnly, c.sameSite], [true, "Lax"], "cookie");
  return `HTTP ${codes.join(" และ ")} · HttpOnly SameSite=Lax`;
});

// ───────────── G1–G3 การส่งชุด
tc("TC-G1-1", "ชุดว่างถูกปฏิเสธ", {
  refs: ["FR-03", "G1"], pre: "ล้างข้อมูล · staff1", steps: "เปิด /submit โดยไม่พิมพ์ข้อความ · ส่งชุด 0 ข้อความตรงไปที่ API",
  expected: "ปุ่มส่งกดไม่ได้ · API ตอบ 400 · ไม่มีรายการเพิ่ม",
}, async (s) => {
  await reset(); await s.as("staff1"); await s.open("/submit");
  expect(await s.page.locator(tid("submit-send")).isDisabled(), "ปุ่มส่งกดได้ทั้งที่ไม่มีข้อความ");
  const c = await api("staff1");
  equal((await sendApi(c, [])).status, 400, "HTTP");
  equal((await c.items()).length, 0, "จำนวนรายการ");
});

tc("TC-G1-2", "ชุด 30 ข้อความรับ และเสร็จใน 60 วินาที", {
  refs: ["FR-03", "FR-04", "G1", "NFR-06"], pre: "ล้างข้อมูล · staff1", steps: "ส่ง 30 ข้อความผ่านหน้า /submit แล้วจับเวลาจนครบ",
  expected: "รับครบ 30 รายการ · ทุกรายการเป็น OK ภายใน 60 วินาที",
}, async (s) => {
  await reset(); await s.as("staff1");
  await send(s, lines(`${OK}order message`, 30));
  const t0 = Date.now();
  const items = await settled(await api("staff1"), 30);
  const sec = (Date.now() - t0) / 1000;
  equal([items.length, items.every((x) => x.status === "OK")], [30, true], "ผล");
  expect(sec <= 60, `ใช้ ${sec} วินาที`);
  await sleep(1200);
  return `30 รายการ OK ใน ${sec.toFixed(1)} วินาที`;
});

/** Sends a batch that must be refused as a whole and returns the message on the page. */
async function refused(s, texts, urgent = false) {
  await reset(); await s.as("staff1"); await pick(s, texts, urgent);
  const res = await press(s);
  equal((await (await api("staff1")).items()).length, 0, "จำนวนรายการที่บันทึก");
  equal(res.status(), 400, "HTTP");
  const text = await s.errorText("submit-error");
  await s.page.locator(tid("submit-error")).scrollIntoViewIfNeeded();
  return `HTTP 400 · ${text}`;
}
tc("TC-G1-4", "ชุด 1 · 2 · 29 ข้อความรับ", {
  refs: ["FR-03", "G1"], pre: "ล้างข้อมูล · staff1", steps: "ส่งชุด 1 · 2 · 29 ข้อความ ทีละชุดผ่านหน้า /submit", expected: "รับทุกชุด · จำนวนรายการรวม 1 · 3 · 32",
}, async (s) => {
  await reset(); await s.as("staff1"); const c = await api("staff1"), got = [];
  for (const n of [1, 2, 29]) { await send(s, lines(`${OK}batch of ${n}`, n)); got.push((await c.items()).length); await sleep(400); }
  equal(got, [1, 3, 32], "จำนวนรายการรวม"); await settled(c, 32);
});
tc("TC-G1-3", "ชุด 31 ข้อความถูกปฏิเสธทั้งชุด", {
  refs: ["FR-03", "G1"], pre: "ล้างข้อมูล · staff1", steps: "วาง 31 บรรทัดแล้วกดส่ง", expected: "แสดง submit-error · ไม่บันทึกรายการใด",
}, (s) => refused(s, lines(`${OK}order message`, 31)));

tc("TC-G2-1", "ข้อความ 499 และ 500 ตัวอักษรรับ ไม่นับส่วนนำจำลอง", {
  refs: ["FR-03", "G2"], pre: "ล้างข้อมูล · staff1", steps: "ส่ง 3 บรรทัด: a×499 · a×500 · ส่วนนำจำลองตามด้วย a×500", expected: "รับทั้ง 3 รายการ และได้ OK",
}, async (s) => {
  await reset(); await s.as("staff1");
  await send(s, ["a".repeat(499), "a".repeat(500), OK + "a".repeat(500)]);
  const items = await settled(await api("staff1"), 3);
  equal(items.map((x) => x.status), ["OK", "OK", "OK"], "สถานะ"); await sleep(900);
});
tc("TC-G2-2", "ข้อความ 501 ตัวอักษร ปฏิเสธทั้งชุด", {
  refs: ["FR-03", "G2"], pre: "ล้างข้อมูล · staff1", steps: "ส่งข้อความปกติ 1 บรรทัดปนกับ a×501", expected: "แสดง submit-error · บรรทัดปกติก็ไม่ถูกบันทึก",
}, (s) => refused(s, [`${OK}where is it`, "a".repeat(501)]));
tc("TC-G2-3", "บรรทัดว่างหรือมีแต่ช่องว่าง ปฏิเสธทั้งชุด", {
  refs: ["FR-03", "G2"], pre: "ล้างข้อมูล · staff1", steps: "วาง 3 บรรทัดในหน้า /submit โดยบรรทัดที่ 2 มีแต่ช่องว่าง แล้วกดส่ง · ทำซ้ำโดยบรรทัดที่ 2 ว่างเปล่า", expected: "แสดง submit-error ทั้ง 2 ครั้ง · ไม่บันทึกรายการใด",
}, async (s) => {
  await refused(s, [`${OK}first message`, "   ", `${OK}third message`]); await sleep(700);
  return refused(s, [`${OK}first message`, "", `${OK}third message`]);
});
tc("TC-G2-4", "นับความยาวเป็นตัวอักษร Unicode", {
  refs: ["FR-03", "G2"], pre: "ล้างข้อมูล · staff1", steps: "ส่งอีโมจิ 500 ตัว (1,000 หน่วย UTF-16)", expected: "รับ และได้ OK",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, ["📦".repeat(500)]);
  equal((await s.finalRow("1")).status, "OK", "สถานะ"); await sleep(700);
});
tc("TC-G2-5", "ข้อความ 1 และ 2 ตัวอักษรรับเข้าระบบ", {
  refs: ["FR-03", "G2", "R4"], pre: "ล้างข้อมูล · staff1", steps: "ส่ง 2 บรรทัดในชุดเดียว: a · ab", expected: "รับทั้ง 2 รายการ · สถานะ INVALID เพราะ L < 5 (R4) ไม่ใช่ถูกปฏิเสธ",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, ["a", "ab"]);
  const items = await settled(await api("staff1"), 2);
  equal(items.map((x) => [x.input_text, x.status]).sort(), [["a", "INVALID"], ["ab", "INVALID"]], "รายการ"); await sleep(900);
});
for (const [id, n, ok] of [["TC-G3-1", 4, true], ["TC-G3-2", 5, true], ["TC-G3-3", 6, false]]) {
  tc(id, `ชุดด่วน ${n} ข้อความ${ok ? "รับ" : "ถูกปฏิเสธทั้งชุด"}`, {
    refs: ["FR-03", "G3"], pre: "ล้างข้อมูล · staff1", steps: `วาง ${n} บรรทัด ติ๊กด่วน แล้วส่ง`,
    expected: ok ? `${n} แถวมี data-urgent=true และได้ OK` : "แสดง submit-error · ไม่บันทึกรายการใด",
  }, async (s) => {
    if (!ok) return refused(s, lines(`${OK}urgent chat`, n), true);
    await reset(); await s.as("staff1");
    await send(s, lines(`${OK}urgent chat`, n), true);
    await settled(await api("staff1"), n);
    await until(async () => (await s.page.locator(`${tid("result-row")}[data-urgent="true"][data-status="OK"]`).count()) === n, `${n} แถวด่วน OK`);
  });
}

// ───────────── G4–G6 คิว
tc("TC-G4-1", "คิวด่วน 4 ต่อปกติ 1", {
  refs: ["FR-04", "G4"], pre: "หยุด Dispatcher", steps: "ส่งปกติ 10 · ด่วน 5 · ด่วน 5 · เปิด Dispatcher · อ่าน data-seq",
  expected: "ลำดับ UUUUN UUUUN UU แล้วปกติ 8 รายการ ตามเวลาที่รับ",
}, async (s) => {
  await reset(); await pause(true);
  const c = await api("staff1");
  for (const [texts, urgent] of [[lines(`${OK}n`, 10), false], [lines(`${OK}u`, 5), true], [lines(`${OK}u`, 5, 6), true]]) {
    equal((await sendApi(c, texts, urgent)).status, 201, "HTTP");
  }
  await s.as("staff1"); await s.open("/results"); await table(s); await sleep(800);
  await pause(false);
  const items = (await settled(c, 20)).sort((a, b) => a.seq - b.seq);
  equal(items.map((x) => x.seq), Array.from({ length: 20 }, (_, i) => i + 1), "seq");
  const order = items.map((x) => x.input_text.replace(OK, "").replace(" #", ""));
  const seg = (p, a, b) => Array.from({ length: b - a + 1 }, (_, i) => `${p}${pad(a + i)}`);
  equal(order, [...seg("u", 1, 4), ...seg("n", 1, 1), ...seg("u", 5, 8), ...seg("n", 2, 2), ...seg("u", 9, 10), ...seg("n", 3, 10)], "ลำดับ");
  await sleep(1200);
  return order.join(" ");
});
tc("TC-G4-2", "ไม่มีงานปกติรอ ด่วนติดกันเกิน 4 ได้", {
  refs: ["FR-04", "G4"], pre: "หยุด Dispatcher", steps: "ส่งด่วน 5 + 1 โดยไม่มีงานปกติ แล้วเปิด Dispatcher", expected: "ทั้ง 6 รายการได้ seq 1–6 และ OK",
}, async (s) => {
  await reset(); await pause(true);
  const c = await api("staff1");
  await sendApi(c, lines(`${OK}u`, 5), true); await sendApi(c, lines(`${OK}u`, 1, 6), true);
  await s.as("staff1"); await s.open("/results"); await table(s); await sleep(600);
  await pause(false);
  const items = await settled(c, 6);
  equal([items.map((x) => x.seq).sort(), items.map((x) => x.status)], [[1, 2, 3, 4, 5, 6], Array(6).fill("OK")], "seq และสถานะ"); await sleep(1000);
});
tc("TC-G4-3", "ด่วน 3 และ 4 รายการติดกันขณะมีงานปกติรอ", {
  refs: ["FR-04", "G4"], pre: "หยุด Dispatcher", steps: "ส่งปกติ 2 แล้วด่วน 3 · เปิด Dispatcher · อ่านลำดับ · ล้างข้อมูลแล้วทำซ้ำด้วยด่วน 4",
  expected: "ด่วน 3: UUUNN · ด่วน 4: UUUUNN คือหลังด่วน 3 รายการยังหยิบด่วนรายการที่ 4 ได้",
}, async (s) => {
  await s.as("staff1"); const c = await api("staff1"), got = [];
  for (const n of [3, 4]) {
    await reset(); await pause(true);
    equal((await sendApi(c, lines(`${OK}n`, 2))).status, 201, "HTTP ปกติ"); equal((await sendApi(c, lines(`${OK}u`, n), true)).status, 201, "HTTP ด่วน");
    await s.open("/results"); await table(s); await sleep(600); await pause(false);
    got.push((await settled(c, n + 2)).sort((a, b) => a.seq - b.seq).map((x) => (x.urgent ? "U" : "N")).join("")); await sleep(900);
  }
  equal(got, ["UUUNN", "UUUUNN"], "ลำดับ");
});
tc("TC-G5-1", "ล้ม 2 ครั้งแล้วสำเร็จในครั้งที่ 3", {
  refs: ["FR-07", "G5"], pre: "ล้างข้อมูล · staff1", steps: "ส่งข้อความที่มีคำว่า fail2 พร้อมข้อความปกติ",
  expected: "fail2 ได้ OK data-attempts=3 · ข้อความปกติได้ OK data-attempts=1",
}, async (s) => {
  await reset(); await s.as("staff1");
  await send(s, [`${OK}please fail2 retry me`, `${OK}normal item good`]);
  const f = await s.finalRow("1"), o = await s.finalRow("2");
  equal([f.status, f.attempts, o.status, o.attempts], ["OK", "3", "OK", "1"], "ผล"); await sleep(600);
});
tc("TC-G5-2", "ล้มครบ 3 ครั้งเป็น ERROR และไม่กระทบรายการอื่น", {
  refs: ["FR-07", "G5"], pre: "ล้างข้อมูล · staff1", steps: "ส่งข้อความที่มีคำว่า poison พร้อมข้อความปกติ 2 บรรทัด · รออีก 2 วินาที",
  expected: "poison ได้ ERROR data-attempts=3 ไม่มีครั้งที่ 4 · อีก 2 รายการได้ OK",
}, async (s) => {
  await reset(); await s.as("staff1");
  await send(s, [`${OK}please poison fail all`, `${OK}good one`, `${OK}good two`]);
  await s.finalRow("1"); await sleep(2000);
  const p = await s.finalRow("1");
  equal([p.status, p.attempts], ["ERROR", "3"], "poison");
  for (const n of ["2", "3"]) equal((await s.finalRow(n)).status, "OK", `รายการ ${n}`);
});
tc("TC-G5-3", "ส่งรายการที่ ERROR ใหม่ได้", {
  refs: ["FR-07", "G5"], pre: "มีรายการ ERROR 1 รายการ", steps: "ส่งข้อความเดิมอีกครั้ง", expected: "รับเป็นรายการใหม่ แถวเดิมยังอยู่",
}, async (s) => {
  await reset(); await s.as("staff1");
  const c = await api("staff1"), t = [`${OK}please poison fail all`];
  await sendApi(c, t); await settled(c, 1); await send(s, t);
  const items = await settled(c, 2);
  equal([items.length, new Set(items.map((x) => x.id)).size], [2, 2], "จำนวนรายการ"); await sleep(1200);
});
tc("TC-G5-4", "ล้ม 1 ครั้งแล้วสำเร็จในครั้งที่ 2", {
  refs: ["FR-07", "G5"], pre: "ล้างข้อมูล · staff1", steps: "ส่งข้อความที่มีคำว่า fail1", expected: "OK · data-attempts=2",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, [`${OK}please fail1 retry me`]);
  const d = await s.finalRow("1"); equal([d.status, d.attempts], ["OK", "2"], "ผล"); await sleep(900);
});
tc("TC-G5-5", "คำตอบที่ 59 วินาทีรับ ที่ 61 วินาทีหมดเวลาและลองใหม่", {
  refs: ["FR-07", "G5"], pre: "ล้างข้อมูล · mock หน่วงเฉพาะครั้งแรก", steps: "ส่งข้อความ slow59 และ slow61 ในชุดเดียว (คำตอบร่าง 20 ตัวอักษร)",
  expected: "slow59 ได้ OK data-attempts=1 · slow61 ได้ OK data-attempts=2",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, ["[[ORDER:90:20]] slow59 please", "[[ORDER:90:20]] slow61 please"]);
  const a = await s.finalRow("1", 90_000), b = await s.finalRow("2", 90_000);
  equal([a.status, a.attempts, b.status, b.attempts], ["OK", "1", "OK", "2"], "ผล"); await sleep(1500);
});
tc("TC-G5-6", "เส้นเวลา 60 วินาทีพอดียังรับ", {
  refs: ["FR-07", "G5"], pre: "นาฬิกาจำลองของ node:test", steps: "รัน deadline.test.mjs กับฟังก์ชันจับเวลาที่ Dispatcher ใช้จริง แล้วเดินนาฬิกาไปที่ 59 · 60 · 61 วินาที",
  expected: "59 และ 60 วินาทียังไม่ตัด · 61 วินาทีตัดการเชื่อมต่อ",
}, async (s) => {
  const out = await terminal(s, `node --test --test-reporter=spec ${HERE}../deadline.test.mjs; grep -n startDeadline web/lib/dispatcher.js`, APP);
  expect(/pass 3\b/.test(out) && /fail 0\b/.test(out) && /startDeadline\(\)/.test(out), `ผลไม่ครบ: ${out.slice(-200)}`);
});
tc("TC-AI-1", "คำขอที่ส่งให้โมเดลครบตามข้อกำหนด", {
  refs: ["FR-05"], pre: "ล้างข้อมูล · mock เก็บคำขอล่าสุดไว้", steps: "ส่ง [[REFUND:75:120]] refund please · อ่านคำขอที่ mock ได้รับ · เทียบ conf_pct ที่เว็บคำนวณจาก logprob",
  expected: "stream=true · temperature=0 · max_tokens=256 · logprobs=true · top_logprobs=1 · system prompt มี 11 หมวดและ 27 เจตนา · conf_pct=75",
}, async (s) => {
  await reset(); const c = await api("staff1"); await sendApi(c, ["[[REFUND:75:120]] refund please"]);
  const [item] = await settled(c, 1);
  const seen = [0, 1].map((i) => { try { return JSON.parse(compose(["exec", "-T", `mock-ai-${i}`, "node", "-e", `"fetch('http://127.0.0.1:'+process.env.PORT+'/last-request').then(r=>r.text()).then(console.log)"`])); } catch { return null; } }).filter(Boolean).sort((a, b) => b.at - a.at)[0];
  expect(seen, "mock ไม่มีคำขอที่เก็บไว้");
  const { categories, intents } = JSON.parse(fs.readFileSync(`${APP}web/lib/prompt.json`, "utf8"));
  const { messages, ...params } = seen.body;
  await showText(s, JSON.stringify({ ...params, system_prompt_chars: messages[0].content.length, user: messages[1].content, conf_pct: item.answer_json.conf_pct }, null, 2)); await sleep(1500);
  equal([params.stream, params.temperature, params.max_tokens, params.logprobs, params.top_logprobs], [true, 0, 256, true, 1], "พารามิเตอร์");
  expect(/refund please$/.test(messages[1].content), "ข้อความของผู้ใช้ไม่ตรง");
  equal([categories, Object.values(intents).flat()].map((list) => list.filter((x) => messages[0].content.includes(x)).length), [11, 27], "ชื่อหมวดและเจตนาใน system prompt");
  equal(item.answer_json.conf_pct, 75, "conf_pct");
});
tc("TC-ERR-1", "โมเดลตอบ JSON เสียครบ 3 ครั้งเป็น ERROR", {
  refs: ["FR-05", "FR-07", "G5"], pre: "ล้างข้อมูล · staff1", steps: "ส่งข้อความที่มีคำว่า badjson", expected: "ERROR · data-attempts=3 · answer ว่าง",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, ["badjson please check my order"]);
  const d = await s.finalRow("1");
  equal([d.status, d.attempts, (await (await api("staff1")).items())[0].answer_json], ["ERROR", "3", null], "ผล"); await sleep(700);
});
async function fillQueue(total) {
  await reset(); await pause(true);
  const c = [await api("staff1"), await api("staff2")];
  for (let done = 0, i = 0; done < total; i++) {
    const n = Math.min(30, total - done);
    const r = await sendApi(c[i % 2], lines(`${OK}queued`, n));
    if (r.status !== 201) throw new Error(`เติมคิวไม่สำเร็จ HTTP ${r.status}`);
    done += n;
  }
}
tc("TC-G6-1", "คิวปกติค้าง 199 แล้วส่งอีก 1 รับเป็น 200", {
  refs: ["FR-04", "FR-13", "G6"], pre: "หยุด Dispatcher · คิวปกติค้าง 199 จากทั้ง 2 ทีม", setup: () => fillQueue(199),
  steps: "เติมคิวจนครบ 199 · staff1 ส่ง 1 ข้อความ · admin1 เปิด /telemetry", expected: "P+n = 199 รับ · P+n = 200 รับ · telemetry-pending = 200",
}, async (s) => {
  equal((await (await api("admin1")).get("/api/telemetry")).json.pending, 199, "คิวค้างหลังรับจนครบ 199");
  await s.as("staff1"); await send(s, [`${OK}last one`]);
  await s.as("admin1"); await s.open("/telemetry");
  await until(async () => (await s.page.locator(tid("telemetry-pending")).innerText()).trim() === "200", "telemetry-pending = 200", 8000);
  await sleep(800);
});
tc("TC-G6-2", "รายการที่ 201 ได้ 429 พร้อม Retry-After 60", {
  refs: ["FR-03", "G6"], pre: "หยุด Dispatcher · คิวปกติค้าง 200", setup: () => fillQueue(200),
  steps: "staff1 ส่ง 1 ข้อความผ่านหน้า /submit", expected: "HTTP 429 · Retry-After: 60 · แสดง submit-error · คิวยัง 200",
}, async (s) => {
  await s.as("staff1"); await pick(s, [`${OK}number 201`]);
  const res = await press(s);
  equal([res.status(), res.headers()["retry-after"]], [429, "60"], "คำตอบ");
  const text = await s.errorText("submit-error");
  equal((await (await api("admin1")).get("/api/telemetry")).json.pending, 200, "คิวค้าง");
  return `429 · Retry-After 60 · ${text}`;
});
tc("TC-G6-3", "Retry-After เพิ่มตามจำนวนที่เกิน", {
  refs: ["FR-03", "G6"], pre: "หยุด Dispatcher · คิวปกติค้าง 200", setup: () => fillQueue(200),
  steps: "ส่งชุด 1 · 7 · 8 · 9 · 16 · 17 ข้อความ", expected: "Retry-After 60 · 60 · 60 · 120 · 120 · 180",
}, async (s) => {
  const c = await api("staff1"), got = [];
  for (const n of [1, 7, 8, 9, 16]) {
    const r = await sendApi(c, lines(`${OK}more`, n));
    equal(r.status, 429, `ชุด ${n}`); got.push(r.retryAfter);
  }
  await s.as("staff1"); await pick(s, lines(`${OK}more`, 17));
  got.push((await press(s)).headers()["retry-after"]);
  await s.errorText("submit-error");
  equal(got, ["60", "60", "60", "120", "120", "180"], "Retry-After");
  return `Retry-After ${got.join(" · ")}`;
});
tc("TC-G6-4", "คิวปกติเต็มแล้วชุดด่วนยังรับ", {
  refs: ["FR-03", "G6", "G3"], pre: "หยุด Dispatcher · คิวปกติค้าง 200", setup: () => fillQueue(200),
  steps: "staff1 ส่งชุดด่วน 5 ข้อความ แล้วเปิด Dispatcher", expected: "รับ 5 รายการ · ถูกหยิบก่อน (seq ≤ 6)",
}, async (s) => {
  await s.as("staff1"); await send(s, lines(`${OK}vip`, 5), true); await pause(false);
  const c = await api("staff1");
  const vip = await until(async () => {
    const v = (await c.items()).filter((x) => x.input_text.includes("vip"));
    return v.length === 5 && v.every((x) => FINAL.includes(x.status)) && v;
  }, "ชุดด่วนเสร็จ");
  expect(vip.every((x) => x.status === "OK" && x.urgent && x.seq <= 6), `seq ${vip.map((x) => x.seq)}`);
  await sleep(1000);
});
tc("TC-G6-5", "หลายคนส่งพร้อมกันแล้วคิวไม่เกิน 200", {
  refs: ["FR-04", "G6"], pre: "หยุด Dispatcher · คิวปกติค้าง 190", setup: () => fillQueue(190),
  steps: "staff1 และ staff2 ส่งชุด 10 ข้อความพร้อมกัน 8 คำขอ · admin1 เปิด /telemetry", expected: "รับ 1 ชุด · 429 อีก 7 ชุด · telemetry-pending = 200",
}, async (s) => {
  const c = [await api("staff1"), await api("staff2")];
  const codes = (await Promise.all(Array.from({ length: 8 }, (_, i) => sendApi(c[i % 2], lines(`${OK}together ${i}`, 10))))).map((x) => x.status);
  equal([codes.filter((x) => x === 201).length, codes.filter((x) => x === 429).length], [1, 7], "จำนวนที่รับและที่ได้ 429");
  await s.as("admin1"); await s.open("/telemetry");
  await until(async () => (await s.page.locator(tid("telemetry-pending")).innerText()).trim() === "200", "telemetry-pending = 200", 8000);
  await sleep(800);
});
tc("TC-OUT-1", "รายการใหม่ใน Outbox เริ่มที่ QUEUED", {
  refs: ["FR-04"], pre: "หยุด Dispatcher", steps: "ส่ง 2 ข้อความ · ดูแถว · เปิด Dispatcher", expected: "QUEUED attempts=0 seq ว่าง · หลังเปิดได้ OK และ seq 1–2",
}, async (s) => {
  await reset(); await pause(true); await s.as("staff1");
  await send(s, lines(`${OK}outbox`, 2));
  await s.row("1").waitFor();
  const d = await s.attrs(s.row("1"));
  equal([d.status, d.attempts, d.seq, d.unit], ["QUEUED", "0", "", "U1"], "ก่อนหยิบ");
  await sleep(700); await pause(false);
  equal([await s.finalRow("1"), await s.finalRow("2")].map((x) => x.seq).sort(), ["1", "2"], "seq");
});
tc("TC-OUT-2", "รีสตาร์ตเว็บกลางทางแล้วไม่มีงานหายหรือค้าง", {
  refs: ["FR-04", "FR-07", "G5"], pre: "ล้างข้อมูล",
  steps: "ส่ง 20 ข้อความ · รีสตาร์ต container ของเว็บขณะมีงาน PROCESSING · เปิด /results", expected: "ครบ 20 รายการเป็น OK · data-attempts ไม่เกิน 3",
}, async (s) => {
  await reset(); const c = await api("staff1");
  await sendApi(c, lines(`${OK}restart`, 20));
  await until(async () => (await c.items()).some((x) => x.status === "PROCESSING"), "มีงาน PROCESSING", 5000, 50);
  compose(["restart", "-t", "1", "web"]);
  await until(() => fetch(`${BASE}/api/health`).then((r) => r.ok, () => false), "เว็บกลับมา", 60_000);
  await s.as("staff1"); await s.open("/results");
  const items = await settled(c, 20);
  equal([items.length, items.every((x) => x.status === "OK" && x.attempts <= 3)], [20, true], "ผล");
  await sleep(1000);
});

// ───────────── R1–R4 · G7 ตามตารางค่าขอบของโจทย์
const R = [
  ["TC-R1-1", ["R1"], "[[REFUND:74:120]] refund please", "WARN", "เรื่องเงิน ความมั่นใจ 74"],
  ["TC-R1-2", ["R1"], "[[REFUND:75:120]] refund please", "ALERT", "เรื่องเงิน ความมั่นใจ 75"],
  ["TC-R1-3", ["R1"], "[[REFUND:76:120]] refund please", "ALERT", "เรื่องเงิน ความมั่นใจ 76"],
  ["TC-R1-4", ["R1"], "[[CANCEL:75:120]] check cancel fee", "ALERT", "หมวด CANCEL ความมั่นใจ 75"],
  ["TC-R1-5", ["R1"], "[[PAYMENT:75:120]] payment failed", "ALERT", "หมวด PAYMENT ความมั่นใจ 75"],
  ["TC-R2-1", ["R2"], "[[ORDER:59:120]] where is it", "WARN", "หมวดอื่น ความมั่นใจ 59"],
  ["TC-R2-2", ["R2"], "[[ORDER:60:120]] where is it", "OK", "หมวดอื่น ความมั่นใจ 60"],
  ["TC-R2-3", ["R2"], "[[ORDER:61:120]] where is it", "OK", "หมวดอื่น ความมั่นใจ 61"],
  ["TC-R3-1", ["R3"], "[[ORDER:90:19]] where is it", "WARN", "คำตอบร่าง 19 ตัวอักษร"],
  ["TC-R3-2", ["R3"], "[[ORDER:90:20]] where is it", "OK", "คำตอบร่าง 20 ตัวอักษร"],
  ["TC-R3-3", ["R3"], "[[ORDER:90:21]] where is it", "OK", "คำตอบร่าง 21 ตัวอักษร"],
  ["TC-R4-1", ["R4"], "help", "INVALID", "ข้อความ 4 ตัวอักษร"],
  ["TC-R4-2", ["R4"], "helps", "OK", "ข้อความ 5 ตัวอักษร"],
  ["TC-R4-3", ["R4"], "help!!", "OK", "ข้อความ 6 ตัวอักษร"],
  ["TC-R4-4", ["R4"], "[[BILLING:90:120]] refund please", "INVALID", "หมวดนอก 11 หมวด"],
  ["TC-PRI-1", ["G7", "R1", "R3"], "[[PAYMENT:90:10]] card declined", "ALERT", "เข้า R1 และ R3"],
  ["TC-PRI-2", ["G7", "R4", "R1"], "[[REFUND:90:120]] hi", "INVALID", "เข้า R4 และ R1"],
  ["TC-PRI-3", ["G7", "R4", "R3"], "[[BILLING:90:10]] refund please", "INVALID", "หมวดนอกรายการและคำตอบสั้น"],
  ["TC-PRI-4", ["G7", "R1", "R3"], "[[REFUND:74:19]] refund please", "WARN", "เรื่องเงินไม่มั่นใจและคำตอบสั้น"],
  ["TC-MOCK-1", ["FR-15"], "where is my package please", "OK", "ไม่มีส่วนนำ ใช้ ORDER 90 120"],
];
for (const [id, refs, text, expected, note] of R) {
  tc(id, `${note} → ${expected}`, {
    refs: ["FR-08", ...refs], pre: "staff1", steps: `ส่ง "${text}" ผ่านหน้า /submit`, expected,
  }, async (s) => {
    await reset(); await s.as("staff1"); await send(s, [text]);
    equal((await s.finalRow("1")).status, expected, "สถานะ");
    const item = (await (await api("staff1")).items())[0], a = item.answer_json;
    const m = text.match(/^\[\[(\w+):(\d+):(\d+)\]\]/) || [0, "ORDER", "90", "120"];
    equal([a.category, a.conf_pct, a.reply_len], [m[1], Number(m[2]), Number(m[3])], "คำตอบที่แปลงได้");
    await sleep(900);
    return `${expected} · ${a.category} ${a.conf_pct}% · คำตอบ ${a.reply_len} ตัวอักษร`;
  });
}

// ───────────── สตรีมคำตอบร่าง
tc("TC-SSE-1", "คำตอบร่างยาวขึ้นระหว่างสตรีม", {
  refs: ["FR-05", "FR-06", "FR-09"], pre: "หยุด Dispatcher · staff1", steps: "ส่ง [[ORDER:90:120]] where is it · เปิดหน้ารายละเอียด · เปิด Dispatcher · อ่าน reply-draft ทุก 40 มิลลิวินาที",
  expected: "ข้อความยาวขึ้น ≥ 3 ครั้งระหว่างสถานะ PROCESSING · data-ttft-ms > 0 · จบที่ OK · ไม่มีข้อความแจ้งข้อผิดพลาด",
}, async (s) => {
  await reset(); await pause(true); await s.as("staff1");
  await send(s, [`${OK}where is it`]);
  const c = await api("staff1"), id = (await c.items())[0].id;
  await s.open(`/results/${id}`); await s.page.locator(tid("reply-draft")).waitFor(); await sleep(700);
  await s.page.evaluate(() => {
    const el = document.querySelector('[data-testid="reply-draft"]'), st = document.querySelector("main strong");
    window.seen = [];
    window.timer = setInterval(() => {
      const n = (el.innerText.match(/x+/) || [""])[0].length, last = window.seen.at(-1);
      if (!last || last.n !== n || last.status !== st.innerText) window.seen.push({ n, status: st.innerText });
    }, 40);
  });
  await pause(false);
  await until(() => s.page.evaluate(() => document.querySelector("main strong").innerText === "OK"), "สถานะ OK บนหน้ารายละเอียด", 20_000);
  const seen = await s.page.evaluate(() => (clearInterval(window.timer), window.seen));
  const before = [...new Set(seen.filter((x) => x.status === "PROCESSING" && x.n > 0).map((x) => x.n))];
  equal(seen.filter((x) => x.status === "QUEUED" && x.n > 0), [], "คำตอบที่แสดงตอนสถานะยังเป็น QUEUED");
  equal(await s.page.locator("main [role=alert]").allInnerTexts(), [], "ข้อความแจ้งข้อผิดพลาด");
  expect(before.length >= 3 && before.every((n, i) => !i || n > before[i - 1]), `ความยาวก่อนสถานะสุดท้าย ${before}`);
  const ttft = Number((await s.attrs(s.page.locator(tid("reply-draft"))))["ttft-ms"]);
  expect(Number.isInteger(ttft) && ttft > 0, `data-ttft-ms = ${ttft}`);
  await sleep(1200);
  return `ความยาว ${before.join(" → ")} ก่อนสถานะสุดท้าย · TTFT ${ttft} ms`;
});
tc("TC-SSE-2", "เปิดสตรีมของทีมอื่นไม่ได้", {
  refs: ["FR-02", "FR-06", "G12"], pre: "U1 มี 1 รายการ", steps: "staff2 เปิดหน้ารายละเอียดและ API สตรีมของรายการนั้น · เทียบกับ reviewer1",
  expected: "staff2 ได้ 403 หรือ 404 และไม่เห็นข้อความ · reviewer1 เห็น",
}, async (s) => {
  await reset(); const c = await api("staff1");
  await sendApi(c, [`${OK}secret of unit one`]); const id = (await settled(c, 1))[0].id;
  const code = (await (await api("staff2")).get(`/api/items/${id}/stream`)).status;
  expect(code === 403 || code === 404, `ได้ HTTP ${code}`);
  await s.as("staff2"); await s.page.goto(`${BASE}/results/${id}`); await sleep(1500);
  expect(!(await s.page.locator("body").innerText()).includes("secret of unit one"), "staff2 เห็นข้อความของ U1");
  await s.as("reviewer1"); await s.page.goto(`${BASE}/results/${id}`);
  await s.page.getByText("secret of unit one").first().waitFor(); await sleep(800);
  return `staff2 ได้ HTTP ${code}`;
});

// ───────────── G8 การแก้ผล
async function warnItem() {
  await reset();
  const c = await api("staff1");
  await sendApi(c, [`${WARN}where is it`]); await settled(c, 1);
}
async function override(s, status, reason) {
  await s.row("1").locator(tid("override-open")).click();
  await s.page.selectOption(tid("override-status"), status);
  await s.page.fill(tid("override-reason"), reason);
  await sleep(500);
  await s.page.click(tid("override-submit"));
}
tc("TC-G8-1", "เหตุผล 9 ตัวอักษรถูกปฏิเสธ", {
  refs: ["FR-10", "G8"], pre: "มีรายการ WARN 1 รายการ · reviewer1", steps: "แก้เป็น OK ด้วยเหตุผล 123456789", expected: "แสดง override-error · สถานะยังเป็น WARN",
}, async (s) => {
  await warnItem(); await s.as("reviewer1"); await s.open("/results");
  await override(s, "OK", " 123456789 ");
  const text = await s.errorText("override-error");
  equal((await (await api("reviewer1")).items())[0].status, "WARN", "สถานะ");
  return text;
});
for (const [id, n, reason] of [["TC-G8-2", 10, " 1234567890 "], ["TC-G8-3", 11, "ตรวจสอบแล้ว"]]) {
  tc(id, `เหตุผล ${n} ตัวอักษรรับ และเก็บสถานะเดิม`, {
    refs: ["FR-10", "G8"], pre: "มีรายการ WARN 1 รายการ · reviewer1",
    steps: `แก้เป็น OK ด้วยเหตุผล ${n} ตัวอักษร${n === 10 ? " ที่มีช่องว่างหัวท้าย" : " ภาษาไทย"}`, expected: "data-status=OK · data-original-status=WARN",
  }, async (s) => {
    equal([...reason.trim()].length, n, "ความยาวเหตุผลในข้อมูลทดสอบ");
    await warnItem(); await s.as("reviewer1"); await s.open("/results");
    await override(s, "OK", reason);
    await until(async () => (await s.attrs(s.row("1"))).status === "OK", "สถานะเป็น OK", 8000);
    const d = await s.attrs(s.row("1"));
    equal([d.status, d["original-status"]], ["OK", "WARN"], "ผล"); await sleep(800);
  });
}
tc("TC-G8-4", "เจ้าหน้าที่และผู้ดูแลระบบแก้ผลไม่ได้", {
  refs: ["FR-02", "FR-10", "G8", "G12"], pre: "มีรายการ WARN 1 รายการ", steps: "staff1 เปิด /results · staff1 และ admin1 เรียก API แก้ผลตรง",
  expected: "ไม่มีปุ่ม override-open · API ตอบ 403 ทั้งคู่",
}, async (s) => {
  await warnItem(); await s.as("staff1"); await s.open("/results"); await s.row("1").waitFor();
  equal(await s.page.locator(tid("override-open")).count(), 0, "จำนวนปุ่มแก้ผล");
  const id = (await (await api("staff1")).items())[0].id, codes = [];
  for (const u of ["staff1", "admin1"]) codes.push((await (await api(u)).json(`/api/results/${id}/override`, { status: "OK", reason: "1234567890" })).status);
  equal(codes, [403, 403], "HTTP"); await sleep(700);
});
tc("TC-G8-5", "แก้ผลของรายการที่ยังไม่เสร็จไม่ได้", {
  refs: ["FR-10", "G8"], pre: "หยุด Dispatcher · มีรายการ QUEUED 1 รายการ", steps: "reviewer1 เรียก API แก้ผลเป็น ALERT · เปิด Dispatcher · ดู /results",
  expected: "API ตอบ 409 · รายการได้ OK จากโมเดล และ data-original-status=OK",
}, async (s) => {
  await reset(); await pause(true); await sendApi(await api("staff1"), [`${OK}waiting`]);
  const c = await api("reviewer1"), id = (await c.items())[0].id;
  equal((await c.json(`/api/results/${id}/override`, { status: "ALERT", reason: "ทดลองแก้ก่อนมีผล" })).status, 409, "HTTP");
  await s.as("reviewer1"); await s.open("/results"); await sleep(700); await pause(false);
  const d = await s.finalRow("1");
  equal([d.status, d["original-status"]], ["OK", "OK"], "สถานะ"); await sleep(700);
});
tc("TC-AUD-1", "แก้ผล 2 ครั้ง เก็บประวัติครบและสถานะเดิมไม่เปลี่ยน", {
  refs: ["FR-10", "G8"], pre: "มีรายการ WARN 1 รายการ · reviewer1", steps: "แก้เป็น OK แล้วแก้เป็น ALERT · อ่านตาราง overrides",
  expected: "original WARN · ประวัติ 2 แถวมีผู้แก้ เวลา และเหตุผล",
}, async (s) => {
  await warnItem(); await s.as("reviewer1"); await s.open("/results");
  for (const st of ["OK", "ALERT"]) {
    await override(s, st, `ตรวจซ้ำครั้งที่ ${st}`);
    await until(async () => (await s.attrs(s.row("1"))).status === st, `สถานะเป็น ${st}`, 8000);
  }
  equal((await s.attrs(s.row("1")))["original-status"], "WARN", "สถานะเดิม");
  const out = sql("SELECT old_status, new_status, overridden_by, created_at IS NOT NULL, length(reason) >= 10 FROM overrides ORDER BY id");
  equal(out, ["WARN|OK|reviewer1|t|t", "OK|ALERT|reviewer1|t|t"], "ประวัติ");
});

// ───────────── G9–G11 รายงาน
const reportRow = async (s, unit = "U1") => s.attrs(s.page.locator(`${tid("report-row")}[data-unit="${unit}"]`));
async function openReport(s, total) {
  await s.open("/report"); await s.page.locator(`${tid("report-row")}[data-unit="U1"][data-total="${total}"]`).waitFor();
  return reportRow(s);
}
async function prepare(list, user = "staff1") {
  await reset();
  const c = await api(user), texts = list.flatMap(([t, n]) => lines(t, n));
  for (let i = 0; i < texts.length; i += 30) {
    await until(async () => (await sendApi(c, texts.slice(i, i + 30))).status === 201, "ส่งชุดเตรียมข้อมูล", 60_000, 1000);
  }
  return settled(c, texts.length, 300_000);
}
const POISON = `${OK}poison`, INVALID = "[[BILLING:90:120]] other";
tc("TC-G9-1", "อัตราปกติไม่นับ INVALID/ERROR และเปลี่ยนตามการแก้ผล", {
  refs: ["FR-11", "G9", "G10"], pre: "5 OK · 5 WARN · 1 INVALID · 1 ERROR", setup: () => prepare([[`${OK}ok`, 5], [`${WARN}warn`, 5], [INVALID, 1], [POISON, 1]]),
  steps: "เปิด /report · แก้ WARN 1 รายการเป็น OK · เปิด /report อีกครั้ง", expected: "50.0 แดง → 60.0 ไม่แดง · total 12 ทั้งสองครั้ง",
}, async (s) => {
  await s.as("reviewer1"); const a = await openReport(s, 12);
  equal([a["ok-rate"], a.alert, a.total, a["n-invalid"], a["n-error"]], ["50.0", "red", "12", "1", "1"], "ก่อนแก้"); await sleep(900);
  const c = await api("reviewer1"), w = (await c.items()).find((x) => x.status === "WARN");
  equal((await c.json(`/api/results/${w.id}/override`, { status: "OK", reason: "อ่านข้อความแล้วตอบได้" })).status, 200, "แก้ผล");
  await s.open("/report"); await s.page.locator(`${tid("report-row")}[data-ok-rate="60.0"]`).waitFor();
  const b = await reportRow(s);
  equal([b["ok-rate"], b.alert, b.total], ["60.0", "none", "12"], "หลังแก้"); await sleep(900);
});
tc("TC-G9-2", "ตัวหารเป็น 0 แสดง NA", {
  refs: ["FR-11", "G9", "G10"], pre: "1 INVALID · 1 ERROR", setup: () => prepare([[INVALID, 1], [POISON, 1]]), steps: "reviewer1 เปิด /report", expected: "data-ok-rate=NA · ไม่แดง · total 2",
}, async (s) => {
  await s.as("reviewer1"); const a = await openReport(s, 2);
  equal([a["ok-rate"], a.alert, a.total], ["NA", "none", "2"], "รายงาน"); await sleep(900);
});
tc("TC-G9-4", "ปัดครึ่งขึ้นที่ค่าขอบ 0.04 · 0.05 · 0.06%", {
  refs: ["FR-11", "G9"], pre: "10,000 รายการของ U1 ใส่ตรงในฐานข้อมูล · OK 4 รายการ ที่เหลือ WARN",
  setup: async () => {
    await reset();
    sql(`INSERT INTO items (batch_id, item_name, unit, status, original_status, submitted_by) SELECT 'tenk', g::text, 'U1', s, s, 'staff1' FROM (SELECT g, CASE WHEN g <= 4 THEN 'OK' ELSE 'WARN' END AS s FROM generate_series(1, 10000) g) q`);
  },
  steps: "เปิด /report · เพิ่ม OK ทีละ 1 รายการ 2 ครั้ง", expected: "0.0 · 0.1 · 0.1 ทั้งหมดเป็นสีแดง",
}, async (s) => {
  const got = [];
  await s.as("reviewer1");
  for (const ok of [4, 5, 6]) {
    if (ok > 4) sql(`UPDATE items SET status = 'OK' WHERE batch_id = 'tenk' AND item_name = '${ok}'`);
    await s.open("/report"); await s.page.locator(`${tid("report-row")}[data-total="10000"][data-n-ok="${ok}"]`).waitFor();
    const r = await reportRow(s); got.push(`${r["ok-rate"]}/${r.alert}`); await sleep(900);
  }
  await reset();
  equal(got, ["0.0/red", "0.1/red", "0.1/red"], "อัตราและสี");
  return got.join(" · ");
});
for (const [id, ok, warn, rate, alert] of [["TC-G10-1", 100, 67, "59.9", "red"], ["TC-G10-2", 3, 2, "60.0", "none"], ["TC-G10-3", 104, 69, "60.1", "none"]]) {
  tc(id, `อัตรา ${rate} ${alert === "red" ? "เป็นสีแดง" : "ไม่เป็นสีแดง"}`, {
    refs: ["FR-11", "G9", "G10"], pre: `${ok} OK · ${warn} WARN`, setup: () => prepare([[`${OK}ok`, ok], [`${WARN}warn`, warn]]),
    steps: "reviewer1 เปิด /report", expected: `data-ok-rate=${rate} · data-alert=${alert}`,
  }, async (s) => {
    await s.as("reviewer1"); const a = await openReport(s, ok + warn);
    equal([a["ok-rate"], a.alert], [rate, alert], "รายงาน"); await sleep(1000);
  });
}
tc("TC-G11-1", "ไฟล์ CSV ตรงคอลัมน์และตรงกับหน้ารายงาน", {
  refs: ["FR-12", "G11"], pre: "U1 มี 3 OK · 1 WARN · 1 ALERT · 1 INVALID · 1 ERROR และ U2 มี 2 OK",
  setup: async () => {
    await prepare([[`${OK}ok`, 3], [`${WARN}warn`, 1], ["[[REFUND:90:120]] refund", 1], [INVALID, 1], [POISON, 1]]);
    const c = await api("staff2"); await sendApi(c, lines(`${OK}chat`, 2)); await settled(c, 2);
  },
  steps: "กดดาวน์โหลด CSV แล้วเทียบกับ report-row", expected: "9 คอลัมน์ตามลำดับ · ตัวเลขตรงทุกช่อง ทั้ง 2 ทีม",
}, async (s) => {
  await s.as("reviewer1"); await openReport(s, 7);
  const [dl] = await Promise.all([s.page.waitForEvent("download"), s.page.click(tid("report-export-csv"))]);
  const csv = fs.readFileSync(await dl.path(), "utf8").trim().split(/\r?\n/);
  equal(csv[0], "date,unit,total,ok,warn,alert,invalid,error,ok_rate", "หัวตาราง");
  const date = await s.page.inputValue(tid("report-date"));
  equal(dl.suggestedFilename(), `supporttriage-report-${date}.csv`, "ชื่อไฟล์");
  for (const unit of ["U1", "U2"]) {
    const r = await reportRow(s, unit);
    equal(csv.find((l) => l.split(",")[1] === unit), [date, unit, r.total, r["n-ok"], r["n-warn"], r["n-alert"], r["n-invalid"], r["n-error"], r["ok-rate"]].join(","), unit);
  }
  await sleep(700);
  return csv.slice(1).join(" · ");
});

// ───────────── G12 สิทธิ์
tc("TC-G12-1", "แต่ละทีมเห็นเฉพาะรายการของตัวเอง", {
  refs: ["FR-02", "FR-09", "G12"], pre: "U1 และ U2 มีทีมละ 1 รายการ", steps: "staff1 staff2 reviewer1 เปิด /results ตามลำดับ", expected: "staff1 เห็น U1 · staff2 เห็น U2 · reviewer1 เห็นทั้งคู่",
}, async (s) => {
  await reset();
  for (const u of ["staff1", "staff2"]) { const c = await api(u); await sendApi(c, [`${OK}from ${u}`]); await settled(c, 1); }
  for (const [user, units] of [["staff1", ["U1"]], ["staff2", ["U2"]], ["reviewer1", ["U1", "U2"]]]) {
    await s.as(user); await s.open("/results"); await s.page.locator(tid("result-row")).first().waitFor();
    equal(await s.page.locator(tid("result-row")).evaluateAll((els) => els.map((e) => e.dataset.unit).sort()), units, user); await sleep(800);
  }
});
const blocked = async (s, user, p) => {
  if (user) await s.as(user); else await s.context.clearCookies();
  const res = await s.page.goto(BASE + p);
  if (res.status() === 403) return;
  await until(() => s.page.url() !== BASE + p, `${user || "ผู้ไม่ล็อกอิน"} ถูกพาออกจาก ${p}`, 8000);
  expect(/\/login$/.test(s.page.url()), `${user} เปิด ${p} แล้วไปที่ ${s.page.url()}`);
  await sleep(350);
};
tc("TC-G12-2", "admin1 ส่งงาน ดูผล และดูรายงานไม่ได้", {
  refs: ["FR-02", "G12"], pre: "admin1", steps: "เปิด /submit /results /report · เรียก API ส่งงานและรายงาน", expected: "ถูกพาไป /login หรือ 403 · API ตอบ 403",
}, async (s) => {
  for (const p of ["/submit", "/results", "/report"]) await blocked(s, "admin1", p);
  const c = await api("admin1");
  equal([(await sendApi(c, [`${OK}x message`])).status, (await c.get("/api/report")).status, (await c.get("/api/report/csv")).status, (await c.get("/api/results")).status], [403, 403, 403, 403], "API");
});
tc("TC-G12-3", "staff และ reviewer เข้าหน้าที่ไม่มีสิทธิ์ไม่ได้", {
  refs: ["FR-02", "FR-13", "G12"], pre: "staff1 และ reviewer1", steps: "staff1 เปิด /telemetry /report · reviewer1 เปิด /telemetry /submit · เรียก API ตรง", expected: "ถูกพาไป /login หรือ 403 · API ตอบ 403",
}, async (s) => {
  for (const [u, p] of [["staff1", "/telemetry"], ["staff1", "/report"], ["reviewer1", "/telemetry"], ["reviewer1", "/submit"]]) await blocked(s, u, p);
  const a = await api("staff1"), b = await api("reviewer1");
  equal([(await a.get("/api/telemetry")).status, (await a.get("/api/report")).status, (await b.get("/api/telemetry")).status, (await sendApi(b, [`${OK}x message`])).status], [403, 403, 403, 403], "API");
});
tc("TC-G12-4", "ไม่ล็อกอินเข้าหน้าใดไม่ได้", {
  refs: ["FR-01", "FR-02", "G12"], pre: "ไม่มี cookie", steps: "เปิด /submit /results /report /telemetry · เรียก API", expected: "ถูกพาไป /login · API ตอบ 401",
}, async (s) => {
  for (const p of ["/submit", "/results", "/report", "/telemetry"]) await blocked(s, null, p);
  equal(await Promise.all(["/api/results", "/api/report", "/api/telemetry"].map(async (p) => (await fetch(BASE + p)).status)), [401, 401, 401], "API");
});

// ───────────── หน้าผล upstream และล็อก
tc("TC-UI-1", "แสดง 300 รายการในหน้าเดียว ใหม่อยู่บน", {
  refs: ["FR-09"], pre: "มี 300 รายการ", setup: () => prepare([[`${OK}many`, 299], [`${OK}newest`, 1]]), steps: "staff1 เปิด /results แล้วเลื่อนจนสุด", expected: "result-row 300 แถว · แถวแรกเป็นรายการล่าสุด",
}, async (s) => {
  await s.as("staff1"); await s.open("/results"); await table(s);
  await until(async () => (await s.page.locator(tid("result-row")).count()) === 300, "300 แถว", 10_000);
  const top = byText(await (await api("staff1")).items(), "newest");
  equal((await s.attrs(s.page.locator(tid("result-row")).first())).seq, String(top.seq), "seq ของแถวแรก");
  for (let i = 0; i < 6; i++) { await s.page.mouse.wheel(0, 3000); await sleep(250); }
});
const logPath = () => process.env.NGINX_LOG || `${APP}logs/nginx_access.log`;
/** [address, answers, state] of every row on /telemetry, sorted by address. */
const upstreamRows = async (s) => (await s.page.locator(tid("upstream-row")).evaluateAll((els) => els.map((e) => [e.dataset.upstream, Number(e.dataset.count), e.dataset.state]))).sort();
tc("TC-LB-1", "งานกระจายไปทั้ง 2 upstream", {
  refs: ["FR-13", "FR-15", "NFR-08"], pre: "ล้างข้อมูล", steps: "staff1 ส่ง 30 ข้อความ · admin1 เปิด /telemetry · อ่าน nginx_access.log", expected: "upstream-row 2 แถว data-count > 0 สถานะ up · ที่อยู่ตรงกับในล็อก",
}, async (s) => {
  await reset();
  const from = fs.statSync(logPath()).size, c = await api("staff1");
  await sendApi(c, lines(`${OK}balance`, 30));
  await s.as("admin1"); await s.open("/telemetry"); await settled(c, 30); await sleep(1500);
  const rows = await upstreamRows(s);
  equal([rows.length, rows.every(([, n, st]) => n > 0 && st === "up")], [2, true], `upstream-row ${JSON.stringify(rows)}`);
  equal(rows.map(([a]) => a), [...new Set(fs.readFileSync(logPath(), "utf8").slice(from).trim().split("\n").map((l) => l.split("|")[2]))].sort(), "data-upstream เทียบกับที่อยู่ในล็อก");
  return `${rows.map(([, n]) => n).join(" + ")} คำตอบ`;
});
tc("TC-LOG-1", "request_id และ upstream ตรงกับล็อก NGINX", {
  refs: ["FR-09", "NFR-08"], pre: "ล้างข้อมูล · staff1", steps: "ส่ง 1 ข้อความ · นำ data-request-id ไปค้นใน nginx_access.log", expected: "พบ 1 บรรทัด สถานะ 200 · upstream ตรง · ลงท้ายด้วยป้าย hw-24b-hjtve1",
}, async (s) => {
  await reset(); await s.as("staff1"); await send(s, [`${OK}trace me`]);
  const d = await s.finalRow("1");
  const hit = await until(() => { const l = fs.readFileSync(logPath(), "utf8").split("\n").filter((x) => x.startsWith(d["request-id"] + "|")); return l.length && l; }, "บรรทัดในล็อก", 5000);
  equal(hit.length, 1, "จำนวนบรรทัด");
  const f = hit[0].split("|");
  equal(d.upstream, f[2], "data-upstream เทียบกับล็อก");
  equal([f[5], f[f.length - 1]], ["200", "hw-24b-hjtve1"], "สถานะและป้าย"); await sleep(900);
  return `request_id ${d["request-id"].slice(0, 12)}… → ${f[2]}`;
});
tc("TC-FO-1", "หยุด mock-ai-1 แล้วงานไม่ ERROR", {
  refs: ["FR-07", "FR-13", "NFR-04"], pre: "mock-ai-1 ถูกหยุดแล้ว 10 วินาที", setup: async () => { await reset(); compose(["stop", "mock-ai-1"]); await sleep(10_000); },
  steps: "staff1 ส่ง 20 ข้อความ · admin1 ดู /telemetry", expected: "ครบ 20 รายการเป็น OK · /telemetry มี 2 แถว: mock-ai-1 เป็น down อีกแถวเป็น up",
}, async (s) => {
  try {
    const c = await api("staff1");
    await s.as("staff1"); await send(s, lines(`${OK}failover`, 20));
    equal((await settled(c, 20)).filter((x) => x.status === "OK").length, 20, "จำนวน OK");
    await sleep(700); await s.as("admin1"); await s.open("/telemetry"); await sleep(1500);
    const rows = await upstreamRows(s), gone = rows.filter(([a]) => a.endsWith(":8002")), left = rows.filter(([a]) => !a.endsWith(":8002"));
    equal([gone, left].map((r) => r.map(([, n, st]) => [n, st])), [[[0, "down"]], [[20, "up"]]], `แถวใน /telemetry ${JSON.stringify(rows)}`);
    return `OK 20 รายการ · ${gone[0][0]} down · ${left[0][0]} up ${left[0][1]} คำตอบ`;
  } finally {
    compose(["start", "mock-ai-1"]); await sleep(3000);
  }
});
/** Address of each mock as Docker's DNS gives it now. */
const mockIps = () => compose(["exec", "-T", "nginx", "getent", "hosts", "mock-ai-0", "mock-ai-1"]).trim().split("\n").map((l) => l.trim().split(/\s+/)[0]);
let ips = [];
tc("TC-FO-2", "mock ทั้ง 2 ตัวเปิดใหม่แล้ว IP สลับกัน งานยังเดินต่อ", {
  refs: ["FR-07", "FR-13", "NFR-04"], pre: "หยุด mock ทั้ง 2 ตัว แล้วเปิดสลับลำดับเพื่อให้ได้ IP สลับกัน",
  setup: async () => {
    await reset(); ips = [mockIps()];
    for (const order of [["mock-ai-1", "mock-ai-0"], ["mock-ai-0", "mock-ai-1"]]) {
      compose(["stop", "-t", "1", "mock-ai-0", "mock-ai-1"]); for (const m of order) compose(["start", m]);
      ips[1] = mockIps(); if (ips[1][0] !== ips[0][0]) break;
    }
    await sleep(4000);
  },
  steps: "staff1 ส่ง 10 ข้อความ", expected: "IP ของ mock เปลี่ยนจริง · ครบ 10 รายการเป็น OK ไม่มี ERROR",
}, async (s) => {
  expect(ips[1][0] !== ips[0][0], `IP ไม่เปลี่ยน: ${ips[0]} → ${ips[1]}`);
  const c = await api("staff1"); await s.as("staff1"); await send(s, lines(`${OK}new address`, 10));
  equal((await settled(c, 10)).filter((x) => x.status === "OK").length, 10, "จำนวน OK"); await sleep(900);
  return `mock-ai-0 ${ips[0][0]} → ${ips[1][0]} · OK 10 รายการ`;
});

// ───────────── โหมดบั๊ก · ฝั่งเทรนและ Serving
const BUG_CMD = 'node run.mjs --out /tmp/e2e-bug-b --only "^TC-(R[1-4]|G[3-6])-"';
let bugOutput = "";
tc("TC-BUG-1", "BUG_MODE=1 ทำให้ค่าขอบผิดอย่างน้อย 3 กติกา โดยไม่บอกใบ้", {
  refs: ["FR-16"], pre: "เปิดเว็บอีกชุดด้วย BUG_MODE=1 ที่ BUG_BASE_URL",
  setup: async () => { bugOutput = await shell(`BASE_URL=${process.env.BUG_BASE_URL} ${BUG_CMD}`, HERE); },
  steps: "รันข้อค่าขอบของ R1–R4 และ G3–G6 กับชุดบั๊ก · เปิด /login ของชุดบั๊ก", expected: "มีข้อที่ได้ค่าผิดจาก ≥ 3 กติกา ไม่มีข้อที่หมดเวลา · หน้าเว็บไม่มีคำใบ้",
}, async (s) => {
  expect(process.env.BUG_BASE_URL, "ไม่ได้ตั้ง BUG_BASE_URL");
  await s.page.goto(`${process.env.BUG_BASE_URL}/login`); await s.page.locator(tid("build-stamp")).waitFor(); await sleep(700);
  expect(!/bug/i.test(await s.page.locator("body").innerText()), "หน้าเว็บมีคำว่า bug");
  await showText(s, bugOutput);
  // Only a wrong value counts as a caught bug. A timeout or a script error makes this case fail.
  const { results } = JSON.parse(fs.readFileSync("/tmp/e2e-bug-b/results.json", "utf8"));
  const failed = results.filter((r) => !r.ok), broken = failed.filter((r) => r.kind !== "expectation" || /^รอเกิน/.test(r.actual));
  equal(broken.map((r) => `${r.id} ${r.actual}`), [], "ข้อที่ไม่ผ่านเพราะสคริปต์หรือหมดเวลา");
  const groups = new Set(failed.map((r) => r.id.split("-")[1]));
  expect(groups.size >= 3, `ไม่ผ่านจาก ${groups.size} กลุ่มกติกา`);
  return `ไม่ผ่าน ${failed.length} ข้อ จาก ${groups.size} กลุ่มกติกา`;
});
tc("TC-ML-1", "แบ่งข้อมูลเทรนถูกจำนวนและไม่ซ้ำชุดลับ", {
  refs: ["FR-17"], pre: "มี Dataset ที่ DATASET_DIR และ manifest.csv ของชุดลับ", steps: "รัน unit test ของ triage.py และ make_split.py กับ Dataset จริง",
  expected: "unit test ผ่าน · train 8,000 · validation 800 · ไม่ซ้ำชุดลับ (K6)",
}, async (s) => {
  const out = await terminal(s, "python3 -m unittest ai.common.test_triage 2>&1 | tail -3; python3 ai/data/make_split.py --out /tmp/split-check --cache $DATASET_DIR --hidden-manifest $HIDDEN_MANIFEST;", APP);
  expect(/^OK$/m.test(out) && /train=8000 val=800 .*K6 passed/.test(out), `ผลไม่ครบ: ${out.slice(-200)}`);
});
tc("TC-SRV-1", "NGINX ของแบบที่ 3 มี vLLM 2 ตัวบน 2 GPU", {
  refs: ["FR-17", "NFR-04", "NFR-08"], pre: "ไฟล์ ai/serve/nginx.conf", steps: "อ่าน least_conn · upstream · log_format ของไฟล์ที่ใช้จริง",
  expected: "least_conn · 8001 และ 8002 ที่ 127.0.0.1 · log_format ลงท้ายด้วยป้ายเครื่อง · ตรวจ API key",
}, async (s) => {
  const out = await terminal(s, "grep -nE 'least_conn|server 127|log_format|ai_key_valid|proxy_next_upstream ' ai/serve/nginx.conf", APP);
  equal([...out.matchAll(/server 127\.0\.0\.1:(\d+)/g)].map((m) => m[1]), ["8001", "8002"], "พอร์ต");
  expect(/least_conn;/.test(out) && /hw-24b-hjtve1/.test(out) && /ai_key_valid = 0/.test(out), "ขาด least_conn ป้ายเครื่อง หรือการตรวจ key");
});
