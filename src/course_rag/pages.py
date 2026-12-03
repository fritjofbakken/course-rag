"""F1: look up one page and render it to a PNG on demand, with a cache (M41).

Used by `get_page_image` (F2) and later by T3's `get_page` / `list_files`, so they share one
lookup with the same error messages.

Cache: ~/.course-rag/pages/<course>/<SHA-256 of the PDF, 16 hex>/p<page>-w<width>.png
The key is the file's content hash, not its name: a re-exported PDF with the same name gets new
images, an unchanged file is never rendered twice.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pypdfium2 as pdfium

from course_rag.config import courses_dir, data_dir

DISPLAY_WIDTH = 1024  # px: ~1 050 image tokens for a 4:3 slide (M41)
_hashes: dict[tuple[str, int, int], str] = {}  # (path, size, mtime) -> sha256: hash each file once per process


class PageNotFound(ValueError):
    """The course, file or page is not in the index (the message says what is available)."""


def find_page(index: dict, course: str, file: str, page: int) -> dict:
    """The indexed chunk for one PDF page, or PageNotFound with a helpful message."""
    in_course = [c for c in index["chunks"] if c["course"] == course]
    if not in_course:
        courses = sorted({c["course"] for c in index["chunks"]})
        raise PageNotFound(f"No course {course!r} in the index. Available: {', '.join(courses)}")
    pages = sorted(c["page"] for c in in_course if c["file"] == file and c["page"] is not None)
    if not pages:
        raise PageNotFound(f"No PDF {file!r} in {course}. Use the file path exactly as a search hit shows it.")
    if page not in pages:
        raise PageNotFound(f"{file} has PDF pages {pages[0]}-{pages[-1]}; there is no page {page}.")
    return next(c for c in in_course if c["file"] == file and c["page"] == page)


def file_sha256(path: Path) -> str:
    """SHA-256 of the file, read in 1 MiB blocks; remembered while size and mtime are unchanged."""
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key not in _hashes:
        digest = hashlib.sha256()
        with path.open("rb") as f:
            while block := f.read(1 << 20):
                digest.update(block)
        _hashes[key] = digest.hexdigest()
    return _hashes[key]


def render_page(course: str, file: str, page: int, width: int = DISPLAY_WIDTH) -> Path:
    """Path to a PNG of the page, `width` px wide. Rendered only the first time (then cached)."""
    pdf_path = courses_dir() / course / file
    out = data_dir() / "pages" / course / file_sha256(pdf_path)[:16] / f"p{page}-w{width}.png"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        pdf_page = pdfium.PdfDocument(pdf_path)[page - 1]  # our page numbers are 1-based
        image = pdf_page.render(scale=width / pdf_page.get_width()).to_pil()
        tmp = out.with_suffix(".tmp")
        image.save(tmp, format="PNG")
        tmp.replace(out)  # atomic: a half-written file is never seen as cached
    return out
