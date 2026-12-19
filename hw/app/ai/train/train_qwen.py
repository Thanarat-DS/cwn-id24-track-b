#!/usr/bin/env python3
"""Train the SupportTriage Qwen3 LoRA adapter using the B02 decision.

Expected input rows have ``messages`` (system/user turns) and ``completion``
fields, as produced by ai/data. Only completion tokens contribute to loss.
Run one process on one GPU (``CUDA_VISIBLE_DEVICES=0``). Two-GPU DDP once finished all 500 steps and then
waited 30 minutes for itself; one GPU fits the 60-minute limit and has nothing to wait for. The effective
batch stays 32 (8 x 4 accumulation steps instead of 8 x 2 x 2 GPUs).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
from datasets import load_dataset
from peft import LoraConfig, get_peft_model
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    Trainer,
    TrainerCallback,
    TrainingArguments,
)


BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def seed_from_nonce(nonce: str) -> int:
    return int(hashlib.sha256(nonce.encode("utf-8")).hexdigest()[:8], 16)


def set_all_seeds(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed % (2**32))
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def check_gpus_idle(visible: int, expected: int) -> int:
    """Fail early if a stale vLLM/other process is occupying a training GPU."""
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for training")
    count = torch.cuda.device_count()
    if count != visible:
        raise RuntimeError(f"Training uses {visible} GPU, but {count} are visible; set CUDA_VISIBLE_DEVICES=0")
    query = ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"]
    try:
        rows = subprocess.check_output(query, text=True, timeout=15).strip().splitlines()
        proc_out = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
            text=True,
            timeout=15,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Could not verify GPU availability with nvidia-smi: {exc}") from exc
    if len(rows) != expected:
        raise RuntimeError(f"nvidia-smi reported {len(rows)} GPUs, expected {expected}")
    busy = []
    for index, row in enumerate(rows):
        util_s, mem_s = (part.strip() for part in row.split(",", 1))
        if int(util_s) > 5 or int(mem_s) > 1500:
            busy.append(f"GPU {index}: util={util_s}% memory={mem_s} MiB")
    if busy or proc_out:
        detail = "; ".join(busy + ([f"compute processes: {proc_out}"] if proc_out else []))
        raise RuntimeError(f"GPUs are not idle; stop stale workloads before training: {detail}")
    return count


def encode_example(example: dict[str, Any], tokenizer: Any, max_len: int) -> dict[str, list[int]]:
    messages = example.get("messages")
    completion = example.get("completion")
    if not isinstance(messages, list) or not isinstance(completion, str):
        raise ValueError("Each data row must contain messages (list) and completion (string)")
    prompt_ids = tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
    )
    full_ids = tokenizer.apply_chat_template(
        messages + [{"role": "assistant", "content": completion}],
        tokenize=True,
        add_generation_prompt=False,
        enable_thinking=False,
    )
    if len(full_ids) > max_len:
        return {"input_ids": [], "attention_mask": [], "labels": []}
    # The prompt rendering must be a strict prefix for the Qwen3 chat template.
    if full_ids[: len(prompt_ids)] != prompt_ids:
        raise ValueError("Qwen3 prompt/full chat token boundary mismatch; refusing to train on prompt tokens")
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids) :]
    return {"input_ids": full_ids, "attention_mask": [1] * len(full_ids), "labels": labels}


class CompletionOnlyCollator:
    def __init__(self, tokenizer: Any):
        self.pad_id = tokenizer.pad_token_id

    def __call__(self, features: list[dict[str, list[int]]]) -> dict[str, torch.Tensor]:
        width = max(len(row["input_ids"]) for row in features)
        input_ids, masks, labels = [], [], []
        for row in features:
            pad = width - len(row["input_ids"])
            input_ids.append(row["input_ids"] + [self.pad_id] * pad)
            masks.append(row["attention_mask"] + [0] * pad)
            labels.append(row["labels"] + [-100] * pad)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(masks, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }


class EvidenceCallback(TrainerCallback):
    def __init__(self, tag: str, train_csv: Path, val_csv: Path, started: float, max_minutes: float):
        self.tag = tag
        self.train_csv = train_csv
        self.val_csv = val_csv
        self.started = started
        self.max_minutes = max_minutes

    def on_log(self, args, state, control, logs=None, **kwargs):
        # Leave room for the final validation/checkpoint before the hard guard.
        if time.monotonic() - self.started >= max(1.0, self.max_minutes - 3.0) * 60:
            control.should_training_stop = True
        if not logs or not state.is_world_process_zero:
            return control
        if "loss" in logs:
            with self.train_csv.open("a", newline="") as stream:
                csv.writer(stream).writerow([
                    self.tag, utc_now(), state.global_step, f"{state.epoch or 0:.4f}",
                    f"{float(logs['loss']):.8f}", f"{float(logs.get('learning_rate', 0)):.10f}",
                ])
        if "eval_loss" in logs:
            with self.val_csv.open("a", newline="") as stream:
                csv.writer(stream).writerow([
                    self.tag, utc_now(), f"{state.epoch or 0:.4f}", state.global_step,
                    f"{float(logs['eval_loss']):.8f}",
                ])
        return control


def write_curves(train_csv: Path, val_csv: Path, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    train_steps, train_losses = [], []
    with train_csv.open(newline="") as stream:
        for row in csv.DictReader(stream):
            train_steps.append(int(row["step"]))
            train_losses.append(float(row["train_loss"]))
    val_epochs, val_losses = [], []
    with val_csv.open(newline="") as stream:
        for row in csv.DictReader(stream):
            val_epochs.append(float(row["epoch"]))
            val_losses.append(float(row["val_loss"]))
    fig, ax = plt.subplots(figsize=(8, 5))
    if train_steps:
        ax.plot(train_steps, train_losses, alpha=0.7, label="train completion loss")
    if val_epochs:
        ax.plot(np.asarray(val_epochs) * max(train_steps, default=1) / max(val_epochs, default=1),
                val_losses, marker="o", label="validation loss")
    ax.set_xlabel("optimizer step")
    ax.set_ylabel("loss")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nonce", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--method", choices=["lora"], default="lora")
    parser.add_argument("--train-jsonl", required=True)
    parser.add_argument("--val-jsonl", required=True)
    parser.add_argument("--out-dir", default=os.path.expanduser("~/hw/results/train"))
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=8, help="per-device batch size")
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--lora-rank", type=int, default=16)
    parser.add_argument("--max-len", type=int, default=640)
    parser.add_argument("--max-minutes", type=float, default=52.0)
    args = parser.parse_args()

    if not 0 < args.max_minutes < 60:
        parser.error("--max-minutes must be positive and strictly below the 60-minute limit")
    if args.epochs != 2 or args.batch_size != 8 or args.grad_accum != 4 or args.lr != 2e-4 or args.lora_rank != 16 or args.max_len != 640:
        parser.error("Training hyperparameters are fixed by B02: 2 epochs, batch 8, accumulation 4, lr 2e-4, rank 16, max length 640")
    seed = seed_from_nonce(args.nonce)
    set_all_seeds(seed)
    out_dir = Path(args.out_dir).expanduser().resolve()
    weights_dir = out_dir / "weights"
    adapter_dir = weights_dir / "adapter"
    out_dir.mkdir(parents=True, exist_ok=True)
    weights_dir.mkdir(parents=True, exist_ok=True)
    train_csv, val_csv = out_dir / "train-log.csv", out_dir / "val-log.csv"
    with train_csv.open("w", newline="") as stream:
        csv.writer(stream).writerow(["tag", "ts_utc", "step", "epoch", "train_loss", "learning_rate"])
    with val_csv.open("w", newline="") as stream:
        csv.writer(stream).writerow(["tag", "ts_utc", "epoch", "step", "val_loss"])

    if int(os.environ.get("WORLD_SIZE", "1")) != 1:
        raise RuntimeError("Launch one process with python3, not torchrun")
    gpus = check_gpus_idle(visible=1, expected=2)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype=torch.bfloat16, trust_remote_code=True
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=TARGET_MODULES,
    ))

    raw = load_dataset("json", data_files={"train": args.train_jsonl, "validation": args.val_jsonl})
    dropped = {"train": 0, "validation": 0}

    def tokenize(batch, indices, split):
        rows = [encode_example({"messages": msgs, "completion": completion}, tokenizer, 640)
                for msgs, completion in zip(batch["messages"], batch["completion"])]
        for row in rows:
            if not row["input_ids"]:
                dropped[split] += 1
        return {key: [row[key] for row in rows] for key in ("input_ids", "attention_mask", "labels")}

    tokenized = {}
    for split in ("train", "validation"):
        tokenized[split] = raw[split].map(
            lambda batch, indices: tokenize(batch, indices, split), batched=True,
            with_indices=True, remove_columns=raw[split].column_names,
        ).filter(lambda row: len(row["input_ids"]) > 0)
    if len(tokenized["train"]) == 0 or len(tokenized["validation"]) == 0:
        raise RuntimeError("No train or validation samples remain after the 640-token limit")

    # Model loading and tokenization happen before the timed train window, as
    # specified by B02; the window includes every optimizer step and validation.
    started = time.monotonic()
    callback = EvidenceCallback(args.tag, train_csv, val_csv, started, args.max_minutes)
    training_args = TrainingArguments(
        output_dir=str(out_dir / "hf_runs"), num_train_epochs=2,
        per_device_train_batch_size=8, per_device_eval_batch_size=8,
        gradient_accumulation_steps=4, learning_rate=2e-4,
        lr_scheduler_type="cosine", warmup_ratio=0.03, weight_decay=0.0,
        bf16=True, gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        logging_strategy="steps", logging_steps=1, logging_first_step=True,
        eval_strategy="epoch", save_strategy="epoch", save_total_limit=2,
        load_best_model_at_end=True, metric_for_best_model="eval_loss", greater_is_better=False,
        seed=seed, data_seed=seed, ddp_find_unused_parameters=False,
        remove_unused_columns=False, report_to="none",
    )
    trainer = Trainer(
        model=model, args=training_args, train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"], data_collator=CompletionOnlyCollator(tokenizer),
        callbacks=[callback],
    )
    trainer.train()
    elapsed = time.monotonic() - started
    if elapsed >= args.max_minutes * 60:
        raise RuntimeError(f"Training exceeded its {args.max_minutes}-minute stop guard ({elapsed / 60:.2f} min)")

    if trainer.is_world_process_zero():
        trainer.save_model(str(adapter_dir), _internal_call=True)
        tokenizer.save_pretrained(adapter_dir)
        archive = weights_dir / "adapter.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(adapter_dir, arcname="adapter")
        config = {
            "tag": args.tag, "base_model": args.base_model, "method": "lora", "lora_rank": 16,
            "lora_alpha": 32, "epochs": 2, "batch_size": 8, "gradient_accumulation_steps": 4,
            "effective_batch_size": 32, "learning_rate": 2e-4, "scheduler": "cosine",
            "warmup_ratio": 0.03, "max_seq_len": 640, "seed": seed, "gpus": gpus,
            "train_samples": len(tokenized["train"]), "val_samples": len(tokenized["validation"]),
            "dropped_oversize": dropped, "train_seconds": round(elapsed, 2),
            "max_minutes": args.max_minutes, "selected_checkpoint": trainer.state.best_model_checkpoint,
        }
        (out_dir / "train-config.json").write_text(json.dumps(config, indent=2) + "\n")
        (out_dir / "model-card.json").write_text(json.dumps({
            "tag": args.tag, "base_model": args.base_model, "method": "lora",
            "train_seconds": round(elapsed, 2), "best_model_checkpoint": trainer.state.best_model_checkpoint,
            "adapter": {"path": "weights/adapter", "format": "safetensors"},
            "files": [{"name": "weights/adapter.tar.gz", "sha256": sha256_file(archive),
                       "bytes": archive.stat().st_size}],
        }, indent=2) + "\n")
        write_curves(train_csv, val_csv, out_dir / "curves.png")
        print(f"Training complete: {elapsed / 60:.2f} min; adapter={adapter_dir}; archive={archive}")


if __name__ == "__main__":
    main()
