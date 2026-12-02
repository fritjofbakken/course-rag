"""Query time: question vector -> the k chunks whose vectors point most in the same direction.

Used by `course-rag search` (0.5) and later by the MCP server (0.9).

ITER-0: brute-force (exact) nearest-neighbour search in a pure Python loop, then a full sort.
Vectorized with NumPy + argpartition in S2; in C with OpenMP / NEON in Track C.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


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
