#!/usr/bin/env python3
"""
param_benchmark.py — Ollama generation-parameter benchmark engine.

Sweeps num_ctx, temperature, top_p, top_k, repeat_penalty, num_predict, and
think mode. Measures exact tokens/sec (from ollama eval_duration), TTFT, and
scores quality + tool-call correctness.

Per-run output:
  results/<model_slug>/run_<timestamp>.md    — human-readable report
  results/<model_slug>/benchmark_results.jsonl — appended raw JSONL

Usage:
    python3 param_benchmark.py [options]

Options:
    --model       MODEL     Ollama model tag (default: qwen3.5:9b)
    --ctx         N [N...]  Context window sizes to test (default: 16384 32768 65536 131072)
    --temp        F [F...]  Temperatures (default: 0.0 0.1 0.6)
    --top-p       F [F...]  top_p values (default: 0.9 0.95)
    --top-k       N [N...]  top_k values (default: 20 40)
    --rep-pen     F [F...]  repeat_penalty values (default: 1.0 1.1)
    --num-predict N [N...]  num_predict values (default: 256 512)
    --think       on off both  (default: off)
    --quick                 Run a curated small subset (overrides above sweeps)
    --host        URL       Ollama host (default: http://localhost:11434)
    --resume      RUN_ID    Resume an interrupted run (e.g. 20260516_194611)
"""

import argparse
import json
import re
import time
import urllib.request
import itertools
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Prompts — tool-call and quality
# ---------------------------------------------------------------------------

QUALITY_PROMPT = (
    "List the three laws of thermodynamics. "
    "Number each one (1, 2, 3) and give a one-sentence explanation for each."
)

# Structured tool-call prompt — no room for hedging
TOOL_CALL_PROMPT = """\
You are a function-calling AI. Output ONLY a single JSON object with no markdown, \
no explanation, no extra text.

Available functions:
  search_web(query: str)
  get_weather(city: str, units: str)
  send_email(to: str, subject: str, body: str)

User request: Search the web for the latest news about Apple M4 chip.

JSON response:"""

EXPECTED_TOOL = "search_web"
TOOL_ARG_KEYS = {"arguments", "parameters", "args", "input", "params"}

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class RunResult:
    label: str
    model: str
    num_ctx: int
    temperature: float
    top_p: float
    top_k: int
    repeat_penalty: float
    num_predict: int
    think: bool
    prompt_type: str
    ttft_ms: float
    total_ms: float
    prompt_tokens: int
    tokens_generated: int
    tokens_per_sec: float        # exact: eval_count / eval_duration_ns * 1e9
    prompt_tps: float            # prompt eval speed
    response_text: str
    tool_call_valid: bool
    tool_call_correct: bool
    quality_score: int           # 0-3
    done_reason: str
    error: str
    timestamp: str


# ---------------------------------------------------------------------------
# Inference
# ---------------------------------------------------------------------------

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

def strip_inline_thinking(text: str) -> str:
    """Remove <think>...</think> blocks emitted inline by models that don't use
    Ollama's native thinking-chunk protocol (e.g. nvfp4 conversions)."""
    return _THINK_RE.sub("", text).strip()


def stream_generate(host: str, model: str, prompt: str, options: dict, think: bool) -> dict:
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": True,
        "think": think,
        "options": options,
    }).encode()

    req = urllib.request.Request(
        f"{host}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    t_start = time.perf_counter()
    ttft: Optional[float] = None
    full_text: list[str] = []

    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            for raw_line in resp:
                line = raw_line.strip()
                if not line:
                    continue
                chunk = json.loads(line)
                if not chunk.get("done", False):
                    tok = chunk.get("response", "")
                    is_thinking = chunk.get("thinking", False)
                    if not is_thinking:
                        if ttft is None and tok:
                            ttft = (time.perf_counter() - t_start) * 1000
                        full_text.append(tok)
                else:
                    total_ms = (time.perf_counter() - t_start) * 1000
                    eval_count = chunk.get("eval_count", 0)
                    eval_dur_ns = chunk.get("eval_duration", 0)
                    prompt_eval_count = chunk.get("prompt_eval_count", 0)
                    prompt_eval_dur_ns = chunk.get("prompt_eval_duration", 0)

                    tps = (eval_count / eval_dur_ns * 1e9) if eval_dur_ns else 0.0
                    prompt_tps = (prompt_eval_count / prompt_eval_dur_ns * 1e9) if prompt_eval_dur_ns else 0.0

                    raw_text = "".join(full_text)
                    # Strip inline <think> blocks for models that don't use Ollama's
                    # native thinking-chunk protocol (text appears in response stream)
                    clean_text = strip_inline_thinking(raw_text)
                    # Recalculate TTFT if thinking was inline (ttft would be wrong)
                    if ttft is None or (clean_text and raw_text.startswith("<think>")):
                        ttft = total_ms  # best estimate when thinking pollutes stream

                    return {
                        "ok": True,
                        "ttft_ms": ttft if ttft is not None else total_ms,
                        "total_ms": total_ms,
                        "prompt_tokens": prompt_eval_count,
                        "tokens_generated": eval_count,
                        "tokens_per_sec": tps,
                        "prompt_tps": prompt_tps,
                        "text": clean_text,
                        "done_reason": chunk.get("done_reason", ""),
                    }
    except Exception as e:
        return {"ok": False, "error": str(e)}

    return {"ok": False, "error": "Stream ended without done=true"}


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_tool_call(text: str) -> tuple[bool, bool]:
    """(json_valid_tool_call, tool_name_matches_expected)

    Handles three common model conventions:
      A) {"tool": "search_web", "arguments": {...}}          (OpenAI-style)
      B) {"search_web": {"query": ...}}                      (Qwen/direct-key style)
      C) {"tool_calls": [{"name": "search_web", ...}]}       (Gemma4/array style)
    """
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(l for l in lines if not l.startswith("```")).strip()
    try:
        obj = json.loads(text)
        if not isinstance(obj, dict):
            return False, False

        # Convention C: tool_calls array (gemma4)
        if "tool_calls" in obj:
            calls = obj["tool_calls"]
            if isinstance(calls, list) and calls:
                first = calls[0]
                if isinstance(first, dict):
                    name = first.get("name") or first.get("tool") or first.get("function", {}).get("name")
                    return True, (name == EXPECTED_TOOL)
            return False, False

        # Convention A: explicit tool-name key (varies by model)
        tool_key = next((k for k in ("tool", "function", "tool_name", "name") if k in obj), None)
        if tool_key:
            has_args = bool(TOOL_ARG_KEYS & set(obj.keys()))
            valid = has_args
            correct = valid and obj.get(tool_key) == EXPECTED_TOOL
            return valid, correct

        # Convention B: tool name is the only top-level key, value is dict of args
        keys = list(obj.keys())
        if len(keys) == 1 and isinstance(obj[keys[0]], dict):
            tool_name = keys[0]
            return True, (tool_name == EXPECTED_TOOL)

        return False, False
    except json.JSONDecodeError:
        return False, False


def score_quality(text: str) -> int:
    """0-3: numbered list, thermodynamics keywords, covers ≥2 laws by ordinal."""
    lower = text.lower()
    score = 0
    if any(marker in text for marker in ["1.", "1)", "First", "Zeroth"]):
        score += 1
    if any(kw in lower for kw in ["energy", "entropy", "thermodynamic", "heat", "equilibrium"]):
        score += 1
    ordinals = sum(1 for w in ["zeroth","first","second","third","0th","1st","2nd","3rd"] if w in lower)
    if ordinals >= 2:
        score += 1
    return score


# ---------------------------------------------------------------------------
# Build config list
# ---------------------------------------------------------------------------

def build_configs(args) -> list[tuple[str, dict, bool]]:
    """Returns list of (label, options_dict, think)."""
    if args.quick:
        return [
            ("quick_greedy_16k",    {"num_ctx": 16384,  "temperature": 0.0,  "top_p": 1.0,  "top_k": 1,  "repeat_penalty": 1.0,  "num_predict": 256}, False),
            ("quick_low_32k",       {"num_ctx": 32768,  "temperature": 0.1,  "top_p": 0.9,  "top_k": 20, "repeat_penalty": 1.1,  "num_predict": 256}, False),
            ("quick_mid_64k",       {"num_ctx": 65536,  "temperature": 0.3,  "top_p": 0.9,  "top_k": 40, "repeat_penalty": 1.1,  "num_predict": 256}, False),
            ("quick_128k",          {"num_ctx": 131072, "temperature": 0.1,  "top_p": 0.9,  "top_k": 20, "repeat_penalty": 1.1,  "num_predict": 256}, False),
            ("quick_think_on_32k",  {"num_ctx": 32768,  "temperature": 0.1,  "top_p": 0.9,  "top_k": 20, "repeat_penalty": 1.1,  "num_predict": 512}, True),
        ]

    think_modes: list[bool] = []
    if args.think in ("off", "both"):
        think_modes.append(False)
    if args.think in ("on", "both"):
        think_modes.append(True)

    configs = []
    combos = list(itertools.product(
        args.ctx, args.temp, args.top_p, args.top_k, args.rep_pen, args.num_predict, think_modes
    ))
    for ctx, temp, tp, tk, rp, pred, think in combos:
        label = (
            f"ctx{ctx//1024}k"
            f"_t{str(temp).replace('.','')}"
            f"_p{str(tp).replace('.','')}"
            f"_k{tk}"
            f"_r{str(rp).replace('.','')}"
            f"_pred{pred}"
            f"_{'think' if think else 'nothink'}"
        )
        params = {
            "num_ctx": ctx,
            "temperature": temp,
            "top_p": tp,
            "top_k": tk,
            "repeat_penalty": rp,
            "num_predict": pred,
        }
        configs.append((label, params, think))
    return configs


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def model_slug(model: str) -> str:
    return model.replace(":", "_").replace("/", "_").replace(".", "_")


def results_dir(model: str) -> Path:
    slug = model_slug(model)
    p = Path(f"results/{slug}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def append_jsonl(path: Path, results: list[RunResult]):
    with path.open("a") as f:
        for r in results:
            f.write(json.dumps(asdict(r)) + "\n")


def write_run_md(path: Path, run_id: str, model: str, configs: list, all_results: list[RunResult]):
    by_label: dict[str, list[RunResult]] = {}
    for r in all_results:
        by_label.setdefault(r.label, []).append(r)

    with path.open("w") as f:
        f.write(f"# Benchmark Run — `{model}`\n\n")
        f.write(f"- **Run ID**: `{run_id}`\n")
        f.write(f"- **Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"- **Model**: `{model}`\n")
        f.write(f"- **Configs tested**: {len(configs)}\n")
        f.write(f"- **Prompts per config**: 2 (quality + tool_call)\n\n")

        # System info
        f.write("## System\n\n")
        f.write("| Key | Value |\n|---|---|\n")
        try:
            import subprocess
            chip = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        except Exception:
            chip = "unknown"
        try:
            ram_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
            ram_gb = ram_bytes // (1024**3)
        except Exception:
            ram_gb = "unknown"
        f.write(f"| Chip | {chip} |\n")
        f.write(f"| RAM | {ram_gb} GB |\n")
        f.write(f"| OLLAMA_NUM_PARALLEL | 1 |\n")
        f.write(f"| OLLAMA_FLASH_ATTENTION | 1 |\n")
        f.write(f"| OLLAMA_KV_CACHE_TYPE | q8_0 |\n\n")

        # Summary table
        f.write("## Results Summary\n\n")
        f.write("| Config | think | ctx | temp | top_p | top_k | rep_pen | pred | Q tok/s | TC tok/s | TTFT Q (ms) | TTFT TC (ms) | Quality | Tool✓ | Tool Name✓ |\n")
        f.write("|--------|-------|-----|------|-------|-------|---------|------|---------|----------|-------------|--------------|---------|-------|------------|\n")

        for label, params, think in configs:
            runs = by_label.get(label, [])
            q = next((r for r in runs if r.prompt_type == "quality"), None)
            t = next((r for r in runs if r.prompt_type == "tool_call"), None)
            p = params
            q_tps  = f"{q.tokens_per_sec:.2f}" if q and not q.error else "ERR"
            t_tps  = f"{t.tokens_per_sec:.2f}" if t and not t.error else "ERR"
            q_ttft = f"{q.ttft_ms:.0f}"         if q and not q.error else "-"
            t_ttft = f"{t.ttft_ms:.0f}"         if t and not t.error else "-"
            q_sc   = f"{q.quality_score}/3"     if q and not q.error else "-"
            tc_v   = "✓" if t and t.tool_call_valid else "✗"
            tc_c   = "✓" if t and t.tool_call_correct else "✗"
            think_s = "on" if think else "off"
            f.write(f"| {label} | {think_s} | {p['num_ctx']} | {p['temperature']} | {p['top_p']} | {p['top_k']} | {p['repeat_penalty']} | {p['num_predict']} | {q_tps} | {t_tps} | {q_ttft} | {t_ttft} | {q_sc} | {tc_v} | {tc_c} |\n")

        # Ranking
        f.write("\n## Ranking\n\n")
        f.write("Score = normalized_avg_tps + tool_correct + quality/3 (max 3.0)\n\n")
        f.write("| Rank | Config | think | Avg tok/s | Quality | Tool✓ | Score |\n")
        f.write("|------|--------|-------|-----------|---------|-------|-------|\n")

        max_tps = max((r.tokens_per_sec for r in all_results if not r.error), default=1)
        scored = []
        for label, runs in by_label.items():
            q = next((r for r in runs if r.prompt_type == "quality" and not r.error), None)
            t = next((r for r in runs if r.prompt_type == "tool_call" and not r.error), None)
            if not q or not t:
                continue
            avg_tps = (q.tokens_per_sec + t.tokens_per_sec) / 2
            score = (avg_tps / max_tps) + int(t.tool_call_correct) + (q.quality_score / 3)
            scored.append((score, label, avg_tps, q.quality_score, t.tool_call_correct, runs[0].think))
        scored.sort(reverse=True)

        for rank, (score, label, avg_tps, q_sc, tc_ok, think) in enumerate(scored, 1):
            think_s = "on" if think else "off"
            tc_s = "✓" if tc_ok else "✗"
            f.write(f"| {rank} | {label} | {think_s} | {avg_tps:.2f} | {q_sc}/3 | {tc_s} | {score:.4f} |\n")

        # Best config block
        if scored:
            best_label = scored[0][1]
            best_runs = by_label[best_label]
            best_params = {k: getattr(best_runs[0], k) for k in ["num_ctx","temperature","top_p","top_k","repeat_penalty","num_predict"]}
            f.write(f"\n### Best Config: `{best_label}`\n\n")
            f.write(f"```json\n{json.dumps(best_params, indent=2)}\n```\n\n")
            f.write(f"think: {'true' if best_runs[0].think else 'false'}\n\n")

        # Response details
        f.write("## Response Details\n\n")
        for label, _, _ in configs:
            runs = by_label.get(label, [])
            f.write(f"<details>\n<summary><b>{label}</b></summary>\n\n")
            for r in runs:
                f.write(f"### {r.prompt_type} | think={r.think}\n\n")
                f.write(f"| Metric | Value |\n|---|---|\n")
                f.write(f"| tokens/sec (exact) | {r.tokens_per_sec:.4f} |\n")
                f.write(f"| prompt eval tok/s | {r.prompt_tps:.4f} |\n")
                f.write(f"| TTFT (ms) | {r.ttft_ms:.1f} |\n")
                f.write(f"| total time (ms) | {r.total_ms:.1f} |\n")
                f.write(f"| tokens generated | {r.tokens_generated} |\n")
                f.write(f"| prompt tokens | {r.prompt_tokens} |\n")
                f.write(f"| done_reason | {r.done_reason} |\n")
                if r.prompt_type == "tool_call":
                    f.write(f"| json_valid | {r.tool_call_valid} |\n")
                    f.write(f"| tool_correct | {r.tool_call_correct} |\n")
                else:
                    f.write(f"| quality_score | {r.quality_score}/3 |\n")
                f.write("\n")
                if r.error:
                    f.write(f"**ERROR**: {r.error}\n\n")
                else:
                    f.write(f"**Response:**\n\n```\n{r.response_text}\n```\n\n")
            f.write("</details>\n\n")

        f.write("---\n\n*Generated by param_benchmark.py*\n")


# ---------------------------------------------------------------------------
# Resume helpers
# ---------------------------------------------------------------------------

def load_done_pairs(jsonl_path: Path, run_start_ts: str) -> tuple[set[tuple[str, str]], dict[tuple[str, str], dict]]:
    """Read JSONL and return (done_set, done_rows_by_key) for rows whose timestamp
    is >= run_start_ts.  done_set contains (label, prompt_type) pairs.
    done_rows_by_key maps (label, prompt_type) -> the raw dict row."""
    done: set[tuple[str, str]] = set()
    rows: dict[tuple[str, str], dict] = {}
    if not jsonl_path.exists():
        return done, rows
    with jsonl_path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            ts = row.get("timestamp", "")
            if ts >= run_start_ts:
                key = (row["label"], row["prompt_type"])
                done.add(key)
                rows[key] = row
    return done, rows


def run_start_ts_from_id(run_id: str) -> str:
    """Convert a run_id like '20260516_194611' to an ISO-8601 UTC timestamp
    string that compares correctly (>=) against timestamps written by the
    benchmark (which use datetime.now(timezone.utc).isoformat())."""
    dt = datetime.strptime(run_id, "%Y%m%d_%H%M%S").replace(tzinfo=timezone.utc)
    return dt.isoformat()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Ollama parameter benchmark — context window, sampling, think mode"
    )
    parser.add_argument("--model",      default="qwen3.5:9b")
    parser.add_argument("--host",       default="http://localhost:11434")
    parser.add_argument("--ctx",        nargs="+", type=int,   default=[16384, 32768, 65536, 131072])
    parser.add_argument("--temp",       nargs="+", type=float, default=[0.0, 0.1, 0.6])
    parser.add_argument("--top-p",      nargs="+", type=float, default=[0.9, 0.95])
    parser.add_argument("--top-k",      nargs="+", type=int,   default=[20, 40])
    parser.add_argument("--rep-pen",    nargs="+", type=float, default=[1.0, 1.1])
    parser.add_argument("--num-predict",nargs="+", type=int,   default=[256, 512])
    parser.add_argument("--think",      choices=["on","off","both"], default="off")
    parser.add_argument("--quick",      action="store_true", help="Run curated small subset")
    parser.add_argument("--resume",     metavar="RUN_ID",     default=None,
                        help="Resume an interrupted run, e.g. 20260516_194611")
    args = parser.parse_args()

    configs = build_configs(args)
    rdir = results_dir(args.model)
    jsonl_path = rdir / "benchmark_results.jsonl"

    # --resume: reuse existing run_id / md_path and skip already-done pairs
    done_set: set[tuple[str, str]] = set()
    done_rows: dict[tuple[str, str], dict] = {}
    if args.resume:
        run_id  = args.resume
        md_path = rdir / f"run_{run_id}.md"
        if not md_path.exists():
            print(f"ERROR: Resume target not found: {md_path}")
            return
        run_start_ts = run_start_ts_from_id(run_id)
        done_set, done_rows = load_done_pairs(jsonl_path, run_start_ts)
        print(f"\n  [Resume] Run ID : {run_id}")
        print(f"  [Resume] Already done: {len(done_set)} inference(s)\n")
    else:
        run_id  = datetime.now().strftime("%Y%m%d_%H%M%S")
        md_path = rdir / f"run_{run_id}.md"

    total_runs = len(configs) * 2
    print(f"\n{'='*72}")
    print(f"  Ollama Parameter Benchmark — {run_id}")
    print(f"  Model   : {args.model}")
    print(f"  Configs : {len(configs)}  ×  2 prompts = {total_runs} inference calls")
    print(f"  JSONL   : {jsonl_path}")
    print(f"  Report  : {md_path}")
    print(f"{'='*72}\n")

    if len(configs) > 20:
        print(f"  NOTE: {len(configs)} configs — full sweep may take a while.")
        print(f"  Use --quick for a fast validation run.\n")

    # Warmup
    print("  [Warmup] Loading model into memory...")
    w = stream_generate(args.host, args.model, "Say hi.", {"num_predict": 8, "temperature": 0.0, "num_ctx": 4096}, think=False)
    if w.get("ok"):
        print(f"  [Warmup] OK — {w['tokens_per_sec']:.2f} tok/s\n")
    else:
        print(f"  [Warmup] FAILED: {w.get('error')}\n")
        return

    all_results: list[RunResult] = []
    new_results: list[RunResult] = []  # only freshly-run results go to JSONL

    for i, (label, params, think) in enumerate(configs, 1):
        think_tag = "think=on " if think else "think=off"
        print(f"  [{i:03d}/{len(configs)}] {label}")
        print(f"           {think_tag}  ctx={params['num_ctx']}  temp={params['temperature']}  top_p={params['top_p']}  top_k={params['top_k']}  rep={params['repeat_penalty']}  pred={params['num_predict']}")

        ts = datetime.now(timezone.utc).isoformat()
        for prompt_type, prompt in [("quality", QUALITY_PROMPT), ("tool_call", TOOL_CALL_PROMPT)]:
            key = (label, prompt_type)

            # Skip if already completed in a previous (interrupted) run
            if key in done_set:
                r = RunResult(**done_rows[key])
                all_results.append(r)
                print(f"           {prompt_type:<12} [SKIP] already done")
                continue

            raw = stream_generate(args.host, args.model, prompt, params, think)
            if raw.get("ok"):
                text = raw["text"]
                tc_valid, tc_correct = score_tool_call(text) if prompt_type == "tool_call" else (False, False)
                q_score = score_quality(text) if prompt_type == "quality" else 0
                r = RunResult(
                    label=label, model=args.model,
                    num_ctx=params["num_ctx"], temperature=params["temperature"],
                    top_p=params["top_p"], top_k=params["top_k"],
                    repeat_penalty=params["repeat_penalty"], num_predict=params["num_predict"],
                    think=think, prompt_type=prompt_type,
                    ttft_ms=round(raw["ttft_ms"], 2),
                    total_ms=round(raw["total_ms"], 2),
                    prompt_tokens=raw["prompt_tokens"],
                    tokens_generated=raw["tokens_generated"],
                    tokens_per_sec=round(raw["tokens_per_sec"], 4),
                    prompt_tps=round(raw["prompt_tps"], 4),
                    response_text=text[:1000],
                    tool_call_valid=tc_valid,
                    tool_call_correct=tc_correct,
                    quality_score=q_score,
                    done_reason=raw["done_reason"],
                    error="",
                    timestamp=ts,
                )
            else:
                r = RunResult(
                    label=label, model=args.model,
                    num_ctx=params["num_ctx"], temperature=params["temperature"],
                    top_p=params["top_p"], top_k=params["top_k"],
                    repeat_penalty=params["repeat_penalty"], num_predict=params["num_predict"],
                    think=think, prompt_type=prompt_type,
                    ttft_ms=0, total_ms=0, prompt_tokens=0,
                    tokens_generated=0, tokens_per_sec=0.0, prompt_tps=0.0,
                    response_text="", tool_call_valid=False, tool_call_correct=False,
                    quality_score=0, done_reason="", error=raw.get("error","unknown"),
                    timestamp=ts,
                )
            all_results.append(r)
            new_results.append(r)

            if r.error:
                print(f"           {prompt_type:<12} ERROR: {r.error}")
            elif prompt_type == "quality":
                print(f"           {prompt_type:<12} {r.tokens_per_sec:8.4f} tok/s  TTFT {r.ttft_ms:7.1f}ms  quality={r.quality_score}/3  done={r.done_reason}")
            else:
                status = "✓ correct" if r.tool_call_correct else ("~ valid" if r.tool_call_valid else "✗ invalid")
                print(f"           {prompt_type:<12} {r.tokens_per_sec:8.4f} tok/s  TTFT {r.ttft_ms:7.1f}ms  tool={status}  done={r.done_reason}")

    # Persist: only append newly-run results to JSONL; always rewrite the md
    # (which includes both skipped and new results for a complete report).
    append_jsonl(jsonl_path, new_results)
    write_run_md(md_path, run_id, args.model, configs, all_results)

    # Terminal ranking
    by_label: dict[str, list[RunResult]] = {}
    for r in all_results:
        by_label.setdefault(r.label, []).append(r)

    max_tps = max((r.tokens_per_sec for r in all_results if not r.error), default=1)
    scored = []
    for label, runs in by_label.items():
        q = next((r for r in runs if r.prompt_type == "quality" and not r.error), None)
        t = next((r for r in runs if r.prompt_type == "tool_call" and not r.error), None)
        if not q or not t:
            continue
        avg_tps = (q.tokens_per_sec + t.tokens_per_sec) / 2
        score = (avg_tps / max_tps) + int(t.tool_call_correct) + (q.quality_score / 3)
        scored.append((score, label, avg_tps, q.quality_score, t.tool_call_correct, runs[0].think))
    scored.sort(reverse=True)

    print(f"\n{'='*72}")
    print("  RANKING  (score = norm_avg_tps + tool_correct + quality/3)")
    print(f"{'='*72}")
    print(f"\n  {'Rank':<5} {'Config':<40} {'think':<6} {'Avg tok/s':<12} {'Q':<5} {'TC':<5} Score")
    print(f"  {'─'*80}")
    for rank, (score, label, avg_tps, q_sc, tc_ok, think) in enumerate(scored, 1):
        think_s = "on" if think else "off"
        tc_s = "✓" if tc_ok else "✗"
        print(f"  {rank:<5} {label:<40} {think_s:<6} {avg_tps:<12.4f} {q_sc}/3  {tc_s:<5} {score:.4f}")

    if scored:
        best = scored[0]
        best_runs = by_label[best[1]]
        print(f"\n  Best: {best[1]}  (think={'on' if best[5] else 'off'})")
        print(f"  {json.dumps({k: getattr(best_runs[0], k) for k in ['num_ctx','temperature','top_p','top_k','repeat_penalty','num_predict']})}")

    print(f"\n  Report  → {md_path}")
    print(f"  Raw     → {jsonl_path}\n")


if __name__ == "__main__":
    main()
