#!/usr/bin/env python3
"""Run the C4 90-second failover exercise using the C3 measured capacity."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.loadgen.run_loadgen import (DEFAULT_NONCE, DEFAULT_TAG, SERVE_SCRIPT, _parse_utc,
                                   append_records, load_items, run_level, utc)


def failover_users(capacity: int) -> int:
    return max(1, int(capacity) // 2)


def interval_counts(records: list[dict[str, Any]], start: float,
                    stop: float | None = None) -> dict[str, int]:
    """Count errors per window from the millisecond timestamps in the raw records.

    A request that started before second 30 but was still open when the upstream was
    stopped belongs to [30, 40), as the course README defines.
    """
    start = _parse_utc(utc(start))
    stop = None if stop is None else _parse_utc(utc(stop))
    windows = ((0, 30), (30, 40), (40, 90))
    result = {f"{kind}_{low}_{high}": 0 for low, high in windows for kind in ("errors", "stream_broken")}
    for row in records:
        offset = _parse_utc(row["t_start"]) - start
        if stop is not None and 0 <= offset < 30 and _parse_utc(row["t_end"]) > stop:
            offset = 30
        for low, high in windows:
            if low <= offset < high:
                result[f"errors_{low}_{high}"] += row["status"] != 200 or bool(row["error"])
                result[f"stream_broken_{low}_{high}"] += bool(row["stream_broken"])
    return result


def serving_command(mode: str) -> None:
    subprocess.run(["bash", str(SERVE_SCRIPT), mode], check=True)


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nonce", default=DEFAULT_NONCE)
    parser.add_argument("--tag", default=DEFAULT_TAG)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--out-dir", default=os.path.expanduser("~/hw/results/serving"))
    parser.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--api-key", default=os.environ.get("AI_API_KEY", "mock-dev-key"))
    parser.add_argument("--no-stop", action="store_true", help="do not stop GPU 1; for dry runs only")
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    summary_path = out_dir / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    capacity = int(summary.get("c3", {}).get("capacity", 0))
    n_users = failover_users(capacity)
    items = load_items(args.manifest, args.input_dir, args.nonce)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    run = asyncio.create_task(run_level("failover", n_users, 1, 90, 0, items, args.url, args.api_key,
                                        "trained", args.tag, level_start=t0))

    async def stop_at_30() -> float:
        await asyncio.sleep(max(0, t0 + 30 - time.time()))
        stopped_at = time.time()
        if not args.no_stop:
            # A thread keeps the simulated users running while the replica shuts down.
            await asyncio.to_thread(serving_command, "stop-gpu1")
        return stopped_at

    stopper = asyncio.create_task(stop_at_30())
    records, _ = await run
    append_records(str(out_dir / "loadgen_raw.jsonl"), records)
    stop_time = await stopper
    counts = interval_counts(records, t0, stop_time)
    summary["failover"] = {"n_users": n_users, **counts, "pass": counts["errors_40_90"] == 0}
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Restart only GPU 1, after second 90 and after every in-flight request has ended. Restarting GPU 0
    # as well would break requests that still belong to [40, 90).
    await asyncio.sleep(max(0, t0 + 90 - time.time()))
    restart_time = time.time()
    timeline = {"tag": args.tag, "t0_utc": utc(t0), "stop_utc": utc(stop_time),
                "restart_utc": utc(restart_time), "stopped_upstreams": ["127.0.0.1:8002"],
                "n_users": n_users}
    (out_dir / "failover_timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    if not args.no_stop:
        serving_command("start-gpu1")
    print(f"Updated {out_dir / 'failover_timeline.json'}")


if __name__ == "__main__":
    asyncio.run(main())
