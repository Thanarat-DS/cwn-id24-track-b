#!/usr/bin/env python3
"""Reproducible validation metrics and loss-curve comparison."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ai.common.prompt import CATEGORIES
from ai.common.triage import acc_intent, json_valid_pct, macro_f1_category


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def metrics(records: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    truths = [r["truth"] for r in records]
    answers = [r.get("answer") for r in records]
    categories = sorted(set(str(t["category"]).strip().upper() for t in truths))
    expected_cats = [t["category"] for t in truths]
    expected_intents = [str(t["intent"]).strip().lower() for t in truths]
    predicted_intents = [a.get("intent") if isinstance(a, dict) else None for a in answers]
    cat_f1 = {}
    for cat in categories:
        tp = sum(t == cat and isinstance(a, dict) and a.get("category") == cat for t, a in zip(expected_cats, answers))
        fp = sum(t != cat and isinstance(a, dict) and a.get("category") == cat for t, a in zip(expected_cats, answers))
        fn = sum(t == cat and (not isinstance(a, dict) or a.get("category") != cat) for t, a in zip(expected_cats, answers))
        cat_f1[cat] = round(2 * tp / (2 * tp + fp + fn), 3) if 2 * tp + fp + fn else 0.0
    matrix_labels = sorted(set(expected_cats) | {a.get("category") for a in answers if isinstance(a, dict) and isinstance(a.get("category"), str)})
    confusion = {truth: {pred: 0 for pred in matrix_labels + ["<INVALID>"]} for truth in matrix_labels}
    for truth, answer in zip(expected_cats, answers):
        pred = answer.get("category") if isinstance(answer, dict) else None
        if pred not in matrix_labels:
            pred = "<INVALID>"
        confusion.setdefault(truth, {p: 0 for p in matrix_labels + ["<INVALID>"]})[pred] += 1
    result = {"macro_f1": macro_f1_category(expected_cats, answers),
              "acc_intent": acc_intent(expected_intents, [
                  (a if isinstance(a, dict) else {}) for a in answers]),
              "json_valid": json_valid_pct(answers), "f1_by_category": cat_f1,
              "confusion": confusion}
    return result, {"expected_intents": expected_intents, "predicted_intents": predicted_intents}


def load_losses(train_path: Path, val_path: Path) -> list[dict[str, float]]:
    train_by_epoch: dict[float, list[float]] = {}
    with train_path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("epoch") and row.get("train_loss"):
                train_by_epoch.setdefault(float(row["epoch"]), []).append(float(row["train_loss"]))
    vals = {}
    with val_path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("epoch") and row.get("val_loss"):
                vals[float(row["epoch"])] = float(row["val_loss"])
    return [{"epoch": epoch, "train_loss": sum(losses) / len(losses), "val_loss": vals[epoch]}
            for epoch, losses in sorted(train_by_epoch.items()) if epoch in vals]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", type=Path, default=Path.home() / "hw/results")
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--trained", type=Path)
    ap.add_argument("--train-log", type=Path)
    ap.add_argument("--val-log", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    train = args.results_dir / "train"
    baseline_path = args.baseline or train / "val_predictions_baseline.jsonl"
    trained_path = args.trained or train / "val_predictions_trained.jsonl"
    baseline = read_jsonl(baseline_path)
    trained = read_jsonl(trained_path)
    for label, rows in (("baseline", baseline), ("trained", trained)):
        if not rows or any("truth" not in row for row in rows):
            raise ValueError(f"{label} validation predictions must be nonempty and include truth on every row")
    if [r["id"] for r in baseline] != [r["id"] for r in trained]:
        raise ValueError("baseline and trained validation ids/order differ")
    if [r["truth"] for r in baseline] != [r["truth"] for r in trained]:
        raise ValueError("baseline and trained validation truth differs")
    bm, _ = metrics(baseline)
    tm, _ = metrics(trained)
    train_log = args.train_log or train / "train-log.csv"
    val_log = args.val_log or train / "val-log.csv"
    loss_rows = load_losses(train_log, val_log) if train_log.exists() and val_log.exists() else []
    if len(loss_rows) >= 2:
        changes = [loss_rows[i]["train_loss"] < loss_rows[i-1]["train_loss"] and
                   loss_rows[i]["val_loss"] > loss_rows[i-1]["val_loss"] for i in range(1, len(loss_rows))]
        overfit = any(changes)
        conclusion = ("Overfitting is indicated: train loss fell while validation loss rose across at least two epochs."
                      if overfit else "No clear overfitting trend: the paired losses do not show train loss falling while validation loss rises across at least two epochs.")
    else:
        overfit = None
        conclusion = "Cannot determine overfitting: fewer than two matched epochs are available in train-log.csv and val-log.csv."
    lines = ["# Validation comparison", "", "Metrics are recalculated from the prediction JSONL files using `ai.common.triage`.", "",
             "| Model | Macro F1 (category) | Intent accuracy (%) | Valid JSON (%) |", "|---|---:|---:|---:|"]
    for name, item in (("Baseline", bm), ("Trained", tm)):
        lines.append(f"| {name} | {item['macro_f1']:.3f} | {item['acc_intent']:.1f} | {item['json_valid']:.1f} |")
    lines += ["", "## F1 by category", "", "| Category | Baseline | Trained |", "|---|---:|---:|"]
    for cat in sorted(set(bm["f1_by_category"]) | set(tm["f1_by_category"])):
        lines.append(f"| {cat} | {bm['f1_by_category'].get(cat, 0):.3f} | {tm['f1_by_category'].get(cat, 0):.3f} |")
    for name, item in (("Baseline", bm), ("Trained", tm)):
        lines += ["", f"## {name} category confusion matrix", "", "Rows are truth; columns are prediction.", "",
                  "| Truth \\ Predicted | " + " | ".join(next(iter(item["confusion"].values())).keys()) + " |",
                  "|---|" + "---:|" * len(next(iter(item["confusion"].values())))]
        for truth, counts in item["confusion"].items():
            lines.append("| " + truth + " | " + " | ".join(str(n) for n in counts.values()) + " |")
    lines += ["", "## Overfitting", "", conclusion, ""]
    if loss_rows:
        lines += ["| Epoch | Mean train loss | Validation loss |", "|---:|---:|---:|"]
        lines += [f"| {r['epoch']:g} | {r['train_loss']:.6f} | {r['val_loss']:.6f} |" for r in loss_rows]
        lines.append("")
    lines += ["## Recommendation", "", "Review category-level confusions and add representative, balanced examples for categories with low F1; rerun the same validation split after any training change.", "",
              "## Hidden set errors (M4b)", "", "Fill in 3–10 hidden-set ids where the trained model is wrong, with the observed error cause. Keep this section empty until the hidden predictions have been reviewed.", ""]
    out = args.out or train / "COMPARE.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote comparison to {out}")


if __name__ == "__main__":
    main()
