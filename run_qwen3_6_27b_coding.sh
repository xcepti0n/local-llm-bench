#!/usr/bin/env bash
# run_qwen3_6_27b_coding.sh
# Benchmark run script for qwen3.6:27b-coding-nvfp4
#
# Architecture notes:
#   - Same base as Huihui-Qwen3.6-27B: 27.4B params, nvfp4 quant (~13.7 GB)
#   - Coding-focused fine-tune — expect better tool-call JSON, worse prose quality
#   - Same nvfp4 inline-think behaviour: <think> blocks appear in raw content stream
#     (param_benchmark.py strips them automatically)
#   - Same RAM limits: 64k ctx is the safe ceiling on 32GB
#
# RAM limits (model ~13.7 GB + KV cache q8_0):
#   ctx=16k  -> ~16 GB total  ✓
#   ctx=32k  -> ~18 GB total  ✓
#   ctx=64k  -> ~22 GB total  ✓
#   ctx=128k -> ~31 GB total  ✗ OOM risk on 32GB
#
# Usage:
#   ./run_qwen3_6_27b_coding.sh           # full sweep
#   ./run_qwen3_6_27b_coding.sh --quick   # 5-config validation

set -euo pipefail

MODEL="qwen3.6:27b-coding-nvfp4"
HOST="${OLLAMA_HOST:-http://localhost:11434}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$SCRIPT_DIR"

if ! curl -sf "$HOST/api/version" > /dev/null; then
  echo "ERROR: Ollama not reachable at $HOST"
  exit 1
fi

if ! curl -sf "$HOST/api/tags" | python3 -c \
  "import sys,json; m=[x['name'] for x in json.load(sys.stdin)['models']]; exit(0 if '$MODEL' in m else 1)"; then
  echo "ERROR: Model '$MODEL' not found. Run: ollama pull $MODEL"
  exit 1
fi

echo "============================================================"
echo "  Ollama Benchmark: $MODEL"
echo "  Host: $HOST"
echo "============================================================"

if [[ "${1:-}" == "--quick" ]]; then
  echo "  Mode: QUICK (5 configs × 2 prompts)"
  python3 param_benchmark.py \
    --model       "$MODEL" \
    --host        "$HOST" \
    --ctx         16384 32768 65536 \
    --temp        0.0 0.1 \
    --top-p       0.9 \
    --top-k       20 \
    --rep-pen     1.0 \
    --num-predict 512 \
    --think       off
else
  echo "  Mode: FULL SWEEP"
  echo "  ctx       : 16384 32768 65536"
  echo "  temp      : 0.0 0.1 0.6"
  echo "  top_p     : 0.8 0.9"
  echo "  top_k     : 20 40"
  echo "  rep_pen   : 1.0 1.1"
  echo "  num_predict: 512 1024"
  echo "  think     : off + on"
  echo "  NOTE: ctx>64k excluded — model weights ~14GB, 128k ctx risks OOM on 32GB"
  echo "============================================================"
  python3 param_benchmark.py \
    --model       "$MODEL" \
    --host        "$HOST" \
    --ctx         16384 32768 65536 \
    --temp        0.0 0.1 0.6 \
    --top-p       0.8 0.9 \
    --top-k       20 40 \
    --rep-pen     1.0 1.1 \
    --num-predict 512 1024 \
    --think       both
fi

echo ""
echo "  Updating README.md with run summary..."
python3 update_readme.py
