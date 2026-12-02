"""Retrieval evaluation: did the search find the page the eval set says is right?

The eval set (~/.course-rag/evals/<COURSE>.jsonl, private) is the golden set: each question lists
its expected sources (file + page, or file only for code). No LLM is involved (M11).

- rank      = position of the first correct hit (1 = best), None if not found
- recall@k  = share of questions with rank <= k
- MRR       = mean of 1/rank (0 when not found): rewards being near the top
"""

from __future__ import annotations

import json
import math
import statistics
import time
from pathlib import Path

from course_rag.embed import Embedder
from course_rag.search import Hit, search

KS = (1, 3, 5, 10)
CONTEXT_K = 5  # what search_notes will hand to Claude (0.9): the context it costs


def load_eval_set(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def is_correct(hit: Hit, expected: list[dict]) -> bool:
    """Same file, and the same page when the eval line gives one (code files: file-level match)."""
    return any(
        hit.file == e["file"] and ("page" not in e or hit.page == e["page"])
        for e in expected
    )


def first_correct_rank(hits: list[Hit], expected: list[dict]) -> int | None:
    for rank, hit in enumerate(hits, start=1):
        if is_correct(hit, expected):
            return rank
    return None


def recall_at_k(ranks: list[int | None], k: int) -> float:
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks) if ranks else 0.0


def mrr(ranks: list[int | None]) -> float:
    return sum(1 / r for r in ranks if r is not None) / len(ranks) if ranks else 0.0


def p95(values: list[float]) -> float:
    """Nearest-rank 95th percentile. With few values (e.g. 12) this is close to the maximum."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def evaluate(index: dict, embedder: Embedder, questions: list[dict], k_max: int = 10) -> list[dict]:
    """Run every question through the real search; one result per question."""
    embedder.embed_query("warm up")  # the first call may load the model: never time a cold start
    results = []
    for q in questions:
        t0 = time.perf_counter()
        hits = search(index, embedder.embed_query(q["question"]), k=k_max, course=q["course"])
        query_ms = (time.perf_counter() - t0) * 1000  # embed query + search (index already loaded)
        results.append({
            "id": q["id"], "type": q.get("type", "other"),
            "rank": first_correct_rank(hits, q["expected"]),
            "query_ms": round(query_ms, 1),
            "context_chars": sum(len(h.text) for h in hits[:CONTEXT_K]),
            "top_hits": [h.id for h in hits[:CONTEXT_K]],  # for error analysis (kept private)
        })
    return results


def summarize(results: list[dict]) -> dict:
    """recall@k and MRR overall and per question type, plus latency and context size."""
    def scores(rs: list[dict]) -> dict:
        ranks = [r["rank"] for r in rs]
        return {"n": len(rs), **{f"recall@{k}": round(recall_at_k(ranks, k), 3) for k in KS},
                "mrr": round(mrr(ranks), 3)}

    latencies = [r["query_ms"] for r in results]
    return {
        **scores(results),
        "query_ms_median": round(statistics.median(latencies), 1),
        "query_ms_p95": round(p95(latencies), 1),
        "context_chars_median": statistics.median(r["context_chars"] for r in results),
        "by_type": {t: scores([r for r in results if r["type"] == t])
                    for t in sorted({r["type"] for r in results})},
    }
