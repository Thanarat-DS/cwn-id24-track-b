#!/usr/bin/env python3
"""Closed-loop streaming load generator for SupportTriage serving (C3)."""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.common.prompt import build_messages
from ai.eval.stream_client import stream_chat

LEVELS = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512)
DEFAULT_NONCE = "hjtve19osqrc"
DEFAULT_TAG = "hw-24b-hjtve1"
SERVE_SCRIPT = ROOT / "ai/serve/launch_vllm_2gpu.sh"
# NGINX re-reads the file it was started with: `-s reload -c other.conf` does not switch files.
NGINX_ACTIVE = ROOT / "ai/serve/nginx_active.conf"


def utc(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def nearest_rank(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))]


def capacity_from_levels(levels: list[dict[str, Any]]) -> int:
    return max((int(row["n"]) for row in levels if row["pass"]), default=0)


def next_failure_count(previous: int, passed: bool) -> int:
    return 0 if passed else previous + 1


def ordered_ids(ids: list[str], nonce: str) -> list[str]:
    return sorted(ids, key=lambda item: hashlib.sha256(f"{nonce}:{item}".encode()).hexdigest())


def load_items(manifest: str, input_dir: str, nonce: str) -> list[tuple[str, list[dict[str, str]]]]:
    with open(manifest, encoding="utf-8", newline="") as stream:
        ids = [str(row["id"]) for row in csv.DictReader(stream)]
    items = []
    for item_id in ordered_ids(ids, nonce):
        prompt_path = Path(input_dir) / f"{item_id}.txt"
        message = prompt_path.read_text(encoding="utf-8").strip()
        items.append((item_id, build_messages(message)))
    if not items:
        raise ValueError("input manifest has no prompts")
    return items


def append_records(path: str, records: list[dict[str, Any]]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


async def run_level(config: str, n: int, run: int, duration: float, warmup: float,
                    items: list[tuple[str, list[dict[str, str]]]], url: str, api_key: str,
                    model: str, tag: str,
                    level_start: float | None = None) -> tuple[list[dict[str, Any]], float]:
    level_start = time.time() if level_start is None else level_start
    stop_at = level_start + warmup + duration
    records: list[dict[str, Any]] = []
    lock = asyncio.Lock()

    async def worker(user: int) -> None:
        j = 0
        while time.time() < stop_at:
            item_id, messages = items[(user + j) % len(items)]
            j += 1
            result = await stream_chat(messages, model, url=url, api_key=api_key, timeout=60)
            t_start = result["t_send"]
            first = result["t_first"]
            end = result["t_end"]
            tokens = result["completion_tokens"]
            status = int(result["status"] or 0)
            broken = bool(result["stream_broken"])
            error = result["error"]
            if status != 200 and not error:
                error = f"HTTP {status}"
            if status == 200 and not broken and (tokens is None or int(tokens) < 2):
                error = f"completion_tokens={tokens}<2"
            # Use the millisecond timestamps that go into the raw file, so a recomputation matches (K10).
            t_start, first, end = (None if ts is None else _parse_utc(utc(ts)) for ts in (t_start, first, end))
            ttft = (first - t_start) * 1000 if first is not None else None
            speed = ((int(tokens) - 1) / max(end - first, 0.001)
                     if tokens is not None and int(tokens) >= 1 and first is not None else None)
            record = {"tag": tag, "config": config, "n": n, "run": run,
                      "user": user, "item_id": item_id, "level_start": utc(level_start),
                      "t_start": utc(result["t_send"]), "t_first": utc(result["t_first"]),
                      "t_end": utc(result["t_end"]),
                      "ttft_ms": ttft, "speed_tps": speed,
                      "completion_tokens": tokens, "stream_broken": broken,
                      "status": status, "request_id": result["request_id"],
                      "x_upstream": result["x_upstream"], "error": error}
            async with lock:
                records.append(record)

    await asyncio.gather(*(worker(user) for user in range(n)))
    return records, level_start


def summarize_level(records: list[dict[str, Any]], start: float, n: int, run: int,
                    slo_ttft: float, slo_speed: float) -> dict[str, Any]:
    start = _parse_utc(utc(start))
    measured = [row for row in records if start + 10 <= _parse_utc(row["t_start"]) < start + 70]
    good = [row for row in measured if row["status"] == 200 and not row["error"] and
            not row["stream_broken"] and row["completion_tokens"] is not None and
            row["completion_tokens"] >= 2 and row["ttft_ms"] is not None and row["speed_tps"] is not None]
    errors = len(measured) - len(good)
    error_pct = 100 * errors / len(measured) if measured else 100.0
    ttft = nearest_rank([row["ttft_ms"] for row in good], .95)
    speed = nearest_rank([row["speed_tps"] for row in good], .05)
    passed = bool(good) and ttft <= slo_ttft and speed >= slo_speed and error_pct < 1
    return {"n": n, "run": run, "requests": len(measured), "error_rate_pct": round(error_pct, 4),
            "ttft_p95_ms": round(ttft, 2), "speed_p5_tps": round(speed, 2),
            "throughput_rps": round(len(good) / 60, 3),
            "tokens_per_s": round(sum(row["completion_tokens"] for row in good) / 60, 2),
            "pass": passed}


def _parse_utc(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def switch_config(config: str) -> None:
    subprocess.run(["bash", str(SERVE_SCRIPT), config], check=True)
    conf = ROOT / "ai/serve" / ("nginx.conf" if config == "c3" else f"nginx_{config}.conf")
    staged = NGINX_ACTIVE.with_suffix(".tmp")
    shutil.copyfile(conf, staged)
    subprocess.run(["nginx", "-t", "-c", str(staged)], check=True)
    staged.replace(NGINX_ACTIVE)
    subprocess.run(["nginx", "-s", "reload", "-c", str(NGINX_ACTIVE)], check=True)
    time.sleep(2)  # old workers keep accepting for a moment after the signal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("c1", "c2", "c3"))
    parser.add_argument("--nonce", default=DEFAULT_NONCE)
    parser.add_argument("--tag", default=DEFAULT_TAG)
    parser.add_argument("--model", default="trained")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--out-dir", default=os.path.expanduser("~/hw/results/serving"))
    parser.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--api-key", default=os.environ.get("AI_API_KEY", "mock-dev-key"))
    parser.add_argument("--slo-ttft-ms", type=float, default=2000)
    parser.add_argument("--slo-speed-tps", type=float, default=15)
    parser.add_argument("--no-switch", action="store_true", help="do not ask B06 serving script to switch config")
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    if not args.no_switch:
        switch_config(args.mode)
    items = load_items(args.manifest, args.input_dir, args.nonce)
    raw_path = os.path.join(args.out_dir, "loadgen_raw.jsonl")
    summary_path = os.path.join(args.out_dir, "summary.json")
    summary = json.load(open(summary_path, encoding="utf-8")) if os.path.isfile(summary_path) else {
        "slo": {"ttft_p95_ms": args.slo_ttft_ms, "speed_p5_tps": args.slo_speed_tps, "error_rate_pct": 1.0}}
    levels = []
    capacity = 0
    consecutive_failures = 0
    for n in LEVELS:
        records, start = asyncio.run(run_level(args.mode, n, 1, 60, 10, items, args.url,
                                               args.api_key, args.model, args.tag))
        append_records(raw_path, records)
        level = summarize_level(records, start, n, 1, args.slo_ttft_ms, args.slo_speed_tps)
        levels.append(level)
        print(f"[{args.mode}] N={n} pass={level['pass']}", flush=True)
        consecutive_failures = next_failure_count(consecutive_failures, level["pass"])
        capacity = capacity_from_levels(levels)
        if consecutive_failures >= 2:
            break
    summary[args.mode] = {"capacity": capacity, "levels": levels}
    with open(summary_path, "w", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2)
    print(f"Updated {summary_path}")


if __name__ == "__main__":
    main()
