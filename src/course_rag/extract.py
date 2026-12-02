"""Pipeline step 2: course files on disk -> units of text with a location.

A unit is the smallest piece of text that has its own citation: a PDF page,
or a whole text/code file with its line range. Nothing is written to disk;
the units go straight to chunking (chunk.py).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from course_rag.ingest import JUNK_FILES, TEXT_EXTENSIONS

log = logging.getLogger(__name__)


@dataclass
class TextUnit:
    course: str
    file: str  # path relative to the course folder, e.g. "Labs/Lab1/run.cfg"
    text: str
    # Location: a page (PDF) or a line range (text/code), never both.
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None


def extract_text_file(path: Path, course: str, file: str) -> list[TextUnit]:
    """Read a text or code file as one unit that covers all of its lines."""
    # errors="replace": a stray non-UTF-8 byte becomes '�' instead of crashing ingest.
    text = path.read_text(encoding="utf-8", errors="replace")
    n_lines = len(text.splitlines()) or 1
    return [TextUnit(course=course, file=file, text=text, line_start=1, line_end=n_lines)]


def extract_pdf(path: Path, course: str, file: str) -> list[TextUnit]:
    """One unit per PDF page. Page numbers are 1-based PDF page indices,
    not the number printed on the slide (eval questions use the same numbering).

    Empty pages (scanned images, figure-only slides) are kept with text "" so the
    report can count them; chunking drops them later.
    """
    # ITER-0: pypdf with default settings. Compared with pypdfium2 in Q8.
    reader = PdfReader(path)
    return [
        TextUnit(course=course, file=file, text=(page.extract_text() or "").strip(), page=number)
        for number, page in enumerate(reader.pages, start=1)
    ]


def extract_docx(path: Path, course: str, file: str) -> list[TextUnit]:
    """Whole Word document as one unit; each paragraph becomes one line.

    Word files have no reliable page numbers, so the citation is a line range.
    """
    # ITER-0: paragraphs only; text inside tables is not extracted.
    text = "\n".join(p.text for p in Document(path).paragraphs)
    n_lines = len(text.splitlines()) or 1
    return [TextUnit(course=course, file=file, text=text, line_start=1, line_end=n_lines)]


# Registry (M7): file extension -> extractor. A new format = one new function + one line here.
Extractor = Callable[[Path, str, str], list[TextUnit]]
EXTRACTORS: dict[str, Extractor] = {".pdf": extract_pdf, ".docx": extract_docx}
EXTRACTORS.update({ext: extract_text_file for ext in TEXT_EXTENSIONS})


def extract_course(course_dir: Path, course: str) -> list[TextUnit]:
    """Extract every supported file under course_dir (as written by ingest)."""
    units: list[TextUnit] = []
    for path in sorted(course_dir.rglob("*")):  # sorted: same order on every run
        if not path.is_file() or path.name in JUNK_FILES:  # e.g. .DS_Store made by Finder
            continue
        extractor = EXTRACTORS.get(path.suffix.lower())
        if extractor is None:
            log.warning("no extractor for %s, skipped", path.name)
            continue
        units.extend(extractor(path, course, path.relative_to(course_dir).as_posix()))
    return units
