#!/usr/bin/env python3
"""Reproducibly create the SupportTriage M1 data split and training files."""
import argparse
import csv
import hashlib
import json
import random
import sys
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.common.prompt import SYSTEM_PROMPT, build_messages

DATASET = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"
CSV_NAME = "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
EXPECTED_ROWS = 26872
SEED = 3087661545
NONCE = "hjtve19osqrc"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main/{CSV_NAME}"
API = f"https://huggingface.co/api/datasets/{DATASET}/revision/main"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SupportTriage-M1/1.0"})
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.read()


def load_rows(cache):
    cache.mkdir(parents=True, exist_ok=True)
    csv_path = cache / CSV_NAME
    revision = json.loads(fetch(API))['sha']
    # Pin download to the revision recorded in split.json.
    url = f"https://huggingface.co/datasets/{DATASET}/resolve/{revision}/{CSV_NAME}"
    if not csv_path.is_file():
        csv_path.write_bytes(fetch(url))
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows, revision


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_jsonl(path, rows, ids):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for i in ids:
            row = rows[i]
            messages = build_messages(row["instruction"])
            target = {"category": row["category"], "intent": row["intent"], "reply": row["response"][:300]}
            f.write(json.dumps({"messages": messages, "completion": json.dumps(target, ensure_ascii=False)}, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--hidden-manifest", required=True, type=Path)
    parser.add_argument("--cache", type=Path, default=Path("/workspace/datasets/hf-cache"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows, revision = load_rows(args.cache)
    if len(rows) != EXPECTED_ROWS:
        raise SystemExit(f"expected {EXPECTED_ROWS} dataset rows, got {len(rows)}")
    train_pool = [i for i in range(len(rows)) if i % 10 in range(8)]
    val_pool = [i for i in range(len(rows)) if i % 10 == 8]
    train_ids = sorted(random.Random(SEED).sample(train_pool, 8000))
    val_ids = sorted(random.Random(SEED).sample(val_pool, 800))
    if any(i % 10 == 9 for i in train_ids + val_ids):
        raise SystemExit("forbidden row in split")

    # K6 checks hashes of each selected customer message in all prescribed forms.
    hidden_hashes = set()
    with args.hidden_manifest.open(encoding="utf-8", newline="") as f:
        for record in csv.DictReader(f):
            hidden_hashes.add(record["sha256"].strip().lower())
    for i in train_ids + val_ids:
        text = rows[i]["instruction"]
        forms = (text, text.strip(), text.rstrip() + "\n")
        if any(sha(form) in hidden_hashes for form in forms):
            raise SystemExit(f"K6 failed: selected row {i} matches hidden manifest")
    with (args.out / "message_hashes.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for partition, ids in (("train", train_ids), ("val", val_ids)):
            for i in ids:
                text = rows[i]["instruction"]
                f.write(json.dumps({"id": i, "split": partition, "sha256": {
                    "verbatim": sha(text), "stripped": sha(text.strip()),
                    "trailing_newline": sha(text.rstrip() + "\n")}}, ensure_ascii=False) + "\n")

    split = {"nonce": NONCE, "seed": SEED, "dataset": DATASET, "revision": revision,
             "train": train_ids, "val": val_ids}
    (args.out / "split.json").write_text(json.dumps(split, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_jsonl(args.out / "train.jsonl", rows, train_ids)
    write_jsonl(args.out / "val.jsonl", rows, val_ids)
    (args.out / "prompt.md").write_text(
        "# Training prompt\n\n## System\n\n" + SYSTEM_PROMPT +
        "\n\n## User message\n\n`Customer message:` followed by the source `instruction` verbatim.\n\n"
        "## Target\n\nA JSON object with `category`, `intent`, and `reply`; reply is the first 300 Python characters of `response`.\n",
        encoding="utf-8")

    selected = train_ids + val_ids
    by_split = {}
    for partition, ids in (("train", train_ids), ("val", val_ids)):
        cats, intents = Counter(), Counter()
        for i in ids:
            cats[rows[i]["category"]] += 1
            intents[f'{rows[i]["category"]}/{rows[i]["intent"]}'] += 1
        by_split[partition] = (cats, intents)
    cats, intents = Counter(), Counter()
    lengths = []
    status = Counter()
    for i in selected:
        row = rows[i]
        cats[row["category"]] += 1
        intents[f'{row["category"]}/{row["intent"]}'] += 1
        lengths.append(len(row["instruction"].strip()))
        reply_len = len(row["response"][:300].strip())
        if len(row["instruction"].strip()) < 5:
            status["INVALID (R4)"] += 1
        elif row["category"] in {"CANCEL", "REFUND", "PAYMENT"}:
            status["WARN (R1; confidence unknown before inference)"] += 1
        elif reply_len < 20:
            status["WARN (R3; assuming confidence >= 60)"] += 1
        else:
            status["OK (assuming confidence >= 60)"] += 1
    avg = sum(lengths) / len(lengths)
    card = ["# DATA-CARD", "", f"Dataset: `{DATASET}` · revision `{revision}` · {len(rows):,} rows.",
            "License: CDLA-Sharing-1.0 (as listed on the Hugging Face dataset page).", "",
            f"Selected rows: train {len(train_ids):,}; validation {len(val_ids):,}.",
            "", "Counts below are separated by partition."]
    for partition in ("train", "val"):
        part_cats, part_intents = by_split[partition]
        card += ["", f"## {partition} category counts"] + [f"- {k}: {v}" for k, v in sorted(part_cats.items())]
        card += ["", f"## {partition} intent counts (category/intent)"] + [f"- {k}: {v}" for k, v in sorted(part_intents.items())]
    card += ["", f"## Customer message length\n\nMin {min(lengths)}, mean {avg:.2f}, max {max(lengths)} characters after strip.",
             "", "## Expected R1–R4 distribution (heuristic)",
             "Assumes valid model JSON and confidence ≥60 for non-money categories; money categories fall under R1 WARN absent confidence ≥75. R4 uses the shared 5-character input threshold; R3 uses the truncated target reply length."]
    card += [f"- {k}: {v}" for k, v in sorted(status.items())]
    card += ["", "Counts cover selected train and validation examples; actual status depends on model confidence and generated reply.", ""]
    (args.out / "DATA-CARD.md").write_text("\n".join(card), encoding="utf-8")
    print(f"Created split: train={len(train_ids)} val={len(val_ids)} revision={revision}; K6 passed")


if __name__ == "__main__":
    main()
