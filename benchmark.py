#!/usr/bin/env python3
"""
Ollama parameter benchmark tool.
Tests a model under different OLLAMA_NUM_PARALLEL and OLLAMA_KV_CACHE_TYPE configs
by measuring tokens/sec, TTFT, and total latency for concurrent requests.

Usage:
    python3 benchmark.py                        # default: gemma4:26b
    python3 benchmark.py --model phi4-mini:3.8b
    python3 benchmark.py --model gemma4:26b --concurrency 1 2 4
"""

import argparse
import json
import time
import statistics
import urllib.request
import urllib.error
import threading
from dataclasses import dataclass, field
from typing import Optional

OLLAMA_URL = "http://localhost:11434"
PROMPT = (
    "You are a helpful assistant. Explain the difference between supervised and "
    "unsupervised machine learning in exactly 3 bullet points. Be concise."
)


@dataclass
class RequestResult:
    success: bool
    ttft_ms: float = 0.0        # time-to-first-token
    total_ms: float = 0.0       # total generation time
    tokens_generated: int = 0
    tokens_per_sec: float = 0.0
    error: str = ""


def stream_generate(model: str, prompt: str) -> RequestResult:
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": True,
        "options": {"temperature": 0.1},
    }).encode()

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    t_start = time.perf_counter()
    ttft = None
    tokens = 0

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            for raw_line in resp:
                line = raw_line.strip()
                if not line:
                    continue
                chunk = json.loads(line)
                if not chunk.get("done", False):
                    if ttft is None:
                        ttft = (time.perf_counter() - t_start) * 1000
                    tokens += 1
                else:
                    total = (time.perf_counter() - t_start) * 1000
                    eval_count = chunk.get("eval_count", tokens)
                    eval_dur_ns = chunk.get("eval_duration", 1)
                    tps = eval_count / (eval_dur_ns / 1e9) if eval_dur_ns else 0
                    return RequestResult(
                        success=True,
                        ttft_ms=ttft or 0,
                        total_ms=total,
                        tokens_generated=eval_count,
                        tokens_per_sec=tps,
                    )
    except Exception as e:
        return RequestResult(success=False, error=str(e))

    return RequestResult(success=False, error="Stream ended without done=true")


def run_concurrent(model: str, concurrency: int, warmup: bool = False) -> list[RequestResult]:
    results: list[RequestResult] = [None] * concurrency  # type: ignore
    threads = []

    def worker(idx: int):
        results[idx] = stream_generate(model, PROMPT)

    for i in range(concurrency):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)

    t_wall_start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall_ms = (time.perf_counter() - t_wall_start) * 1000

    if not warmup:
        tag = "(warmup)" if warmup else ""
        print(f"\n  {'─'*60}")
        print(f"  Concurrency: {concurrency}  {tag}")
        print(f"  {'─'*60}")
        ok = [r for r in results if r.success]
        fail = [r for r in results if not r.success]
        if fail:
            print(f"  FAILED requests: {len(fail)}")
            for r in fail:
                print(f"    Error: {r.error}")
        if ok:
            ttfts = [r.ttft_ms for r in ok]
            totals = [r.total_ms for r in ok]
            tps_list = [r.tokens_per_sec for r in ok]
            print(f"  Successful:   {len(ok)}/{concurrency}")
            print(f"  Wall time:    {wall_ms/1000:.2f}s")
            print(f"  TTFT (ms):    min={min(ttfts):.0f}  avg={statistics.mean(ttfts):.0f}  max={max(ttfts):.0f}")
            print(f"  Total (ms):   min={min(totals):.0f}  avg={statistics.mean(totals):.0f}  max={max(totals):.0f}")
            print(f"  Tokens/sec:   min={min(tps_list):.1f}  avg={statistics.mean(tps_list):.1f}  max={max(tps_list):.1f}")
            print(f"  Tokens gen:   {sum(r.tokens_generated for r in ok)} total")

    return results


def get_server_info() -> dict:
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/version", timeout=5) as r:
            return json.loads(r.read())
    except Exception:
        return {}


def main():
    parser = argparse.ArgumentParser(description="Ollama benchmark")
    parser.add_argument("--model", default="gemma4:26b", help="Model to benchmark")
    parser.add_argument(
        "--concurrency", nargs="+", type=int, default=[1, 2, 3],
        help="Concurrency levels to test (default: 1 2 3)"
    )
    parser.add_argument("--no-warmup", action="store_true", help="Skip warmup run")
    args = parser.parse_args()

    info = get_server_info()
    print(f"\n{'='*64}")
    print(f"  Ollama Benchmark")
    print(f"{'='*64}")
    print(f"  Server version : {info.get('version', 'unknown')}")
    print(f"  Model          : {args.model}")
    print(f"  Concurrency    : {args.concurrency}")
    print(f"  Prompt tokens  : ~{len(PROMPT.split())} words")
    print(f"{'='*64}")

    # Warmup: single request to load model into VRAM
    if not args.no_warmup:
        print("\n  [Warmup] Loading model into memory...")
        warmup_result = stream_generate(args.model, "Say hello in one word.")
        if warmup_result.success:
            print(f"  [Warmup] Done — model loaded, {warmup_result.tokens_per_sec:.1f} t/s")
        else:
            print(f"  [Warmup] Failed: {warmup_result.error}")
            return

    for c in args.concurrency:
        run_concurrent(args.model, c)

    print(f"\n{'='*64}\n")


if __name__ == "__main__":
    main()
