# Ollama Benchmark Suite

Parameter benchmarks for Ollama models running on Apple Silicon (M1 Max, 32 GB).
Focused on 24/7 agent use: large context windows (16k–128k), tool-call correctness,
inference speed (exact tok/s from `eval_duration`), and think-mode tradeoffs.

## Hardware

| | |
|---|---|
| Chip | Apple M1 Max |
| RAM | 32 GB unified memory |
| OS | macOS |
| Ollama | 0.24.0 |

## Ollama Config

Recommended env vars for agent workloads (set in your Ollama launchd plist or shell):

| Variable | Value | Reason |
|---|---|---|
| `OLLAMA_FLASH_ATTENTION` | `1` | Reduces KV memory, speeds long-context |
| `OLLAMA_KV_CACHE_TYPE` | `q8_0` | 8-bit KV cache — halves VRAM vs f16, minimal quality loss |
| `OLLAMA_NUM_PARALLEL` | `1` | Single request at a time — maximizes per-request tok/s |
| `OLLAMA_MAX_LOADED_MODELS` | `3` | Keep 3 models hot in memory |
| `OLLAMA_KEEP_ALIVE` | `-1` | Never unload models |

## Repository Structure

```
.
├── param_benchmark.py          # Core benchmark engine — sweeps all parameters
├── benchmark.py                # Concurrency benchmark (parallel request stress test)
├── update_readme.py            # Regenerates Run History table from result files
├── run_all.sh                  # Orchestrator — runs all model scripts in sequence
├── run_gemma4_26b.sh           # Run script: gemma4:26b
├── run_gemma4_e4b.sh           # Run script: gemma4:e4b
├── run_qwen3.5_9b.sh           # Run script: qwen3.5:9b
├── run_qwen3_6_27b.sh          # Run script: Huihui-Qwen3.6-27B nvfp4
├── run_qwen3_6_27b_coding.sh   # Run script: qwen3.6:27b-coding-nvfp4
├── ollama_benchmark_tool.html  # Browser-based single-model benchmark UI
└── results/
    └── <model_slug>/
        ├── run_YYYYMMDD_HHMMSS.md   # Per-run human-readable report
        └── benchmark_results.jsonl  # Raw results (excluded from git)
```

## Running Benchmarks

### Run all models (full sweep or resume)
```bash
./run_all.sh           # full sweep — skips already-completed models on re-run
./run_all.sh --quick   # quick validation (~5 min per model)
```

### Run a single model
```bash
./run_gemma4_26b.sh           # full sweep
./run_gemma4_26b.sh --quick   # 5-config validation
```

### Custom sweep via param_benchmark.py directly
```bash
python3 param_benchmark.py \
  --model gemma4:26b \
  --ctx 16384 32768 65536 \
  --temp 0.0 0.1 \
  --top-p 0.9 \
  --top-k 20 40 \
  --rep-pen 1.0 \
  --num-predict 512 \
  --think both
```

### Resume an interrupted run
```bash
python3 param_benchmark.py --model gemma4:26b --resume 20260516_211452
```

### Concurrency benchmark
```bash
python3 benchmark.py --model gemma4:26b --concurrency 1 2 3
```

## Parameters Tested

| Parameter | Values | Why |
|---|---|---|
| `num_ctx` | 16k, 32k, 64k, 128k | Agent memory and conversation history |
| `temperature` | 0.0, 0.1, 0.6 | Determinism vs creativity tradeoff |
| `top_p` | 0.9, 0.95 | Nucleus sampling breadth |
| `top_k` | 20, 40 | Token candidate pool size |
| `repeat_penalty` | 1.0, 1.1 | Repetition suppression |
| `num_predict` | 256, 512 | Max output tokens (includes think block for thinking models) |
| `think` | on, off | Native reasoning/chain-of-thought mode |

## Scoring

Each config is scored out of **3.0**:

```
score = (avg_tok/s / max_tok/s)   # 0.0–1.0, speed normalized to fastest config
      + tool_call_correct           # 0 or 1, tool JSON parsed correctly
      + quality_score / 3          # 0.0–1.0, response quality
```

**Tool call**: model must return valid JSON with a recognised tool-name key (`tool`, `function`,
`tool_name`, `name`, or direct-key convention) and an argument object.  
**Quality**: thermodynamics question scored on numbered list, domain keywords, and ordinal coverage.

## Models Benchmarked

| Model | Size | Quant | Max Safe ctx (32GB) | Architecture | Run Script |
|---|---|---|---|---|---|
| `gemma4:26b` | 25.8B | Q4_K_M | 128k | MoE (128 experts, 8 active), SWA 1024 | `run_gemma4_26b.sh` |
| `gemma4:e4b` | 8B | Q4_K_M | 256k | MoE (small), SWA 512 | `run_gemma4_e4b.sh` |
| `qwen3.5:9b` | 9.7B | Q4_K_M | 128k | Dense transformer | `run_qwen3.5_9b.sh` |
| `Huihui-Qwen3.6-27B nvfp4` | 27.4B | nvfp4 | 64k | MoE, inline `<think>` blocks | `run_qwen3_6_27b.sh` |
| `qwen3.6:27b-coding-nvfp4` | 27.4B | nvfp4 | 64k | MoE, coding fine-tune, inline `<think>` | `run_qwen3_6_27b_coding.sh` |

### Memory usage by context (model weights + KV cache at q8_0)

| Model | 16k ctx | 32k ctx | 64k ctx | 128k ctx | 256k ctx |
|---|---|---|---|---|---|
| `gemma4:e4b` (~4.5 GB) | ~5 GB ✓ | ~5 GB ✓ | ~6 GB ✓ | ~7 GB ✓ | ~9 GB ✓ |
| `gemma4:26b` (~15 GB) | ~18 GB ✓ | ~18 GB ✓ | ~21 GB ✓ | ~28 GB ✓ | ~41 GB ✗ |
| `qwen3.5:9b` (~5.5 GB) | ~6 GB ✓ | ~6 GB ✓ | ~7 GB ✓ | ~9 GB ✓ | ~13 GB ✓ |
| `Huihui / coding nvfp4` (~13.7 GB) | ~16 GB ✓ | ~18 GB ✓ | ~22 GB ✓ | ~31 GB ✗ | — |

> gemma4 memory is nearly flat across ctx sizes because SWA layers use a fixed-size local
> attention window rather than a ctx-sized KV cache.

## Key Findings

| Model | Avg tok/s | TTFT (think=off) | Tool correct | Recommended think mode |
|---|---|---|---|---|
| `gemma4:26b` | ~39 | ~800ms | 97% | off |
| `gemma4:e4b` | ~38 | ~520ms | 82% off / 99% on | **on for tool calls**, off for prose |
| `qwen3.5:9b` | ~21 | ~640ms | 95% | **always off** (think=on broken) |
| `Huihui-Qwen3.6-27B nvfp4` | ~14 | ~24,000ms | 62% | off (think=on doesn't help) |

## Adding a New Model

1. Copy any `run_*.sh` → `run_<model>.sh`
2. Set `MODEL=` to your Ollama model tag
3. Adjust `--ctx` range based on RAM limits (see memory table)
4. Set `--num-predict` ≥ 512 if the model uses thinking mode
5. Add the script to `MODEL_KEYS` / `MODEL_SCRIPTS` in `run_all.sh`
6. Run it — results land in `results/<model_slug>/` automatically

## Run History

One row per benchmark run. Full details in each linked report.

| Date (UTC) | Model | Configs | Avg Q tok/s | Avg TC tok/s | Tool Correct | Avg Quality | Best Config | Report |
|------------|-------|---------|-------------|--------------|--------------|-------------|-------------|--------|
| 2026-05-17 13:30 | `qwen3.6:27b-coding-nvfp4` | 6 | 13.34 | 13.35 | 6/6 | 3.0/3 | `ctx16k_t00_p09_k20_r10_pred512_nothink` | [run_20260517_133043](results/qwen3_6_27b-coding-nvfp4/run_20260517_133043.md) |
| 2026-05-17 00:29 | `charaf/Huihui-Qwen3.6-27B-abliterated-mlx-nvfp4:instruct` | 293 | 13.86 | 13.81 | 186/299 | 3.0/3 | `ctx32k_t00_p09_k20_r10_pred512_nothink` | [run_20260517_002947](results/charaf_Huihui-Qwen3_6-27B-abliterated-mlx-nvfp4_instruct/run_20260517_002947.md) |
| 2026-05-16 22:09 | `qwen3.5:9b` | 389 | 21.16 | 21.70 | 208/399 | 1.6/3 | `ctx32k_t00_p09_k40_r11_pred512_nothink` | [run_20260516_200136](results/qwen3_5_9b/run_20260516_200136.md) |
| 2026-05-16 21:14 | `gemma4:26b` | 407 | 38.84 | 39.60 | 407/418 | 2.1/3 | `ctx64k_t01_p09_k40_r10_pred512_nothink` | [run_20260516_211452](results/gemma4_26b/run_20260516_211452.md) |
| 2026-05-16 20:13 | `gemma4:e4b` | 485 | 37.45 | 39.21 | 443/490 | 2.3/3 | `ctx32k_t00_p09_k20_r10_pred256_nothink` | [run_20260516_201336](results/gemma4_e4b/run_20260516_201336.md) |

<!-- end-run-history -->
