/** G5: one attempt may take up to and including 60 seconds. Uses a fake clock, so the edge is exact. */
import test from "node:test";
import assert from "node:assert/strict";
import { startDeadline } from "../app/web/lib/deadline.js";

for (const [seconds, aborted] of [[59, false], [60, false], [61, true]]) {
  test(`คำตอบที่ ${seconds} วินาที ${aborted ? "ถูกตัดและนับว่าล้มเหลว" : "ยังรับ"}`, (t) => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const deadline = startDeadline();
    t.mock.timers.tick(seconds * 1000);
    assert.equal(deadline.signal.aborted, aborted);
    deadline.clear();
  });
}
