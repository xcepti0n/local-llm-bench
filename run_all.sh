#!/usr/bin/env bash
# run_all.sh — Orchestrator for all per-model benchmark scripts.
#
# Runs each model script in order, tracking completion in a state file so that
# an interrupted sweep can be resumed simply by re-running this script.
#
# Usage:
#   ./run_all.sh            # full sweep (or resume if state file exists)
#   ./run_all.sh --quick    # passes --quick through to each model script

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
STATE_FILE="$SCRIPT_DIR/results/.run_all_state"
QUICK=""

for arg in "$@"; do
  [[ "$arg" == "--quick" ]] && QUICK="--quick"
done

# ---------------------------------------------------------------------------
# Signal handling — preserve state file on interrupt so sweep is resumable.
# ---------------------------------------------------------------------------
trap 'echo ""; echo "Interrupted — re-run ./run_all.sh to resume from where it left off"; exit 130' INT TERM

# ---------------------------------------------------------------------------
# Model list: parallel arrays of (key, script).  Order matters.
# ---------------------------------------------------------------------------
MODEL_KEYS=(
  "gemma4:e4b"
  "gemma4:26b"
  "qwen3.5:9b"
  "charaf/Huihui-Qwen3.6-27B-abliterated-mlx-nvfp4:instruct"
  "qwen3.6:27b-coding-nvfp4"
)
MODEL_SCRIPTS=(
  "run_gemma4_e4b.sh"
  "run_gemma4_26b.sh"
  "run_qwen3.5_9b.sh"
  "run_qwen3_6_27b.sh"
  "run_qwen3_6_27b_coding.sh"
)

mkdir -p "$SCRIPT_DIR/results"
touch "$STATE_FILE"   # ensure it exists for grep

total=${#MODEL_KEYS[@]}

echo ""
echo "================================================================"
echo "  run_all.sh — Ollama benchmark orchestrator"
[[ -n "$QUICK" ]] && echo "  Mode: QUICK" || echo "  Mode: FULL SWEEP"
echo "  Models: $total"
echo "  State : $STATE_FILE"
echo "================================================================"
echo ""

passed=()
failed=()
skipped=()

for i in "${!MODEL_KEYS[@]}"; do
  model_key="${MODEL_KEYS[$i]}"
  script="${MODEL_SCRIPTS[$i]}"
  script_path="$SCRIPT_DIR/$script"

  echo "------------------------------------------------------------"
  echo "  [$((i+1))/$total] $model_key"

  # Check state file using grep — works on bash 3.2 (macOS default)
  if grep -qxF "$model_key" "$STATE_FILE" 2>/dev/null; then
    echo "  [SKIP] already completed in this sweep"
    skipped+=("$model_key")
    continue
  fi

  if [[ ! -f "$script_path" ]]; then
    echo "  [WARN] Script not found: $script — skipping"
    failed+=("$model_key")
    continue
  fi

  echo "  Running: $script $QUICK"
  echo ""

  exit_code=0
  bash "$script_path" $QUICK || exit_code=$?

  echo ""
  if [[ $exit_code -eq 0 ]]; then
    echo "  [PASS] $model_key"
    passed+=("$model_key")
    printf '%s\n' "$model_key" >> "$STATE_FILE"
  else
    echo "  [WARN] $model_key exited with code $exit_code — continuing to next model"
    failed+=("$model_key")
  fi
  echo ""
done

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo "================================================================"
echo "  SWEEP SUMMARY"
echo "================================================================"
echo ""
[[ ${#passed[@]}  -gt 0 ]] && { echo "  Passed  (${#passed[@]}):";  for m in "${passed[@]}";  do echo "    + $m"; done; }
[[ ${#skipped[@]} -gt 0 ]] && { echo "  Skipped (${#skipped[@]}):"; for m in "${skipped[@]}"; do echo "    ~ $m (already done)"; done; }
[[ ${#failed[@]}  -gt 0 ]] && { echo "  Failed  (${#failed[@]}):";  for m in "${failed[@]}";  do echo "    x $m"; done; }
echo ""

if [[ ${#failed[@]} -eq 0 ]]; then
  rm -f "$STATE_FILE"
  echo "  All models complete — state file cleaned up."
  echo ""
else
  echo "  Some models failed or were skipped due to missing scripts."
  echo "  State file preserved — re-run ./run_all.sh to retry."
  echo ""
  exit 1
fi
