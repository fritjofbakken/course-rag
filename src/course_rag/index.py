"""Pipeline step 5: chunks + vectors -> one index file on disk, and back again.

The index holds every chunk of every course (M4) with its text, metadata and vector, plus the
name of the embedding model. Search (0.5) only reads this file; it never embeds documents again.

ITER-0: one JSON file, every float written as text (readable, but big and slow to load).
Binary vectors (.npy) in S3; a vector database (Chroma) in S5.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

try:
    import fcntl  # file locks between processes (macOS, Linux); missing on Windows
except ImportError:  # pragma: no cover
    fcntl = None

from course_rag.chunk import Chunk

INDEX_VERSION = 1
_thread_lock = threading.Lock()  # writers in this process (the server's background jobs)


@contextmanager
def write_lock(path: Path):
    """One writer at a time: a thread lock inside the process, a file lock between processes
    (the CLI and the server can both write). Readers need no lock: see save_index."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with _thread_lock, open(path.with_name(path.name + ".lock"), "w") as lock_file:
        if fcntl:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
        yield


def load_index(path: Path) -> dict:
    """The whole index, or an empty one if nothing has been ingested yet."""
    if not path.exists():
        return {"version": INDEX_VERSION, "model": None, "dim": None, "chunks": []}
    return json.loads(path.read_text())


def save_index(path: Path, course: str, chunks: list[Chunk], vectors: list[list[float]], model: str,
               files: list[dict] | None = None) -> int:
    """Replace one course in the index; other courses stay. Returns the file size in bytes.

    Atomic write: the new index goes to a temp file in the same folder, then os.replace swaps it in.
    A reader sees either the whole old file or the whole new one, never half a file; a crash before
    the swap leaves the old index untouched. The old index is kept as index.json.bak."""
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors")
    with write_lock(path):  # read-modify-write: two writers must not both start from the same old index
        return _save_locked(path, course, chunks, vectors, model, files)


def _save_locked(path: Path, course: str, chunks: list[Chunk], vectors: list[list[float]], model: str,
                 files: list[dict] | None) -> int:
    index = load_index(path)
    others = [c for c in index["chunks"] if c["course"] != course]
    if others and index["model"] != model:
        # Vectors from different models live in different spaces and cannot be compared (§13).
        raise ValueError(
            f"The index holds other courses embedded with {index['model']!r}, not {model!r}. "
            "Never mix models: re-ingest every course with the new model instead."
        )

    new = [{**asdict(chunk), "vector": vector} for chunk, vector in zip(chunks, vectors)]
    index.update(
        version=INDEX_VERSION,
        model=model,
        dim=len(vectors[0]) if vectors else index["dim"],
        chunks=others + new,
    )
    # One row per file of the course (doc_type, pages, sha256; K16, A3). Replaced with the course's
    # chunks; a caller without the table drops the old one rather than keep a stale one.
    index.setdefault("files", {}).pop(course, None)
    if files is not None:
        index["files"][course] = files
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(index))
        if path.exists():
            shutil.copy2(path, path.with_name(path.name + ".bak"))
        os.replace(tmp, path)  # atomic on the same file system
    finally:
        tmp.unlink(missing_ok=True)  # only left if something failed before the swap
    return path.stat().st_size
