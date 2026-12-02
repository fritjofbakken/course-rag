"""Pipeline step 5: chunks + vectors -> one index file on disk, and back again.

The index holds every chunk of every course (M4) with its text, metadata and vector, plus the
name of the embedding model. Search (0.5) only reads this file; it never embeds documents again.

ITER-0: one JSON file, every float written as text (readable, but big and slow to load).
Binary vectors (.npy) in S3; a vector database (Chroma) in S5.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from course_rag.chunk import Chunk

INDEX_VERSION = 1


def load_index(path: Path) -> dict:
    """The whole index, or an empty one if nothing has been ingested yet."""
    if not path.exists():
        return {"version": INDEX_VERSION, "model": None, "dim": None, "chunks": []}
    return json.loads(path.read_text())


def save_index(path: Path, course: str, chunks: list[Chunk], vectors: list[list[float]], model: str) -> int:
    """Replace one course in the index; other courses stay. Returns the file size in bytes."""
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors")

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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index))
    return path.stat().st_size
