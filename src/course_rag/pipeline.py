"""Index one course from its source folder: extract -> chunk -> clean -> OCR -> embed -> store.

The single code path for (re)indexing, used by `course-rag ingest` (after unzipping) and by the
server's add_material job (after adding files). The source folder <courses_dir>/<course>/ is the
course's truth; the index is rebuilt from it for the whole course (v0: no incremental S4 yet).
"""

from __future__ import annotations

import resource
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from course_rag.boilerplate import clean_by_file
from course_rag.chunk import MAX_CHARS, Chunk, make_chunks
from course_rag.config import courses_dir, index_path, results_path
from course_rag.doctype import doc_type
from course_rag.embed import Embedder
from course_rag.exercises import update_course
from course_rag.extract import TextUnit, extract_course
from course_rag.index import save_index
from course_rag.pages import file_sha256
from course_rag import ocr as ocr_module
from course_rag.runlog import append_record, make_record

Progress = Callable[[int, int], None]  # (chunks embedded, chunks total)


@dataclass
class IndexRun:
    units: list[TextUnit]
    chunks: list[Chunk]
    dims: int
    size: int  # index file size in bytes
    n_ocr: int
    config: dict  # the settings an iteration changes (run log §0.4)
    metrics: dict  # what was measured, numbers only
    times: dict  # seconds per stage
    exercises: dict = field(default_factory=dict)  # {"files": {file: n}, "conflicts": [...], "notes": [...]}


def index_course(course: str, embedder: Embedder, *, boilerplate: int = 1, ocr: int = 1,
                 progress: Progress | None = None) -> IndexRun:
    t0 = time.perf_counter()
    units = extract_course(courses_dir() / course, course)
    t1 = time.perf_counter()
    chunks = make_chunks(units)
    t2 = time.perf_counter()
    texts = [c.text for c in chunks]
    files = [c.file for c in chunks]
    if boilerplate == 1:  # Q12: embed the cleaned text, store and show the original (citations unchanged)
        texts = clean_by_file(files, texts)
    engine = ocr_module.default_engine() if ocr else None
    if ocr and engine is None:
        print("warning: OCR is on but no OCR engine is installed (uv sync --group ocr): continuing without OCR",
              file=sys.stderr)
    n_ocr = 0
    if engine:  # F3a: thin pages get the text that is only in the image
        texts, n_ocr = ocr_module.add_ocr_text(course, chunks, texts, engine)
    if boilerplate == 2:  # M39 rule 4: clean page text + OCR text together
        texts = clean_by_file(files, texts)
    t3 = time.perf_counter()
    vectors = embed_with_progress(embedder, texts, progress)
    t4 = time.perf_counter()
    files = file_table(course, units)
    size = save_index(index_path(), course, chunks, vectors, embedder.name, files)
    t5 = time.perf_counter()
    exercises = update_course(course, units, files)  # A5: exercises and exam questions, every ingest
    t6 = time.perf_counter()

    pages = [u for u in units if u.page is not None]
    config = {"model": embedder.name, "chunking": "page", "max_chars": MAX_CHARS,
              "batch_size": getattr(embedder, "batch_size", None), "boilerplate": boilerplate, "store": "json",
              "ocr": engine.name if engine else 0}
    times = {"extract_s": t1 - t0, "chunk_s": t2 - t1, "ocr_s": t3 - t2, "embed_s": t4 - t3, "store_s": t5 - t4,
             "exercises_s": t6 - t5}
    metrics = {"files": len({u.file for u in units}), "pdf_pages": len(pages),
               "empty_pages": sum(1 for u in pages if not u.text), "chunks": len(chunks),
               "chunks_cut": sum(1 for u in units if len(u.text) > MAX_CHARS), "ocr_pages": n_ocr,
               **{k: round(v, 3) for k, v in times.items()},
               "index_mb": round(size / 1e6, 2), "peak_mem_mb": peak_memory_mb(),
               "exercises": sum(exercises["files"].values())}
    return IndexRun(units, chunks, len(vectors[0]) if vectors else 0, size, n_ocr, config, metrics, times, exercises)


def file_table(course: str, units: list[TextUnit]) -> list[dict]:
    """One row per extracted file: doc_type (doctype.py), PDF page count (None for other files), sha256."""
    by_file: dict[str, list[TextUnit]] = {}
    for u in units:
        by_file.setdefault(u.file, []).append(u)
    rows = []
    for file, file_units in by_file.items():
        pages = [u.text for u in file_units if u.page is not None]
        rows.append({"file": file, "doc_type": doc_type(course, file, pages or None),
                     "pages": len(pages) or None, "sha256": file_sha256(courses_dir() / course / file)})
    return rows


def embed_with_progress(embedder: Embedder, texts: list[str], progress: Progress | None) -> list[list[float]]:
    """Embed in slices so a caller can follow along. A slice is a whole number of the embedder's
    batches, so the Ollama calls (and the vectors) are the same as embedding everything at once."""
    step = getattr(embedder, "batch_size", 32) * 8
    vectors: list[list[float]] = []
    for start in range(0, len(texts), step):
        vectors += embedder.embed_documents(texts[start:start + step])
        if progress:
            progress(len(vectors), len(texts))
    return vectors


def log_ingest(course: str, run: IndexRun, extra: dict, iteration: str | None, label: str | None) -> dict:
    """Append the ingest record to the run log (§0.4). extra = metrics only the caller knows."""
    record = make_record("ingest", course, run.config, {**run.metrics, **extra}, iteration, label)
    append_record(results_path(), record)
    return record


def peak_memory_mb() -> float:
    """Peak resident memory of this process. ru_maxrss is bytes on macOS but kilobytes on Linux."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / 1e6 if sys.platform == "darwin" else peak / 1e3, 1)
