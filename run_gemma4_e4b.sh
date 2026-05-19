#!/usr/bin/env bash
# run_gemma4_e4b.sh
# Benchmark run script for gemma4:e4b — 24/7 agent config.
# 8B MoE model, sliding-window attention (512-token window).
# Tiny KV footprint: 256k ctx only needs ~9GB total RAM on 32GB — safe.
# Includes 256k sweep that gemma4:26b cannot run.
#
# Usage:
#   ./run_gemma4_e4b.sh           # full sweep
#   ./run_gemma4_e4b.sh --quick   # 5-config validation

set -euo pipefail

MODEL="gemma4:e4b"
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
    --model "$MODEL" \
    --host  "$HOST" \
    --quick
else
  echo "  Mode: FULL SWEEP"
  echo "  ctx       : 16384 32768 65536 131072 262144"
  echo "  temp      : 0.0 0.1 0.6"
  echo "  top_p     : 0.9 0.95"
  echo "  top_k     : 20 40"
  echo "  rep_pen   : 1.0 1.1"
  echo "  num_predict: 256 512"
  echo "  think     : off + on"
  echo "  NOTE: 256k included — e4b KV only ~4.3GB, safe on 32GB"
  echo "============================================================"
  python3 param_benchmark.py \
    --model       "$MODEL" \
    --host        "$HOST" \
    --ctx         16384 32768 65536 131072 262144 \
    --temp        0.0 0.1 0.6 \
    --top-p       0.9 0.95 \
    --top-k       20 40 \
    --rep-pen     1.0 1.1 \
    --num-predict 256 512 \
    --think       both
fi

echo ""
echo "  Updating README.md with run summary..."
python3 update_readme.py
