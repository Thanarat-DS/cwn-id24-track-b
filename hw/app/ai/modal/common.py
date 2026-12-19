"""Shared Modal configuration for the SupportTriage pipeline."""

from pathlib import Path

import modal


TAG = "hw-24b-hjtve1"
NONCE = "hjtve19osqrc"
SEED = 3087661545
EXAMINEE = "24b"
MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
GPU = "L40S:2"  # B02 decision
RESULTS = "/root/hw/results"
EVIDENCE = "/root/evidence"
PHASE_FILE = "/root/hw/PHASE"

app = modal.App("hw-24b-hjtve1")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("nginx", "git", "ffmpeg", "curl")
    .pip_install(
        "vllm==0.10.2",
        "transformers==4.55.4",
        "peft==0.17.1",
        "bitsandbytes==0.47.0",
        "accelerate==1.10.1",
        "datasets==4.0.0",
        "fastapi==0.116.1",
        "uvicorn==0.35.0",
        "requests==2.32.5",
        "aiohttp==3.12.15",
        "numpy==2.2.6",
        "matplotlib==3.10.6",
    )
    .env({"HF_HOME": "/data/hf"})
    # Must stay last: Modal rejects build steps after add_local_*.
    .add_local_dir("ai", remote_path="/root/hwapp/ai")
)

volume_data = modal.Volume.from_name("hw-data", create_if_missing=True)
volume_results = modal.Volume.from_name("hw-results", create_if_missing=True)
secret = modal.Secret.from_name("gh-evidence")
VOLUMES = {"/data": volume_data, RESULTS: volume_results}


def set_phase(name: str) -> None:
    """Write the current pipeline phase to the shared phase file."""
    phase_path = Path(PHASE_FILE)
    phase_path.parent.mkdir(parents=True, exist_ok=True)
    phase_path.write_text(f"{name}\n", encoding="utf-8")
