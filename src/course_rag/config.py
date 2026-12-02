"""Where course-rag keeps its data. All paths are derived from one root folder.

The root defaults to ~/.course-rag and can be overridden with the COURSE_RAG_HOME
environment variable (tests use this to point at a temporary folder).
"""

import os
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("COURSE_RAG_HOME", "~/.course-rag")).expanduser()


def courses_dir() -> Path:
    """Extracted course files, one subfolder per course code."""
    return data_dir() / "courses"


def results_path() -> Path:
    """Where run records go (§0.4): env var (tests) > the repo's docs/ (a development checkout)
    > the data dir (an installed tool, e.g. a friend's `uv tool install`)."""
    if env := os.environ.get("COURSE_RAG_RESULTS"):
        return Path(env).expanduser()
    repo = Path(__file__).resolve().parents[2]  # src/course_rag/config.py -> repo root
    if (repo / ".git").exists() and (repo / "pyproject.toml").exists():
        return repo / "docs" / "results.jsonl"
    return data_dir() / "results.jsonl"


def index_path() -> Path:
    """The search index: chunks, metadata and vectors for all courses (M4)."""
    return data_dir() / "index" / "index.json"
