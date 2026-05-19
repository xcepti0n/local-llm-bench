#!/usr/bin/env python3
"""
update_readme.py — Reads all run_*.md files under results/ and rewrites
the "## Run History" section of README.md with a summary table.

Groups results by run report file (one row per run_*.md).
Reads the matching benchmark_results.jsonl rows by timestamp window.

Called automatically at end of each run_*.sh. Safe to run standalone.

Usage:
    python3 update_readme.py
"""

import json
import re
from pathlib import Path
from datetime import datetime, timezone

README       = Path("README.md")
RESULTS_ROOT = Path("results")
SECTION_OPEN  = "## Run History"
SECTION_CLOSE = "<!-- end-run-history -->"


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return rows


def parse_run_id_dt(run_id: str) -> datetime | None:
    """run_20260516_183604 -> datetime"""
    m = re.match(r"run_(\d{8})_(\d{6})", run_id)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    except ValueError:
        return None


def summarize(model: str, model_slug: str, run_id: str, run_dt: datetime,
              md_path: Path, rows: list[dict]) -> dict:
    q_rows = [r for r in rows if r.get("prompt_type") == "quality" and not r.get("error")]
    t_rows = [r for r in rows if r.get("prompt_type") == "tool_call" and not r.get("error")]

    avg_q_tps    = sum(r["tokens_per_sec"] for r in q_rows) / len(q_rows) if q_rows else 0.0
    avg_t_tps    = sum(r["tokens_per_sec"] for r in t_rows) / len(t_rows) if t_rows else 0.0
    tool_correct = sum(1 for r in t_rows if r.get("tool_call_correct"))
    avg_quality  = sum(r.get("quality_score", 0) for r in q_rows) / len(q_rows) if q_rows else 0.0
    configs      = len({r.get("label","") for r in rows})

    # Best config by composite score
    by_label: dict[str, list] = {}
    for r in rows:
        by_label.setdefault(r.get("label",""), []).append(r)

    max_tps = max((r["tokens_per_sec"] for r in rows if not r.get("error")), default=1)
    scored  = []
    for label, lrows in by_label.items():
        q = next((r for r in lrows if r.get("prompt_type") == "quality" and not r.get("error")), None)
        t = next((r for r in lrows if r.get("prompt_type") == "tool_call" and not r.get("error")), None)
        if not q or not t:
            continue
        avg = (q["tokens_per_sec"] + t["tokens_per_sec"]) / 2
        sc  = (avg / max_tps) + int(t.get("tool_call_correct", False)) + (q.get("quality_score", 0) / 3)
        scored.append((sc, label))
    scored.sort(reverse=True)

    best_label = scored[0][1] if scored else "—"
    rel_link   = f"results/{model_slug}/{md_path.name}"

    return {
        "model":       model,
        "model_slug":  model_slug,
        "run_id":      run_id,
        "dt":          run_dt,
        "configs":     configs,
        "avg_q_tps":   avg_q_tps,
        "avg_t_tps":   avg_t_tps,
        "tool_correct": tool_correct,
        "tool_total":  len(t_rows),
        "avg_quality": avg_quality,
        "best_label":  best_label,
        "rel_link":    rel_link,
    }


def collect_summaries() -> list[dict]:
    summaries = []

    for md_path in sorted(RESULTS_ROOT.glob("*/run_*.md")):
        model_slug = md_path.parent.name
        run_id     = md_path.stem                    # e.g. run_20260516_183604
        run_dt     = parse_run_id_dt(run_id)
        if run_dt is None:
            continue

        # Load all jsonl rows for this model
        jsonl_path = md_path.parent / "benchmark_results.jsonl"
        all_rows   = load_jsonl(jsonl_path)

        # Filter rows whose timestamp falls within this run's window.
        # Window: run_dt ± 4 hours (generous; runs don't overlap)
        run_ts = run_dt.replace(tzinfo=timezone.utc).timestamp()
        run_rows = []
        for r in all_rows:
            try:
                row_ts = datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
                if abs(row_ts - run_ts) < 4 * 3600:
                    run_rows.append(r)
            except (KeyError, ValueError):
                pass

        if not run_rows:
            # Fallback: use all rows (single-run file)
            run_rows = all_rows

        model = run_rows[0].get("model", model_slug) if run_rows else model_slug
        summaries.append(summarize(model, model_slug, run_id, run_dt, md_path, run_rows))

    return summaries


def build_section(summaries: list[dict]) -> str:
    lines = [
        SECTION_OPEN,
        "",
        "One row per benchmark run. Full details in each linked report.",
        "",
        "| Date (UTC) | Model | Configs | Avg Q tok/s | Avg TC tok/s | Tool Correct | Avg Quality | Best Config | Report |",
        "|------------|-------|---------|-------------|--------------|--------------|-------------|-------------|--------|",
    ]

    for s in sorted(summaries, key=lambda x: x["dt"], reverse=True):
        dt_str   = s["dt"].strftime("%Y-%m-%d %H:%M")
        tc_str   = f"{s['tool_correct']}/{s['tool_total']}"
        q_str    = f"{s['avg_quality']:.1f}/3"
        report   = f"[{s['run_id']}]({s['rel_link']})"
        lines.append(
            f"| {dt_str} | `{s['model']}` | {s['configs']} "
            f"| {s['avg_q_tps']:.2f} | {s['avg_t_tps']:.2f} "
            f"| {tc_str} | {q_str} | `{s['best_label']}` | {report} |"
        )

    lines += ["", SECTION_CLOSE]
    return "\n".join(lines)


def update_readme(new_section: str):
    content = README.read_text() if README.exists() else ""

    if SECTION_OPEN in content and SECTION_CLOSE in content:
        before = content[:content.index(SECTION_OPEN)]
        after  = content[content.index(SECTION_CLOSE) + len(SECTION_CLOSE):]
        content = before + new_section + after
    else:
        content = content.rstrip() + "\n\n" + new_section + "\n"

    README.write_text(content)


def main():
    summaries = collect_summaries()
    if not summaries:
        print("No run_*.md files found under results/")
        return
    section = build_section(summaries)
    update_readme(section)
    print(f"README.md updated — {len(summaries)} run(s) in history.")


if __name__ == "__main__":
    main()
