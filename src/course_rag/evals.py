"""Retrieval evaluation: did the search find the page the eval set says is right?

The eval set (~/.course-rag/evals/<COURSE>.jsonl, private) is the golden set: each question lists
its expected sources (file + page, or file only for code). No LLM is involved (M11).

- rank      = position of the first correct hit (1 = best), None if not found
- recall@k  = share of questions with rank <= k
- MRR       = mean of 1/rank (0 when not found): rewards being near the top

Eval set v2 (E1, M36): every question has `source`, `style` and `split` (dev/test).
Multi-hop questions with `"match": "all"` count as found only when ALL expected sources are in the
results (rank = position of the last one); `rank_any` is kept too. `none` questions (answer not in
the material) and `canvas_page` questions (not indexed yet, Q13) are left out of the overall scores.
"""

from __future__ import annotations

import json
import math
import statistics
import time
from pathlib import Path

from course_rag.embed import Embedder
from course_rag.search import Hit, hybrid_search, search

KS = (1, 3, 5, 10)
CONTEXT_K = 5  # what search_notes will hand to Claude (0.9): the context it costs


NOT_SCORED = {"none", "canvas_page"}  # left out of the overall scores (see the module docstring)


def load_eval_set(path: Path, split: str | None = None) -> list[dict]:
    """All questions, or only one split ("dev"/"test"); a question without a split counts as dev."""
    questions = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return [q for q in questions if split is None or q.get("split", "dev") == split]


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


def all_found_rank(hits: list[Hit], expected: list[dict]) -> int | None:
    """Rank at which EVERY expected source has appeared (multi-hop); None if one is missing."""
    ranks = [first_correct_rank(hits, [e]) for e in expected]
    return None if not ranks or None in ranks else max(ranks)


def recall_at_k(ranks: list[int | None], k: int) -> float:
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks) if ranks else 0.0


def mrr(ranks: list[int | None]) -> float:
    return sum(1 / r for r in ranks if r is not None) / len(ranks) if ranks else 0.0


def p95(values: list[float]) -> float:
    """Nearest-rank 95th percentile. With few values (e.g. 12) this is close to the maximum."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def evaluate(index: dict, embedder: Embedder, questions: list[dict], k_max: int = 10,
             hybrid: bool = False, bm25_weight: float = 1.0) -> list[dict]:
    """Run every question through the real search; one result per question."""
    embedder.embed_query("warm up")  # the first call may load the model: never time a cold start
    results = []
    for q in questions:
        t0 = time.perf_counter()
        qv = embedder.embed_query(q["question"])
        if hybrid:  # Q9: vector + BM25 fused with RRF
            hits = hybrid_search(index, qv, q["question"], k=k_max, course=q["course"], bm25_weight=bm25_weight)
        else:
            hits = search(index, qv, k=k_max, course=q["course"])
        query_ms = (time.perf_counter() - t0) * 1000  # embed query + search (index already loaded)
        rank_any = first_correct_rank(hits, q["expected"])
        match_all = q.get("match") == "all"
        results.append({
            "id": q["id"], "source": q.get("source", "other"), "style": q.get("style", []),
            "match_all": match_all, "rank_any": rank_any,
            "rank": all_found_rank(hits, q["expected"]) if match_all else rank_any,
            "query_ms": round(query_ms, 1),
            "context_chars": sum(len(h.text) for h in hits[:CONTEXT_K]),
            "top_hits": [h.id for h in hits[:CONTEXT_K]],  # for error analysis (kept private)
        })
    return results


def summarize(results: list[dict]) -> dict:
    """Overall scores (none and canvas_page left out), per source and per style, multi-hop
    all vs any, plus latency and context size."""
    def scores(rs: list[dict], key: str = "rank") -> dict:
        ranks = [r[key] for r in rs]
        return {"n": len(rs), **{f"recall@{k}": round(recall_at_k(ranks, k), 3) for k in KS},
                "mrr": round(mrr(ranks), 3)}

    scored = [r for r in results if r["source"] not in NOT_SCORED]
    multi = [r for r in scored if r["match_all"]]
    latencies = [r["query_ms"] for r in results]
    return {
        **scores(scored),
        "n_not_scored": {s: sum(r["source"] == s for r in results) for s in sorted(NOT_SCORED)},
        "query_ms_median": round(statistics.median(latencies), 1),
        "query_ms_p95": round(p95(latencies), 1),
        "context_chars_median": statistics.median(r["context_chars"] for r in results),
        "by_source": {s: scores([r for r in results if r["source"] == s])
                      for s in sorted({r["source"] for r in results} - {"none"})},
        "by_style": {s: scores([r for r in scored if s in r["style"]])
                     for s in sorted({s for r in scored for s in r["style"]})},
        "multi_hop": {"all": scores(multi), "any": scores(multi, "rank_any")} if multi else {},
    }
