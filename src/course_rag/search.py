"""Query time: question vector -> the k chunks whose vectors point most in the same direction.

Used by `course-rag search` (0.5) and later by the MCP server (0.9).

ITER-0: brute-force (exact) nearest-neighbour search in a pure Python loop, then a full sort.
Vectorized with NumPy + argpartition in S2; in C with OpenMP / NEON in Track C.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from course_rag.bm25 import BM25
from course_rag.ocr import cached_ocr_text

RRF_K = 60  # the standard constant: damps the gap between rank 1 and rank 2
CANDIDATES = 50  # how deep each list goes into the fusion


@dataclass
class Hit:
    score: float  # cosine similarity: only the ranking matters, not the absolute value
    id: str
    course: str
    file: str
    text: str
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None


def cosine(a: list[float], b: list[float]) -> float: # the closer to 1, the more similar. further from 1, less similar!
    """cos = (a · b) / (|a| · |b|): 1 = same direction, 0 = unrelated, -1 = opposite."""
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def search(index: dict, query_vector: list[float], k: int = 5, course: str | None = None) -> list[Hit]:
    """The k best chunks for the query, best first. `course` limits the search to one course."""
    if index["dim"] is not None and len(query_vector) != index["dim"]:
        raise ValueError(f"query has {len(query_vector)} dims, index has {index['dim']}")

    scored = []
    # ITER-0: score every chunk in a Python loop (brute force), one cosine at a time ...
    for chunk in index["chunks"]:
        if course is not None and chunk["course"] != course:
            continue  # metadata filter
        scored.append((cosine(query_vector, chunk["vector"]), chunk))
    # ... then sort ALL of them although only k are needed. NumPy + argpartition in S2.
    scored.sort(key=lambda pair: pair[0], reverse=True)

    return [
        Hit(score=score, **{key: value for key, value in chunk.items() if key != "vector"})
        for score, chunk in scored[:k]
    ]


def rrf(rankings: list[list[str]], weights: list[float] | None = None, k_rrf: int = RRF_K) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion: each list gives weight/(k_rrf + rank); summed per id, best first.
    Uses only ranks, so a cosine (0.6) and a BM25 score (12.3) never have to be compared.
    Weights (Q9c): a list we trust less (BM25) counts less; default all 1."""
    weights = weights or [1.0] * len(rankings)
    fused: dict[str, float] = {}
    for ranking, weight in zip(rankings, weights):
        for rank, id_ in enumerate(ranking, start=1):
            fused[id_] = fused.get(id_, 0.0) + weight / (k_rrf + rank)
    return sorted(fused.items(), key=lambda pair: pair[1], reverse=True)


def hybrid_search(index: dict, query_vector: list[float], query: str, k: int = 5, course: str | None = None,
                  ocr_text: Callable[[str, str, int], str | None] = cached_ocr_text,
                  bm25_weight: float = 1.0) -> list[Hit]:
    """Q9: dense (vector) + sparse (BM25 over page text + OCR text) top-50 lists, fused with RRF.
    Hit.score is then the RRF score (about 0.01-0.03), not a cosine."""
    dense = search(index, query_vector, k=CANDIDATES, course=course)
    # ITER-0 style: BM25 is rebuilt on every call (~700 pages); built once at start-up in S6.
    chunks = [c for c in index["chunks"] if course is None or c["course"] == course]
    docs = [c["text"] + " " + ((c["page"] and ocr_text(c["course"], c["file"], c["page"])) or "")
            for c in chunks]
    sparse = [chunks[i]["id"] for i in BM25(docs).rank(query, k=CANDIDATES)]

    by_id = {h.id: h for h in dense}
    for c in chunks:  # BM25-only hits are not in `dense`: make Hits for them too
        if c["id"] not in by_id:
            by_id[c["id"]] = Hit(score=0.0, **{key: v for key, v in c.items() if key != "vector"})
    fused = rrf([[h.id for h in dense], sparse], weights=[1.0, bm25_weight])
    return [replace(by_id[id_], score=score) for id_, score in fused[:k]]
