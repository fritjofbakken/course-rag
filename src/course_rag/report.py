"""`course-rag report`: the run log (results.jsonl) as a table, each run compared with the baseline.

Baseline = the first clean run tagged `--iteration 0` for the same course (else its first run).
Speedup = old / new (2.0× = twice as fast). Eval runs (recall, MRR) are added in 0.8.
"""

from __future__ import annotations

import json
from pathlib import Path

# (metric key, column title): what is shown for ingest runs.
INGEST_COLUMNS = [("embed_s", "embed s"), ("total_s", "total s"), ("chunks", "chunks"),
                  ("index_mb", "index MB"), ("peak_mem_mb", "mem MB")]


def load_runs(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def pick_baseline(runs: list[dict]) -> dict | None:
    """First clean run tagged iteration "0", else the first run."""
    for run in runs:
        if run.get("iteration") == "0" and not run.get("git_dirty"):
            return run
    return runs[0] if runs else None


def speedup(old: float | None, new: float | None) -> str:
    return f"{old / new:.2f}×" if old and new else "-"


def ingest_table(runs: list[dict]) -> tuple[list[str], list[list[str]]]:
    runs = [r for r in runs if r["kind"] == "ingest"]
    header = ["#", "date", "commit", "iter", "label", "course",
              *[title for _, title in INGEST_COLUMNS], "embed vs base", "embed vs prev"]
    rows, previous = [], {}
    for number, run in enumerate(runs, start=1):
        course, m = run["course"], run["metrics"]
        base = pick_baseline([r for r in runs if r["course"] == course])
        prev = previous.get(course)
        rows.append([
            str(number), run["run_id"][:10],
            (run["git_commit"] or "-") + ("*" if run["git_dirty"] else ""),
            run["iteration"] or "", run["label"] or "", course,
            *["-" if m.get(key) is None else f"{m[key]:g}" for key, _ in INGEST_COLUMNS],
            speedup(base["metrics"]["embed_s"], m["embed_s"]),
            speedup(prev["metrics"]["embed_s"], m["embed_s"]) if prev else "-",
        ])
        previous[course] = run
    return header, rows


# `report --times`: where does the ingest time go? (profiling; Amdahl's law)
TIME_COLUMNS = [("unzip_s", "unzip s"), ("extract_s", "extract s"), ("chunk_s", "chunk s"),
                ("embed_s", "embed s"), ("store_s", "store s"), ("total_s", "total s")]


def times_table(runs: list[dict]) -> tuple[list[str], list[list[str]]]:
    """Ingest time per stage, the embed share of the total, and speedups vs the baseline."""
    runs = [r for r in runs if r["kind"] == "ingest"]
    header = ["#", "date", "commit", "iter", "label", "course", *[title for _, title in TIME_COLUMNS],
              "embed %", "embed vs base", "total vs base"]
    rows = []
    for number, run in enumerate(runs, start=1):
        m = run["metrics"]
        base = pick_baseline([r for r in runs if r["course"] == run["course"]])["metrics"]
        share = f"{m['embed_s'] / m['total_s'] * 100:.0f}%" if m.get("total_s") else "-"
        rows.append([
            str(number), run["run_id"][:10],
            (run["git_commit"] or "-") + ("*" if run["git_dirty"] else ""),
            run["iteration"] or "", run["label"] or "", run["course"],
            *["-" if m.get(key) is None else f"{m[key]:.2f}" for key, _ in TIME_COLUMNS],
            share, speedup(base["embed_s"], m["embed_s"]), speedup(base["total_s"], m["total_s"]),
        ])
    return header, rows


def pp(old: float | None, new: float | None) -> str:
    """Quality changes in percentage points (0.60 -> 0.72 = +12 pp), never in percent (§0.3)."""
    return "-" if old is None or new is None else f"{(new - old) * 100:+.0f} pp"


def eval_table(runs: list[dict]) -> tuple[list[str], list[list[str]]]:
    """Eval runs; each compared with the baseline that used the SAME eval set (same sha256)."""
    runs = [r for r in runs if r["kind"] == "eval"]
    header = ["#", "date", "commit", "iter", "label", "course", "set", "n",
              "r@1", "r@5", "r@10", "mrr", "query ms", "ctx chars", "r@5 vs base", "mrr vs base"]
    rows = []
    for number, run in enumerate(runs, start=1):
        m, eval_set = run["metrics"], run.get("eval_set", {})
        same_set = [r for r in runs if r["course"] == run["course"] and r.get("eval_set") == eval_set]
        base = pick_baseline(same_set)["metrics"]
        rows.append([
            str(number), run["run_id"][:10],
            (run["git_commit"] or "-") + ("*" if run["git_dirty"] else ""),
            run["iteration"] or "", run["label"] or "", run["course"],
            eval_set.get("sha256", "-")[:6], str(m["n"]),
            *[f"{m[key]:.2f}" for key in ("recall@1", "recall@5", "recall@10", "mrr")],
            f"{m['query_ms_median']:g}", f"{m['context_chars_median']:g}",
            pp(base["recall@5"], m["recall@5"]), pp(base["mrr"], m["mrr"]),
        ])
    return header, rows


def render(header: list[str], rows: list[list[str]], markdown: bool = False) -> str:
    widths = [max(len(cell) for cell in column) for column in zip(header, *rows)]
    if markdown:
        # Padded so the | line up in the terminal too; renders the same on GitHub.
        pad = lambda line: "| " + " | ".join(cell.ljust(w) for cell, w in zip(line, widths)) + " |"
        lines = [pad(header), "|" + "|".join("-" * (w + 2) for w in widths) + "|", *map(pad, rows)]
    else:
        lines = ["  ".join(cell.ljust(w) for cell, w in zip(line, widths)) for line in [header, *rows]]
    return "\n".join(lines + ["", "* = uncommitted code (git_dirty): cannot be reproduced"])
