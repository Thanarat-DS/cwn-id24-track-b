"""One Modal GPU session for the SupportTriage train, eval, serve, and load run."""
from __future__ import annotations

import csv
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

# Modal executes this module remotely as /root/session.py.  The project package
# itself is mounted under /root/hwapp, while local `modal run` imports it from
# the checkout.  Add both roots before importing the shared Modal config.
_SESSION_FILE = Path(__file__).resolve()
_LOCAL_APP_ROOT = _SESSION_FILE.parents[2] if _SESSION_FILE.parent.name == "modal" else None
_REMOTE_APP_ROOT = Path("/root/hwapp")
for _import_root in (_LOCAL_APP_ROOT, _REMOTE_APP_ROOT):
    if _import_root is None:
        continue
    _import_root_text = str(_import_root)
    if _import_root_text not in sys.path:
        sys.path.insert(0, _import_root_text)

import modal

from ai.modal.common import (
    EVIDENCE,
    EXAMINEE,
    GPU,
    MODEL_ID,
    NONCE,
    PHASE_FILE,
    RESULTS,
    SEED,
    TAG,
    app,
    image,
    secret,
    set_phase,
    volume_data,
    volume_results,
)


ROOT = Path("/root/hwapp")
DATA_DIR = ROOT / "ai" / "data"
TRAIN_DIR = Path(RESULTS) / "train"
SERVING_DIR = Path(RESULTS) / "serving"
QUALITY_DIR = Path(RESULTS) / "quality"
HIDDEN_MANIFEST = Path("/data/hidden_eval_p05/manifest.csv")
HIDDEN_INPUTS = Path("/data/hidden_eval_p05")
RECORDER_SOURCE = Path("/data/t0_kit/recorder.py")
RECORDER_SHA256 = "954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a"
RESULT_VOLUME_DIR = Path("/vol/hw-results") / TAG
ASKPASS_PATH = Path("/tmp/hw-git-askpass")
REPO_URL = "https://github.com/Thanarat-DS/cwn-id24-track-b.git"
RUNTIME_ROOT = Path("/tmp/supporttriage-runtime")
RUNTIME_VLLM_SCRIPT = RUNTIME_ROOT / "ai" / "serve" / "launch_vllm_2gpu.sh"
# run_loadgen.py replaces this file to switch between C1, C2 and C3.
RUNTIME_NGINX_ACTIVE = RUNTIME_ROOT / "ai" / "serve" / "nginx_active.conf"
CONTROL_PORT = 9000
AI_PORT = 8080
MAX_FRAME_BYTES = 20 * 1024 * 1024
DATASET_CSV = "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
SESSION_TIMEOUT_SECONDS = 6 * 60 * 60
TEARDOWN_RESERVE_SECONDS = 10 * 60
FAILOVER_RESERVE_SECONDS = 10 * 60
LOAD_MODE_RESERVE_SECONDS = 20 * 60
MAX_STAGE_ATTEMPTS = 3
REPAIR_WAIT_SECONDS = 20 * 60
STALL_SECONDS = 6 * 60
_PIPELINE_DEADLINE: float | None = None
_REPAIR_GATE: AdvanceGate | None = None
_SESSION_LOG_DIR = Path("/root/hw/logs")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _run_checked(
    command: list[str],
    *,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run setup/git commands without echoing output that may contain credentials."""
    result = subprocess.run(
        command,
        cwd=str(cwd) if cwd else None,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Command failed ({Path(command[0]).name}, exit={result.returncode})")
    return result


def _run_logged(label: str, command: list[str], *, reserve_after: float = 0, **options: Any) -> None:
    """Run one stage. When it fails, keep the machine and wait for a repair instead of losing the rental:
    fix the cause with `modal container exec`, then POST /advance to run the same stage again."""
    for attempt in range(1, MAX_STAGE_ATTEMPTS + 1):
        try:
            return _run_once(label, command, reserve_after=reserve_after, **options)
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            if _REPAIR_GATE is None or attempt == MAX_STAGE_ATTEMPTS:
                raise
            log = (_SESSION_LOG_DIR / "pipeline.log").read_text(encoding="utf-8", errors="replace")
            print(f"STAGE FAILED: {label} (attempt {attempt}): {type(exc).__name__}", flush=True)
            print("\n".join(log.splitlines()[-40:]), flush=True)
            latest = _PIPELINE_DEADLINE - TEARDOWN_RESERVE_SECONDS - reserve_after
            _REPAIR_GATE.wait(f"repair {label}", min(time.monotonic() + REPAIR_WAIT_SECONDS, latest))


def _wait_with_progress(process: subprocess.Popen[Any], timeout: float | None, progress: tuple[Path, ...]) -> int:
    """Like process.wait(), but gives up when none of the progress files changes for STALL_SECONDS."""
    started = time.monotonic()
    seen: list[tuple[int, int] | None] = []
    moved_at = started
    while True:
        try:
            return process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            now = time.monotonic()
            if timeout is not None and now - started >= timeout:
                raise
            if not progress:
                continue
            state = [(p.stat().st_size, p.stat().st_mtime_ns) if p.exists() else None for p in progress]
            if state != seen:
                seen, moved_at = state, now
            elif now - moved_at >= STALL_SECONDS:
                raise RuntimeError(f"no progress for {STALL_SECONDS} s") from None


def _run_once(
    label: str,
    command: list[str],
    *,
    env: dict[str, str],
    timeout: float | None = None,
    reserve_after: float = 0,
    progress: tuple[Path, ...] = (),
) -> None:
    """Run a pipeline command while preserving time for later stages and teardown."""
    log_path = _SESSION_LOG_DIR / "pipeline.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    effective_timeout = timeout
    if _PIPELINE_DEADLINE is not None:
        remaining = _PIPELINE_DEADLINE - time.monotonic() - TEARDOWN_RESERVE_SECONDS - reserve_after
        if remaining <= 0:
            raise TimeoutError(f"Session budget exhausted before {label}; teardown time is reserved")
        effective_timeout = remaining if timeout is None else min(timeout, remaining)
    with log_path.open("a", encoding="utf-8", buffering=1) as log:
        log.write(f"\n[{_utc_now()}] tag={TAG} BEGIN {label}\n")
        process = subprocess.Popen(
            command,
            cwd=str(ROOT),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = _wait_with_progress(process, effective_timeout, progress)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    process.kill()
                process.wait()
            raise
        log.write(f"[{_utc_now()}] tag={TAG} END {label} exit={code}\n")
        if code:
            raise RuntimeError(f"{label} failed (exit={code}); see {log_path}")


def _git_env(token: str) -> dict[str, str]:
    ASKPASS_PATH.write_text(
        "#!/bin/sh\n"
        "case \"$1\" in\n"
        "  *Username*) printf '%s\\n' 'x-access-token' ;;\n"
        "  *Password*) printf '%s\\n' \"$GH_EVIDENCE_TOKEN\" ;;\n"
        "  *) printf '%s\\n' \"$GH_EVIDENCE_TOKEN\" ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    ASKPASS_PATH.chmod(0o700)
    return {
        **os.environ,
        "GH_EVIDENCE_TOKEN": token,
        "GIT_ASKPASS": str(ASKPASS_PATH),
        "GIT_ASKPASS_REQUIRE": "force",
        "GIT_TERMINAL_PROMPT": "0",
    }


def _clone_evidence_repo(git_env: dict[str, str]) -> Path:
    evidence = Path(EVIDENCE)
    if evidence.exists():
        raise RuntimeError(f"Evidence checkout already exists: {evidence}")
    probe = subprocess.run(
        ["git", "ls-remote", "--exit-code", "--heads", REPO_URL, "refs/heads/evidence-live"],
        env=git_env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=90,
    )
    if probe.returncode == 0 and probe.stdout.strip():
        _run_checked(
            ["git", "clone", "--single-branch", "--branch", "evidence-live", REPO_URL, str(evidence)],
            env=git_env,
            timeout=180,
        )
    elif probe.returncode in (0, 2):
        _run_checked(["git", "clone", "--no-checkout", REPO_URL, str(evidence)], env=git_env, timeout=180)
        _run_checked(["git", "-C", str(evidence), "checkout", "--orphan", "evidence-live"], env=git_env)
        _run_checked(["git", "-C", str(evidence), "read-tree", "--empty"], env=git_env)
        _run_checked(["git", "-C", str(evidence), "clean", "-fdx"], env=git_env)
    else:
        raise RuntimeError(f"Could not inspect evidence-live branch (git exit={probe.returncode})")
    return evidence


def _start_recorder(git_env: dict[str, str], instance_id: str) -> subprocess.Popen[bytes]:
    source_hash = hashlib.sha256(RECORDER_SOURCE.read_bytes()).hexdigest()
    if source_hash != RECORDER_SHA256:
        raise RuntimeError(f"Recorder SHA-256 mismatch: {source_hash}")
    recorder_path = Path(EVIDENCE) / "recorder.py"
    shutil.copyfile(RECORDER_SOURCE, recorder_path)
    copied_hash = hashlib.sha256(recorder_path.read_bytes()).hexdigest()
    if copied_hash != RECORDER_SHA256:
        raise RuntimeError(f"Copied recorder SHA-256 mismatch: {copied_hash}")
    recorder_log = Path.home() / "recorder.log"
    stream = recorder_log.open("ab", buffering=0)
    process = subprocess.Popen(
        [
            sys.executable,
            str(recorder_path),
            "--nonce",
            NONCE,
            "--examinee",
            EXAMINEE,
            "--repo",
            str(EVIDENCE),
            "--watch",
            RESULTS,
            "--phase-file",
            PHASE_FILE,
            "--instance-id",
            instance_id,
        ],
        cwd=str(EVIDENCE),
        env=git_env,
        stdin=subprocess.DEVNULL,
        stdout=stream,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    stream.close()
    heartbeat = Path(EVIDENCE) / "evidence" / "live" / "heartbeat.jsonl"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if heartbeat.is_file() and heartbeat.stat().st_size:
            return process
        if process.poll() is not None:
            raise RuntimeError(f"Recorder exited early (exit={process.returncode}); see {recorder_log}")
        time.sleep(0.25)
    raise RuntimeError(f"Recorder did not write its first heartbeat; see {recorder_log}")


def _write_nginx_key(api_key: str) -> None:
    include_path = Path("/root/hw/secrets/ai_key.conf")
    include_path.parent.mkdir(parents=True, exist_ok=True)
    include_path.write_text(
        "map $http_authorization $ai_key_valid {\n"
        "    default 0;\n"
        f'    "Bearer {api_key}" 1;\n'
        "}\n",
        encoding="utf-8",
    )
    include_path.chmod(0o600)


def _download_pinned_dataset() -> str:
    """Use B04's recorded dataset revision despite make_split checking live main."""
    source_split = json.loads((DATA_DIR / "split.json").read_text(encoding="utf-8"))
    revision = str(source_split["revision"])
    cache = Path("/data/hf/datasets")
    cache.mkdir(parents=True, exist_ok=True)
    destination = cache / DATASET_CSV
    temporary = destination.with_suffix(destination.suffix + ".part")
    url = (
        "https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/"
        f"resolve/{revision}/{DATASET_CSV}"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "SupportTriage-M1/1.0"})
    with urllib.request.urlopen(request, timeout=300) as response, temporary.open("wb") as output:
        shutil.copyfileobj(response, output)
    temporary.replace(destination)
    return revision


def _verify_generated_split(revision: str) -> None:
    expected = json.loads((DATA_DIR / "split.json").read_text(encoding="utf-8"))
    generated_path = TRAIN_DIR / "split.json"
    generated = json.loads(generated_path.read_text(encoding="utf-8"))
    for field in ("nonce", "seed", "dataset", "train", "val"):
        if generated.get(field) != expected.get(field):
            raise RuntimeError(f"M1 split differs from B04 for field {field}")
    generated["revision"] = revision
    generated_path.write_text(json.dumps(generated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    card_path = TRAIN_DIR / "DATA-CARD.md"
    card = card_path.read_text(encoding="utf-8")
    card, substitutions = re.subn(r"revision `[^`]+`", f"revision `{revision}`", card, count=1)
    if substitutions != 1:
        raise RuntimeError("Could not pin the M1 DATA-CARD revision to B04")
    card_path.write_text(card, encoding="utf-8")


class AdvanceGate:
    """Allow one /advance call only while the named stage is actually waiting."""

    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._closed = False
        self._active_label: str | None = None
        self._released = False

    def advance(self) -> str | None:
        with self._condition:
            if self._closed or self._active_label is None or self._released:
                return None
            label = self._active_label
            self._released = True
            self._condition.notify_all()
            return label

    def wait(self, label: str, deadline: float) -> None:
        with self._condition:
            if self._active_label is not None:
                raise RuntimeError(f"Gate '{self._active_label}' is already active")
            self._active_label = label
            self._released = False
        print(f"Waiting at gate '{label}'. POST /advance when ready.", flush=True)
        with self._condition:
            while not self._released and not self._closed:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._active_label = None
                    raise TimeoutError(f"Gate '{label}' deadline reached; starting teardown")
                self._condition.wait(timeout=min(5, remaining))
            if self._closed:
                raise RuntimeError(f"Gate '{label}' closed during teardown")
            self._active_label = None
            self._released = False
        print(f"Gate '{label}' released.", flush=True)

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()


class PipelineStatus:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.eval_split: str | None = None
        self.eval_model: str | None = None
        self.eval_log_offset = 0
        self.eval_results: dict[str, dict[str, Any]] = {
            "baseline": {"done": 0, "errors": 0, "upstreams": {}},
            "trained": {"done": 0, "errors": 0, "upstreams": {}},
        }

    def begin_eval(self, split: str, model: str) -> None:
        access_log = SERVING_DIR / "nginx_access.log"
        try:
            offset = access_log.stat().st_size
        except OSError:
            offset = 0
        with self._lock:
            if self.eval_split != split:
                self.eval_results = {
                    "baseline": {"done": 0, "errors": 0, "upstreams": {}},
                    "trained": {"done": 0, "errors": 0, "upstreams": {}},
                }
            self.eval_split = split
            self.eval_model = model
            self.eval_log_offset = offset
            self.eval_results[model] = {"done": 0, "errors": 0, "upstreams": {}}

    def finish_eval_model(self) -> None:
        with self._lock:
            self._update_active_eval_locked()
            self.eval_model = None

    def clear_eval(self) -> None:
        with self._lock:
            self.eval_split = None
            self.eval_model = None

    def _update_active_eval_locked(self) -> None:
        model = self.eval_model
        if model is None:
            return
        result: dict[str, Any] = {"done": 0, "errors": 0, "upstreams": {}}
        try:
            with (SERVING_DIR / "nginx_access.log").open("rb") as stream:
                stream.seek(self.eval_log_offset)
                for raw_line in stream:
                    fields = raw_line.decode("utf-8", errors="replace").rstrip("\r\n").split("|")
                    if len(fields) < 9 or fields[7] != "/v1/chat/completions":
                        continue
                    result["done"] += 1
                    if fields[5] != "200":
                        result["errors"] += 1
                    for upstream in fields[2].split(","):
                        upstream = upstream.strip()
                        if upstream and upstream != "-":
                            result["upstreams"][upstream] = result["upstreams"].get(upstream, 0) + 1
        except OSError:
            pass
        self.eval_results[model] = result

    @staticmethod
    def _tail_csv(path: Path, limit: int = 20) -> list[dict[str, str]]:
        if not path.is_file():
            return []
        try:
            with path.open(encoding="utf-8", newline="") as stream:
                return list(deque(csv.DictReader(stream), maxlen=limit))
        except (OSError, csv.Error):
            return []

    @staticmethod
    def _gpu_rows() -> list[dict[str, Any]]:
        query = "index,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"
        try:
            result = subprocess.run(
                ["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return []
        rows: list[dict[str, Any]] = []
        for line in result.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 6:
                continue

            def number(value: str) -> float | None:
                try:
                    return float(value)
                except ValueError:
                    return None

            index_value = number(parts[0])
            if index_value is None:
                continue
            rows.append(
                {
                    "index": int(index_value),
                    "util": number(parts[1]),
                    "mem_used": number(parts[2]),
                    "mem_total": number(parts[3]),
                    "temp": number(parts[4]),
                    "power": number(parts[5]),
                }
            )
        return rows

    @staticmethod
    def _evidence_sha() -> str | None:
        try:
            result = subprocess.run(
                ["git", "-C", EVIDENCE, "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                timeout=3,
                check=True,
            )
            return result.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None

    def _eval_progress(self) -> dict[str, Any]:
        with self._lock:
            self._update_active_eval_locked()
            split = self.eval_split
            progress = json.loads(json.dumps(self.eval_results))
        if split == "val":
            try:
                total = len(json.loads((TRAIN_DIR / "split.json").read_text(encoding="utf-8"))["val"])
            except (OSError, KeyError, json.JSONDecodeError, TypeError):
                total = 0
        elif split == "hidden":
            try:
                with HIDDEN_MANIFEST.open(encoding="utf-8", newline="") as stream:
                    total = max(0, sum(1 for _ in csv.DictReader(stream)))
            except OSError:
                total = 0
        else:
            total = 0
        progress["total"] = total
        return progress

    def snapshot(self) -> dict[str, Any]:
        try:
            phase = Path(PHASE_FILE).read_text(encoding="utf-8").strip() or "unknown"
        except OSError:
            phase = "unknown"
        return {
            "utc": _utc_now(),
            "phase": phase,
            "nonce": NONCE,
            "tag": TAG,
            "evidence_sha": self._evidence_sha(),
            "gpus": self._gpu_rows(),
            "train_log": self._tail_csv(TRAIN_DIR / "train-log.csv"),
            "val_log": self._tail_csv(TRAIN_DIR / "val-log.csv"),
            "eval_progress": self._eval_progress(),
        }


def _metrics_handler(status: PipelineStatus, gate: AdvanceGate, control_token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "SupportTriageMetrics/1.0"

        def _send_json(self, code: int, value: dict[str, Any]) -> None:
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self) -> bool:
            candidate = self.headers.get("X-Control-Token", "")
            if hmac.compare_digest(candidate, control_token):
                return True
            self._send_json(403, {"error": "invalid control token"})
            return False

        def do_GET(self) -> None:  # noqa: N802
            if urlparse(self.path).path != "/metrics":
                self._send_json(404, {"error": "not found"})
                return
            self._send_json(200, status.snapshot())

        def do_POST(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            parsed = urlparse(self.path)
            if parsed.path == "/advance":
                accepted = gate.advance()
                self._send_json(200 if accepted else 409, {"advanced": accepted})
                return
            if parsed.path != "/frame":
                self._send_json(404, {"error": "not found"})
                return
            name = parse_qs(parsed.query).get("name", [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]+_[0-9]{4}\.jpg", name):
                self._send_json(400, {"error": "name must match <phase>_NNNN.jpg"})
                return
            current = Path(PHASE_FILE).read_text(encoding="utf-8").strip()
            if name.rsplit("_", 1)[0] != current:  # K15: a frame belongs to the phase it is named after
                self._send_json(409, {"error": f"phase is {current}, frame name is {name}"})
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "invalid Content-Length"})
                return
            if content_length < 4 or content_length > MAX_FRAME_BYTES:
                self._send_json(413, {"error": "JPEG size is outside the accepted limit"})
                return
            content = self.rfile.read(content_length)
            if len(content) != content_length or not content.startswith(b"\xff\xd8"):
                self._send_json(400, {"error": "body must be a complete JPEG"})
                return
            frames = Path(EVIDENCE) / "evidence" / "live" / "timelapse" / "frames"
            frames.mkdir(parents=True, exist_ok=True)
            final_path = frames / name
            if final_path.exists():
                self._send_json(409, {"error": "frame already exists"})
                return
            temp_path = frames / f".{name}.{secrets.token_hex(8)}.tmp"
            try:
                temp_path.write_bytes(content)
                # Publish atomically without replacing an existing frame, including
                # when two capture clients race to submit the same name.
                try:
                    os.link(temp_path, final_path)
                except FileExistsError:
                    self._send_json(409, {"error": "frame already exists"})
                    return
            finally:
                temp_path.unlink(missing_ok=True)
            self._send_json(
                200,
                {"saved": str(final_path), "sha256": hashlib.sha256(content).hexdigest()},
            )

        def log_message(self, _format: str, *_args: Any) -> None:
            return

    return Handler


def _assert_gpus_idle(label: str, wait_seconds: float = 90) -> None:
    """Wait for both GPUs to become idle: utilization lags a few seconds behind process exit."""
    deadline = time.monotonic() + wait_seconds
    while True:
        details = _gpu_activity(label)
        if not details:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError(f"GPUs are not idle {label}: {details}")
        time.sleep(3)


def _gpu_activity(label: str) -> str:
    query = ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"]
    try:
        rows = subprocess.check_output(query, text=True, timeout=15).strip().splitlines()
        processes = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
            text=True,
            timeout=15,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Cannot verify GPU state {label}: {exc}") from exc
    if len(rows) != 2:
        raise RuntimeError(f"Expected two L40S GPUs {label}, nvidia-smi reported {len(rows)}")
    busy: list[str] = []
    for index, row in enumerate(rows):
        util_s, memory_s = (part.strip() for part in row.split(",", 1))
        if float(util_s) > 5 or float(memory_s) > 1500:
            busy.append(f"GPU {index}: util={util_s}% memory={memory_s} MiB")
    return "; ".join(busy + ([f"compute processes: {processes}"] if processes else []))


def _assert_cuda_devices(env: dict[str, str]) -> None:
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import torch, sys; n=torch.cuda.device_count(); print(n); sys.exit(0 if n == 2 else 1)",
        ],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if probe.returncode != 0 or probe.stdout.strip().splitlines()[-1:] != ["2"]:
        detail = (probe.stdout + probe.stderr).strip()[-500:]
        raise RuntimeError(f"torch.cuda.device_count() must equal 2; probe said: {detail or 'no output'}")


def _prepare_runtime_app() -> None:
    """Make writable runtime copies and expose the NGINX listener to Modal.forward."""
    if RUNTIME_ROOT.exists():
        shutil.rmtree(RUNTIME_ROOT)
    RUNTIME_ROOT.mkdir(parents=True)
    shutil.copytree(ROOT / "ai", RUNTIME_ROOT / "ai")
    for config in ("nginx.conf", "nginx_c1.conf", "nginx_c2.conf"):
        path = RUNTIME_ROOT / "ai" / "serve" / config
        content = path.read_text(encoding="utf-8")
        content, count = re.subn(r"listen\s+127\.0\.0\.1:8080\s*;", "listen 0.0.0.0:8080;", content)
        if count != 1:
            raise RuntimeError(f"Expected one loopback API listener in runtime {config}, found {count}")
        path.write_text(content, encoding="utf-8")
        shutil.copyfile(path, SERVING_DIR / config)  # C3 evidence: the configs NGINX really loads
    shutil.copyfile(RUNTIME_ROOT / "ai" / "serve" / "nginx.conf", RUNTIME_NGINX_ACTIVE)


def _write_modal_record(name: str, instance_id: str, timestamp: str) -> None:
    live = Path(EVIDENCE) / "evidence" / "live"
    live.mkdir(parents=True, exist_ok=True)
    record = {
        "provider": "modal",
        "app": TAG,
        "tag": TAG,
        "nonce": NONCE,
        "instance_id": instance_id,
        "gpu": GPU,
        "ts_utc": timestamp,
    }
    (live / name).write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _render_timelapse_videos() -> None:
    frames = Path(EVIDENCE) / "evidence" / "live" / "timelapse" / "frames"
    output_dir = frames.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    for phase in ("train", "eval"):
        paths = sorted(frames.glob(f"{phase}_[0-9][0-9][0-9][0-9].jpg"))
        if not paths:
            raise RuntimeError(f"Missing {phase} timelapse frames; cannot create {phase}.mp4")
        if len(paths) > 180:
            raise RuntimeError(f"Too many {phase} timelapse frames ({len(paths)}; maximum is 180)")
        expected = [f"{phase}_{index:04d}.jpg" for index in range(1, len(paths) + 1)]
        if [path.name for path in paths] != expected:
            raise RuntimeError(f"{phase} timelapse frames must be numbered contiguously from 0001")
        output = output_dir / f"{phase}.mp4"

        def encode(width: int, crf: int) -> None:
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", "1", "-start_number", "1", "-i",
                    str(frames / f"{phase}_%04d.jpg"),
                    "-vf", f"scale={width}:-2", "-frames:v", "180",
                    "-c:v", "libx264", "-crf", str(crf), "-preset", "slow",
                    "-pix_fmt", "yuv420p", str(output),
                ],
                check=True,
                timeout=600,
            )

        encode(1280, 28)
        if output.stat().st_size > 10 * 1024 * 1024:
            encode(960, 32)
        if output.stat().st_size > 10 * 1024 * 1024:
            raise RuntimeError(f"{phase}.mp4 exceeds the 10 MB evidence limit")


def _serving_env(api_key: str, git_env: dict[str, str]) -> dict[str, str]:
    return {
        **git_env,
        "AI_API_KEY": api_key,
        "MODEL_ID": MODEL_ID,
        "ADAPTER_DIR": str(TRAIN_DIR / "weights" / "adapter"),
        "MAX_NUM_SEQS": "64",
        "MAX_MODEL_LEN": "2048",
        "GPU_MEMORY_UTILIZATION": "0.90",
        "MAX_LORA_RANK": "16",
        "SEED": str(SEED),
        "SERVING_DIR": str(SERVING_DIR),
        "VLLM_LOG_DIR": str(_SESSION_LOG_DIR / "vllm"),
        "PID_DIR": str(_SESSION_LOG_DIR / "run" / "serving"),
        "STARTUP_TIMEOUT": "900",
    }


def _start_serving(env: dict[str, str]) -> None:
    _run_logged("launch vLLM c3", ["bash", str(RUNTIME_VLLM_SCRIPT), "c3"], env=env, timeout=1200)
    _run_logged("validate NGINX config", ["nginx", "-t", "-c", str(RUNTIME_NGINX_ACTIVE)], env=env, timeout=30)
    _run_logged("start NGINX c3", ["nginx", "-c", str(RUNTIME_NGINX_ACTIVE)], env=env, timeout=30)


def _stop_process_group(pid_file: Path) -> None:
    try:
        pid_text = pid_file.read_text(encoding="utf-8").strip()
    except OSError:
        return
    if not pid_text.isdigit():
        pid_file.unlink(missing_ok=True)
        return
    pid = int(pid_text)
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pid_file.unlink(missing_ok=True)
            return
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
        time.sleep(1)
    else:
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    pid_file.unlink(missing_ok=True)


def _stop_nginx(env: dict[str, str]) -> None:
    subprocess.run(
        ["nginx", "-s", "quit", "-c", str(RUNTIME_NGINX_ACTIVE)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=20,
    )


def _copy_results_to_volume() -> None:
    result_root = Path(RESULTS)
    result_root.mkdir(parents=True, exist_ok=True)
    result_volume_dir = RESULT_VOLUME_DIR
    result_volume_dir.mkdir(parents=True, exist_ok=True)
    destination = result_volume_dir / "results"
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for source in result_root.iterdir():
        target = destination / source.name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, target)
    # Stage logs stay outside results/, so a failed run can be explained after the machine is gone.
    shutil.rmtree(result_volume_dir / "logs", ignore_errors=True)
    shutil.copytree(_SESSION_LOG_DIR, result_volume_dir / "logs", ignore=shutil.ignore_patterns("run"))
    archive = TRAIN_DIR / "weights" / "adapter.tar.gz"
    if archive.is_file():
        shutil.copy2(archive, result_volume_dir / "adapter.tar.gz")
    else:
        (result_volume_dir / "adapter.tar.gz").unlink(missing_ok=True)


def _stop_recorder(process: subprocess.Popen[bytes] | None) -> None:
    if process is None:
        return
    if process.poll() is None:
        process.send_signal(signal.SIGTERM)
    try:
        code = process.wait(timeout=300)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Recorder did not finish its SIGTERM final push within 300 seconds") from exc
    log_text = (Path.home() / "recorder.log").read_text(encoding="utf-8", errors="replace")
    if "exit on signal 15 final_push=ok" not in log_text:
        raise RuntimeError(f"Recorder did not report final_push=ok (exit={code})")


@app.function(
    image=image,
    gpu=GPU,
    cpu=8.0,  # one training process, then two vLLM servers: the Modal defaults are too small
    memory=65536,
    timeout=6 * 60 * 60,
    volumes={"/data": volume_data, "/vol/hw-results": volume_results},
    secrets=[secret],
)
def supporttriage_session() -> None:
    """Run the entire six-stage session in one Modal L40S x2 container."""
    global _PIPELINE_DEADLINE, _REPAIR_GATE, _SESSION_LOG_DIR
    session_started = time.monotonic()
    _PIPELINE_DEADLINE = session_started + SESSION_TIMEOUT_SECONDS
    results_path = Path(RESULTS)
    if results_path.exists():
        for existing in results_path.iterdir():
            if existing.is_dir():
                shutil.rmtree(existing)
            else:
                existing.unlink()
    results_path.mkdir(parents=True, exist_ok=True)
    set_phase("setup")

    gh_token = os.environ.get("GH_EVIDENCE_TOKEN", "")
    if not gh_token:
        raise RuntimeError("Modal Secret 'gh-evidence' must provide GH_EVIDENCE_TOKEN")
    instance_id = os.environ.get("MODAL_TASK_ID", "")
    if not instance_id:
        raise RuntimeError("MODAL_TASK_ID is missing from the Modal container environment")
    _SESSION_LOG_DIR = Path("/root/hw/logs") / instance_id
    _SESSION_LOG_DIR.mkdir(parents=True, exist_ok=True)
    stale_evidence = Path(EVIDENCE)
    if stale_evidence.exists():
        shutil.rmtree(stale_evidence)
    (Path.home() / "recorder.log").unlink(missing_ok=True)
    git_env = _git_env(gh_token)
    recorder: subprocess.Popen[bytes] | None = None
    metrics_server: ThreadingHTTPServer | None = None
    gate = _REPAIR_GATE = AdvanceGate()
    pipeline_status = PipelineStatus()
    control_token = secrets.token_urlsafe(32)
    api_key = secrets.token_urlsafe(32)
    instance_started_at = _utc_now()
    serving_started = False
    pipeline_completed = False
    # Keep the GitHub credential only in git/recorder subprocesses.
    runtime_base = {key: value for key, value in os.environ.items() if key != "GH_EVIDENCE_TOKEN"}
    runtime_env = _serving_env(api_key, runtime_base)
    teardown_errors: list[str] = []

    try:
        _clone_evidence_repo(git_env)
        recorder = _start_recorder(git_env, instance_id)
        (Path(EVIDENCE) / "evidence" / "live" / "TAG").write_text(f"{TAG}\n", encoding="utf-8")
        _write_modal_record("modal_instance_start.json", instance_id, instance_started_at)

        _write_nginx_key(api_key)
        metrics_server = ThreadingHTTPServer(
            ("0.0.0.0", CONTROL_PORT), _metrics_handler(pipeline_status, gate, control_token)
        )
        metrics_server.daemon_threads = True
        metrics_thread = threading.Thread(target=metrics_server.serve_forever, name="metrics-http", daemon=True)
        metrics_thread.start()

        with modal.forward(CONTROL_PORT) as control_tunnel, modal.forward(AI_PORT) as api_tunnel:
            print(f"Metrics URL: {control_tunnel.url}/metrics", flush=True)
            print(f"AI API URL: {api_tunnel.url}/v1/chat/completions", flush=True)
            print(f"X-Control-Token: {control_token}", flush=True)
            print(f"AI_API_KEY={api_key}", flush=True)
            print("Use `modal run --detach ai/modal/session.py` to keep the remote session running if the client disconnects.", flush=True)

            _assert_cuda_devices(runtime_env)

            _run_logged(
                "download Qwen base model into HF_HOME",
                [
                    sys.executable,
                    "-c",
                    "from huggingface_hub import snapshot_download; "
                    f"snapshot_download(repo_id={MODEL_ID!r})",
                ],
                env=runtime_env,
                timeout=3600,
            )
            dataset_revision = _download_pinned_dataset()
            _run_logged(
                "M1 make split",
                [
                    sys.executable,
                    str(DATA_DIR / "make_split.py"),
                    "--out",
                    str(TRAIN_DIR),
                    "--hidden-manifest",
                    str(HIDDEN_MANIFEST),
                    "--cache",
                    "/data/hf/datasets",
                ],
                env=runtime_env,
                timeout=1800,
            )
            _verify_generated_split(dataset_revision)
            volume_data.commit()

            set_phase("train")
            _assert_gpus_idle("before train")
            _run_logged(
                "train Qwen3-4B LoRA",
                [
                    sys.executable,
                    str(ROOT / "ai" / "train" / "train_qwen.py"),
                    "--nonce",
                    NONCE,
                    "--tag",
                    TAG,
                    "--base-model",
                    MODEL_ID,
                    "--method",
                    "lora",
                    "--train-jsonl",
                    str(TRAIN_DIR / "train.jsonl"),
                    "--val-jsonl",
                    str(TRAIN_DIR / "val.jsonl"),
                    "--out-dir",
                    str(TRAIN_DIR),
                    "--epochs",
                    "2",
                    "--batch-size",
                    "8",
                    "--grad-accum",
                    "4",
                    "--lr",
                    "0.0002",
                    "--lora-rank",
                    "16",
                    "--max-len",
                    "640",
                    "--max-minutes",
                    "52",
                ],
                env={**runtime_env, "CUDA_VISIBLE_DEVICES": "0"},
                timeout=60 * 60,
                progress=(TRAIN_DIR / "train-log.csv", TRAIN_DIR / "val-log.csv", TRAIN_DIR / "model-card.json"),
            )
            _assert_gpus_idle("after train")

            set_phase("eval")
            SERVING_DIR.mkdir(parents=True, exist_ok=True)
            QUALITY_DIR.mkdir(parents=True, exist_ok=True)
            _prepare_runtime_app()
            serving_started = True
            _start_serving(runtime_env)

            for model in ("baseline", "trained"):
                pipeline_status.begin_eval("val", model)
                try:
                    _run_logged(
                        f"validation eval {model}",
                        [
                            sys.executable,
                            str(ROOT / "ai" / "eval" / "run_eval.py"),
                            "--split",
                            "val",
                            "--model",
                            model,
                            "--tag",
                            TAG,
                            "--nonce",
                            NONCE,
                            "--data-dir",
                            str(TRAIN_DIR),
                            "--results-dir",
                            RESULTS,
                        ],
                        env=runtime_env,
                        timeout=3600,
                    )
                finally:
                    pipeline_status.finish_eval_model()
            # M3/M4a require one validation JSONL with both models. Keep the
            # baseline rows first, followed by trained rows, while still in eval.
            validation_predictions = TRAIN_DIR / "val_predictions.jsonl"
            with validation_predictions.open("w", encoding="utf-8", newline="\n") as combined:
                for model in ("baseline", "trained"):
                    source = TRAIN_DIR / f"val_predictions_{model}.jsonl"
                    if not source.is_file():
                        raise RuntimeError(f"Missing validation predictions for {model}: {source}")
                    with source.open("r", encoding="utf-8") as predictions:
                        shutil.copyfileobj(predictions, combined)
            _run_logged(
                "compare validation predictions",
                [
                    sys.executable,
                    str(ROOT / "ai" / "eval" / "compare.py"),
                    "--results-dir",
                    RESULTS,
                    "--out",
                    str(RESULT_VOLUME_DIR / "COMPARE.draft.md"),
                ],
                env=runtime_env,
                timeout=300,
            )

            for model in ("baseline", "trained"):
                pipeline_status.begin_eval("hidden", model)
                try:
                    _run_logged(
                        f"hidden eval {model}",
                        [
                            sys.executable,
                            str(ROOT / "ai" / "eval" / "run_eval.py"),
                            "--split",
                            "hidden",
                            "--model",
                            model,
                            "--tag",
                            TAG,
                            "--nonce",
                            NONCE,
                            "--data-dir",
                            str(TRAIN_DIR),
                            "--manifest",
                            str(HIDDEN_MANIFEST),
                            "--input-dir",
                            str(HIDDEN_INPUTS),
                            "--results-dir",
                            RESULTS,
                        ],
                        env=runtime_env,
                        timeout=3600,
                    )
                finally:
                    pipeline_status.finish_eval_model()
            pipeline_status.clear_eval()

            set_phase("serve")
            print("Serving is ready for C1. Finish the web check, then POST /advance.", flush=True)
            serve_deadline = (
                _PIPELINE_DEADLINE
                - TEARDOWN_RESERVE_SECONDS
                - FAILOVER_RESERVE_SECONDS
                - 3 * LOAD_MODE_RESERVE_SECONDS
            )
            gate.wait("serve / C1", serve_deadline)

            set_phase("load")
            modes = ("c1", "c2", "c3")
            for index, mode in enumerate(modes):
                reserve_after = (len(modes) - index - 1) * LOAD_MODE_RESERVE_SECONDS + FAILOVER_RESERVE_SECONDS
                _run_logged(
                    f"loadgen {mode}",
                    [
                        sys.executable,
                        str(RUNTIME_ROOT / "ai" / "loadgen" / "run_loadgen.py"),
                        "--mode",
                        mode,
                        "--nonce",
                        NONCE,
                        "--tag",
                        TAG,
                        "--manifest",
                        str(HIDDEN_MANIFEST),
                        "--input-dir",
                        str(HIDDEN_INPUTS),
                        "--out-dir",
                        str(SERVING_DIR),
                    ],
                    env=runtime_env,
                    timeout=3 * 60 * 60,
                    reserve_after=reserve_after,
                )

            # Before failover, so a failover problem cannot cost the videos; a video problem is
            # reported at teardown and does not cost the failover.
            try:
                _render_timelapse_videos()
            except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                teardown_errors.append(f"timelapse MP4: {type(exc).__name__}: {exc}")
            print("C1, C2, C3 load measurements are complete. POST /advance to begin C4 failover.", flush=True)
            gate.wait(
                "failover",
                _PIPELINE_DEADLINE - TEARDOWN_RESERVE_SECONDS - FAILOVER_RESERVE_SECONDS,
            )
            set_phase("failover")
            _run_logged(
                "C4 failover",
                [
                    sys.executable,
                    str(RUNTIME_ROOT / "ai" / "loadgen" / "run_failover.py"),
                    "--nonce",
                    NONCE,
                    "--tag",
                    TAG,
                    "--manifest",
                    str(HIDDEN_MANIFEST),
                    "--input-dir",
                    str(HIDDEN_INPUTS),
                    "--out-dir",
                    str(SERVING_DIR),
                ],
                env=runtime_env,
                timeout=600,
            )
            pipeline_completed = True
    finally:
        gate.close()
        set_phase("teardown")
        if recorder is not None:
            try:
                _write_modal_record("modal_instance_end.json", instance_id, _utc_now())
            except BaseException as exc:
                teardown_errors.append(f"Modal end record: {type(exc).__name__}: {exc}")
        if not pipeline_completed:
            print("Pipeline did not complete all stages.", file=sys.stderr, flush=True)
        time.sleep(1)
        pid_dir = Path(runtime_env["PID_DIR"])
        for pid_file in (
            pid_dir / "vllm_8001.pid",
            pid_dir / "vllm_8002.pid",
        ):
            try:
                _stop_process_group(pid_file)
            except BaseException as exc:  # teardown continues so recorder can still finalize
                teardown_errors.append(f"service stop {pid_file.name}: {type(exc).__name__}: {exc}")
        if serving_started:
            try:
                _stop_nginx(runtime_env)
            except BaseException as exc:
                teardown_errors.append(f"NGINX stop: {type(exc).__name__}: {exc}")
        Path("/root/hw/secrets/ai_key.conf").unlink(missing_ok=True)
        try:
            _copy_results_to_volume()
            volume_results.commit()
        except BaseException as exc:
            teardown_errors.append(f"volume copy: {type(exc).__name__}: {exc}")
        try:
            _stop_recorder(recorder)
        except BaseException as exc:
            teardown_errors.append(f"recorder shutdown: {type(exc).__name__}: {exc}")
        if metrics_server is not None:
            metrics_server.shutdown()
            metrics_server.server_close()
        ASKPASS_PATH.unlink(missing_ok=True)
        if teardown_errors:
            for message in teardown_errors:
                print(f"TEARDOWN ERROR: {message}", file=sys.stderr, flush=True)
            if sys.exc_info()[0] is None:
                raise RuntimeError("; ".join(teardown_errors))


@app.local_entrypoint()
def main() -> None:
    print("Starting the single-container L40S x2 SupportTriage pipeline.", flush=True)
    print("Detach with: modal run --detach ai/modal/session.py", flush=True)
    print(f"After teardown, retrieve outputs with: modal volume get hw-results {TAG} ./supporttriage-results", flush=True)
    supporttriage_session.remote()
