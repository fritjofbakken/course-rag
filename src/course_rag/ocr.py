"""F3a: read the text in a page image (OCR) for thin pages, with a cache (M39, M41).

Every OCR engine has the same interface (OcrEngine below), so ingest does not care which one runs:
- MacOcr: Apple Vision via `ocrmac` (macOS only), the default on a Mac.
- RapidOcr: ONNX models via `rapidocr-onnxruntime`, works on macOS / Windows / Linux.
Both live in the optional `ocr` dependency group and are imported only when used.

Cache: ~/.course-rag/ocr/<course>/<SHA-256 of the PDF, 16 hex>/p<page>-<engine>.txt
Same idea as pages.py: keyed by file content, so an unchanged PDF is never OCR'd twice.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

import pypdfium2 as pdfium

from course_rag.boilerplate import MIN_REMAINING, clean_by_file
from course_rag.chunk import Chunk
from course_rag.config import courses_dir, data_dir
from course_rag.pages import file_sha256

OCR_SCALE = 2  # render at 2x (144 dpi): small figure labels need the pixels (OCR pilot, M41)


class OcrEngine(Protocol):
    name: str  # part of the cache key, so text from different engines is never mixed

    def read(self, image) -> str: ...  # a PIL image in, the recognised lines joined by "\n" out


class MacOcr:
    name = "ocrmac"

    def read(self, image) -> str:
        from ocrmac import ocrmac
        return "\n".join(text for text, _conf, _box in ocrmac.OCR(image).recognize())


class RapidOcr:
    name = "rapidocr"

    def __init__(self) -> None:
        from rapidocr_onnxruntime import RapidOCR
        self._model = RapidOCR()  # loads the ONNX models once (~1 s), not per page

    def read(self, image) -> str:
        import numpy as np
        result, _ = self._model(np.array(image))
        return "\n".join(text for _box, text, _score in (result or []))


def default_engine() -> OcrEngine | None:
    """ocrmac on a Mac, rapidocr elsewhere; None if the `ocr` group is not installed (ingest warns)."""
    try:
        if sys.platform == "darwin":
            import ocrmac  # noqa: F401  (only checks that it is installed)
            return MacOcr()
        return RapidOcr()
    except ImportError:
        return None


def add_ocr_text(course: str, chunks: list[Chunk], texts: list[str], engine: OcrEngine) -> tuple[list[str], int]:
    """The texts to embed, with OCR text appended on thin PDF pages; also how many pages got OCR.

    Thin = < MIN_REMAINING chars left after boilerplate removal, judged on the ORIGINAL page text
    (the same rule as Q12-A and `figure: likely`, M41). `texts` may already be cleaned (Q12-A)."""
    stripped = clean_by_file([c.file for c in chunks], [c.text for c in chunks], min_remaining=0)
    out, n = list(texts), 0
    for i, (chunk, real) in enumerate(zip(chunks, stripped)):
        if chunk.page is None or len(real) >= MIN_REMAINING:
            continue
        if found := ocr_page(course, chunk.file, chunk.page, engine).strip():
            out[i], n = f"{texts[i]}\n\n{found}", n + 1
    return out, n


def _cache_dir(course: str, file: str) -> Path:
    return data_dir() / "ocr" / course / file_sha256(courses_dir() / course / file)[:16]


def cached_ocr_text(course: str, file: str, page: int) -> str | None:
    """OCR text of a page from the cache, for DISPLAY (M41); never runs an engine.
    None if the page was never OCR'd (e.g. ingest ran with --ocr 0) or the PDF is gone."""
    try:
        found = sorted(_cache_dir(course, file).glob(f"p{page}-*.txt"))
    except OSError:
        return None
    return (found[0].read_text().strip() or None) if found else None


def ocr_page(course: str, file: str, page: int, engine: OcrEngine) -> str:
    """The OCR text of one PDF page (1-based). Runs the engine only the first time (then cached)."""
    pdf_path = courses_dir() / course / file
    out = _cache_dir(course, file) / f"p{page}-{engine.name}.txt"
    if not out.exists():
        image = pdfium.PdfDocument(pdf_path)[page - 1].render(scale=OCR_SCALE).to_pil()
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        tmp.write_text(engine.read(image))
        tmp.replace(out)  # atomic, like pages.py
    return out.read_text()
