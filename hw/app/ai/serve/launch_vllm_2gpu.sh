#!/usr/bin/env bash
# Start the Track B vLLM replica(s), wait for their OpenAI model API, or stop GPU 1.
# Runtime inputs: MODEL_ID, ADAPTER_DIR, MAX_NUM_SEQS, GPU_MEMORY_UTILIZATION,
# MAX_MODEL_LEN, SEED, SERVING_DIR, VLLM_LOG_DIR, and STARTUP_TIMEOUT.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:-c3}"
MODEL_ID="${MODEL_ID:-Qwen/Qwen3-4B-Instruct-2507}"
ADAPTER_DIR="${ADAPTER_DIR:-/root/hw/results/train/adapter_out}"
MAX_NUM_SEQS="${MAX_NUM_SEQS:-64}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-2048}"
GPU_MEMORY_UTILIZATION="${GPU_MEMORY_UTILIZATION:-0.90}"
MAX_LORA_RANK="${MAX_LORA_RANK:-16}"
SEED="${SEED:-3087661545}"
SERVING_DIR="${SERVING_DIR:-/root/hw/results/serving}"
VLLM_LOG_DIR="${VLLM_LOG_DIR:-${SERVING_DIR}}"
PID_DIR="${PID_DIR:-/root/hw/run/serving}"
STARTUP_TIMEOUT="${STARTUP_TIMEOUT:-600}"

mkdir -p "$SERVING_DIR" "$VLLM_LOG_DIR" "$PID_DIR"

stop_group() {
  local pid_file="$1" grace="${2:-30}" pid
  if [[ -f "$pid_file" ]]; then
    pid="$(cat "$pid_file")"
    if [[ "$pid" =~ ^[0-9]+$ ]]; then
      # vLLM EngineCore/workers inherit the launched process group.
      kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
      for ((i = 0; i < grace; i++)); do
        kill -0 -- "-$pid" 2>/dev/null || break
        sleep 1
      done
      kill -KILL -- "-$pid" 2>/dev/null || true
    fi
    rm -f "$pid_file"
  fi
}

if [[ "$MODE" == "stop-gpu1" ]]; then
  # Short grace: the replica must be gone well before second 40 of the failover test.
  stop_group "$PID_DIR/vllm_8002.pid" 3
  # Clean up a stale/orphaned listener too, including EngineCore descendants.
  if command -v fuser >/dev/null 2>&1; then
    fuser -k -TERM 8002/tcp 2>/dev/null || true
    sleep 2
    fuser -k -KILL 8002/tcp 2>/dev/null || true
  fi
  exit 0
fi

case "$MODE" in c1|c2|c3|start-gpu1) ;; *) echo "Usage: $0 {c1|c2|c3|stop-gpu1|start-gpu1}" >&2; exit 2 ;; esac
if [[ ! -d "$ADAPTER_DIR" ]]; then
  echo "LoRA adapter directory not found: $ADAPTER_DIR" >&2
  exit 2
fi

[[ "$MODE" == start-gpu1 ]] || stop_group "$PID_DIR/vllm_8001.pid"
stop_group "$PID_DIR/vllm_8002.pid"

start_replica() {
  local gpu="$1" port="$2" seqs="$3"
  local pid_file="$PID_DIR/vllm_${port}.pid"  # separate line: "local" expands all its arguments first
  local log_file="$VLLM_LOG_DIR/vllm_${port}.log"
  # Use an array so paths and model identifiers remain single arguments.
  local -a command=(python3 -m vllm.entrypoints.openai.api_server
    --model "$MODEL_ID" --served-model-name baseline
    --enable-lora --lora-modules "trained=$ADAPTER_DIR"
    --max-lora-rank "$MAX_LORA_RANK" --max-model-len "$MAX_MODEL_LEN"
    --max-num-seqs "$seqs" --gpu-memory-utilization "$GPU_MEMORY_UTILIZATION"
    --enable-prefix-caching --dtype bfloat16 --seed "$SEED"
    --host 127.0.0.1 --port "$port")
  # Own compile cache per GPU: two replicas starting together once renamed each other's cache files and one died.
  setsid env CUDA_VISIBLE_DEVICES="$gpu" VLLM_CACHE_ROOT="${HOME:-/root}/.cache/vllm/gpu$gpu" "${command[@]}" >>"$log_file" 2>&1 &
  echo "$!" > "$pid_file"
}

seqs="$MAX_NUM_SEQS"
[[ "$MODE" != c1 ]] || seqs=1
[[ "$MODE" == start-gpu1 ]] || start_replica 0 8001 "$seqs"
if [[ "$MODE" == c3 || "$MODE" == start-gpu1 ]]; then
  start_replica 1 8002 "$MAX_NUM_SEQS"
fi

wait_ready() {
  local port="$1" deadline=$((SECONDS + STARTUP_TIMEOUT))
  until curl --silent --show-error --fail "http://127.0.0.1:${port}/v1/models" >/dev/null 2>&1; do
    if ! kill -0 "$(cat "$PID_DIR/vllm_${port}.pid")" 2>/dev/null; then
      echo "vLLM on port $port stopped while starting:" >&2
      tail -n 30 "$VLLM_LOG_DIR/vllm_${port}.log" >&2
      return 1
    fi
    if (( SECONDS >= deadline )); then
      echo "vLLM on port $port did not become ready; see $VLLM_LOG_DIR/vllm_${port}.log" >&2
      return 1
    fi
    sleep 2
  done
}
[[ "$MODE" == start-gpu1 ]] || wait_ready 8001
[[ "$MODE" != c3 && "$MODE" != start-gpu1 ]] || wait_ready 8002

echo "vLLM mode=$MODE ready (model=$MODEL_ID, trained adapter=$ADAPTER_DIR)"
