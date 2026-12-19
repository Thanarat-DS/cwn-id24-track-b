/** G5: one attempt may take up to and including 60 seconds. */
const LIMIT_MS = 60_000;

/** Aborts `signal` once more than 60 s have passed, so an answer that is complete at exactly 60 s still counts. */
export function startDeadline() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), LIMIT_MS + 1);
  return { signal: controller.signal, clear: () => clearTimeout(timer) };
}
