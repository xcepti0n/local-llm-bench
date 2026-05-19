#!/usr/bin/env bash
# run_qwen3_6_27b.sh
# Benchmark run script for charaf/Huihui-Qwen3.6-27B-abliterated-mlx-nvfp4:instruct
#
# Architecture notes:
#   - 27.4B params, nvfp4 quant (~13.7 GB model weights)
#   - qwen3_5 family, 64 layers, 262k native context
#   - MoE model — but outputs raw <think> blocks (nvfp4 conversion doesn't use
#     Ollama's native thinking-chunk protocol); param_benchmark.py strips them.
#   - ~14 tok/s on M1 Max 32GB (slower than 9B qwen3.5 due to 27B dense layers)
#
# RAM limits (model ~13.7 GB + KV cache q8_0, 8 KV heads, head_dim=128):
#   ctx=16k  -> ~16 GB total  ✓
#   ctx=32k  -> ~18 GB total  ✓
#   ctx=64k  -> ~22 GB total  ✓
#   ctx=128k -> ~31 GB total  ✗ OOM risk on 32GB
#
# Usage:
#   ./run_qwen3_6_27b.sh           # full sweep
#   ./run_qwen3_6_27b.sh --quick   # 5-config validation

set -euo pipefail

MODEL="charaf/Huihui-Qwen3.6-27B-abliterated-mlx-nvfp4:instruct"
HOST="${OLLAMA_HOST:-http://localhost:11434}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$SCRIPT_DIR"

if ! curl -sf "$HOST/api/version" > /dev/null; then
  echo "ERROR: Ollama not reachable at $HOST"
  exit 1
fi

if ! curl -sf "$HOST/api/tags" | python3 -c \
  "import sys,json; m=[x['name'] for x in json.load(sys.stdin)['models']]; exit(0 if any('Huihui-Qwen3.6' in n for n in m) else 1)"; then
  echo "ERROR: Model '$MODEL' not found. Run: ollama pull $MODEL"
  exit 1
fi

echo "============================================================"
echo "  Ollama Benchmark: $MODEL"
echo "  Host: $HOST"
echo "============================================================"

if [[ "${1:-}" == "--quick" ]]; then
  echo "  Mode: QUICK (5 configs × 2 prompts)"
  # Use --ctx/temp subset instead of --quick preset so num_predict can be set high.
  # This model needs ≥512 tokens: thinking block alone is ~380 tokens before the JSON.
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
