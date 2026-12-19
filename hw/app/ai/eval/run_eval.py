#!/usr/bin/env python3
"""Run Track B validation or hidden evaluation through the streaming API."""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.common.prompt import build_messages
from ai.common.triage import build_answer, nonce_order
from ai.eval.stream_client import stream_chat

TAG = "hw-24b-hjtve1"
NONCE = "hjtve19osqrc"


def utc(ts: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def load_validation(split_path: Path, val_path: Path) -> list[dict[str, Any]]:
    split = json.loads(split_path.read_text(encoding="utf-8"))
    ids = [str(i) for i in split["val"]]
    if any(int(i) % 10 == 9 for i in ids):
        raise ValueError("split contains a forbidden row (i mod 10 = 9)")
    rows = []
    with val_path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            source = json.loads(line)
            try:
                truth_obj = json.loads(source["completion"])
                msgs = source["messages"]
                truth = {"category": str(truth_obj["category"]).strip().upper(),
                         "intent": str(truth_obj["intent"]).strip().lower()}
            except (KeyError, TypeError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid validation row {line_no}: {exc}") from exc
            rows.append({"id": ids[len(rows)], "messages": msgs, "truth": truth})
    if len(rows) != len(ids):
        raise ValueError(f"split has {len(ids)} validation ids but val data has {len(rows)} rows")
    return rows


def load_hidden(manifest: Path, input_dir: Path, nonce: str) -> list[dict[str, Any]]:
    with manifest.open(encoding="utf-8", newline="") as stream:
        ids = [str(row["id"]) for row in csv.DictReader(stream)]
    rows = []
    for item_id in nonce_order(ids, nonce):
        # Hidden content is kept in memory and passed only to the model request.
        prompt_file = input_dir / f"{item_id}.txt"
        message = prompt_file.read_text(encoding="utf-8").strip()
        rows.append({"id": item_id, "messages": build_messages(message), "truth": None})
    return rows


async def evaluate(rows: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    sem = asyncio.Semaphore(args.concurrency)
    async def one(row: dict[str, Any]) -> dict[str, Any]:
        async with sem:
            result = await stream_chat(row["messages"], args.model, url=args.url,
                                       api_key=args.api_key, timeout=60)
        answer, raw = build_answer(result["text"], result["logprobs"])
        raw["completion_tokens"] = result["completion_tokens"]
        error = result["error"]
        if result["stream_broken"]:
            answer = None
        elif answer is None:
            error = "invalid or incomplete JSON response"
        rec = {"tag": args.tag, "id": row["id"], "model": args.model,
               "request_id": result["request_id"], "x_upstream": result["x_upstream"],
               "t_send": utc(result["t_send"]), "t_recv": utc(result["t_end"]),
               "status": result["status"], "raw": raw, "answer": answer,
               "error": error}
        if row["truth"] is not None:
            rec["truth"] = row["truth"]
        return rec
    # gather preserves source order while requests execute concurrently; no retries.
    return await asyncio.gather(*(one(row) for row in rows))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("val", "hidden"), required=True)
    parser.add_argument("--model", choices=("baseline", "trained"), required=True)
    parser.add_argument("--tag", default=TAG)
    parser.add_argument("--nonce", default=NONCE)
    parser.add_argument("--url", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--api-key", default=os.environ.get("AI_API_KEY", "mock-dev-key"))
    parser.add_argument("--data-dir", type=Path, default=ROOT / "ai/data")
    parser.add_argument("--manifest", type=Path, default=Path("/data/hidden_eval_p05/manifest.csv"))
    parser.add_argument("--input-dir", type=Path, default=Path("/data/hidden_eval_p05"))
    parser.add_argument("--results-dir", type=Path, default=Path.home() / "hw/results")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("--concurrency must be positive")
    if args.split == "val":
        rows = load_validation(args.data_dir / "split.json", args.data_dir / "val.jsonl")
        default_out = args.results_dir / "train" / f"val_predictions_{args.model}.jsonl"
    else:
        rows = load_hidden(args.manifest, args.input_dir, args.nonce)
        quality = args.results_dir / "quality"
        quality.mkdir(parents=True, exist_ok=True)
        # Preserve an exact copy of the ordered-source manifest as required.
        (quality / "manifest.csv").write_bytes(args.manifest.read_bytes())
        filename = "baseline_predictions.jsonl" if args.model == "baseline" else "predictions.jsonl"
        default_out = quality / filename
    records = asyncio.run(evaluate(rows, args))
    out = args.out or default_out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} {args.split} predictions to {out}")


if __name__ == "__main__":
    main()
