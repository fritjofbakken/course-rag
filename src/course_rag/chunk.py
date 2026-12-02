"""Pipeline step 3: units of text -> chunks, the pieces we embed and search.

Each chunk becomes one vector and one possible search hit, with exactly one citation
(a PDF page or a line range).
ITER-0: one unit = one chunk (a whole page or a whole file). Split into windows in Q2/Q5.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from course_rag.extract import TextUnit

log = logging.getLogger(__name__)

# ~1 500 tokens (chars / 4): every chunk fits the smallest model we compare (embeddinggemma, 2 048 tokens, Q7).
MAX_CHARS = 6000


@dataclass
class Chunk:
    id: str
    course: str
    file: str
    text: str
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None


def chunk_id(course: str, file: str, page: int | None, line_start: int | None, line_end: int | None) -> str:
    """Readable, deterministic id: the same page always gets the same id."""
    location = f"p{page}" if page is not None else f"L{line_start}-{line_end}"
    return f"{course}:{file}:{location}"


def make_chunks(units: list[TextUnit]) -> list[Chunk]:
    chunks = []
    for unit in units:
        if not unit.text.strip():  # empty page: counted by extract, nothing to search
            continue
        text, line_end = unit.text, unit.line_end
        if len(text) > MAX_CHARS:
            # ITER-0: cut at a fixed length, the rest is lost. Split into windows in Q2/Q5.
            log.warning("%s is %d chars, cut to %d", unit.file, len(text), MAX_CHARS)
            text = text[:MAX_CHARS]
            if unit.line_start is not None:  # keep the citation honest: only the lines we kept
                line_end = unit.line_start + len(text.splitlines()) - 1
        chunks.append(Chunk(
            id=chunk_id(unit.course, unit.file, unit.page, unit.line_start, line_end),
            course=unit.course, file=unit.file, text=text,
            page=unit.page, line_start=unit.line_start, line_end=line_end,
        ))
    return chunks
