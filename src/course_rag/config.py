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
