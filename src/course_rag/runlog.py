"""Run log (experiment tracking, §0.4): every measured run appends one line to results.jsonl.

Each record says WHAT was measured (metrics), WITH WHICH settings (config) and ON WHICH code
(git commit + dirty flag), so every number can be traced back and reproduced.
Numbers only: the file is committed and public, so it never holds course text or question text.
"""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
# Only changes here can change a measured number. The run log itself and docs are left out,
# otherwise every run after the first would count as "dirty".
# ":/" = relative to the repository root, not to the folder git is run in.
CODE_PATHS = [":/src", ":/pyproject.toml", ":/uv.lock"]


def _git(*args: str) -> str | None:
    """Run git in this package's folder; None if git or the repository is missing."""
    try:
        result = subprocess.run(["git", *args], cwd=PACKAGE_DIR, capture_output=True,
                                text=True, timeout=5, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


def git_info() -> dict:
    commit = _git("rev-parse", "--short", "HEAD")
    changes = _git("status", "--porcelain", "--", *CODE_PATHS)
    return {"git_commit": commit, "git_dirty": None if changes is None else bool(changes)}


def _version() -> str:
    try:
        return version("course-rag")
    except PackageNotFoundError:
        return "unknown"


def make_record(kind: str, course: str, config: dict, metrics: dict,
                iteration: str | None = None, label: str | None = None) -> dict:
    """One run: kind is "ingest" or "eval"; iteration/label are optional (e.g. "S1", "batch=64")."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    git = git_info()
    return {
        "run_id": f"{now}-{git['git_commit'] or 'nogit'}",
        "kind": kind, "iteration": iteration, "label": label,
        **git, "version": _version(), "course": course,
        "config": config, "metrics": metrics,
        "machine": {"platform": f"{platform.system()}-{platform.machine()}",
                    "python": platform.python_version()},
    }


def append_record(path: Path, record: dict) -> None:
    """JSON Lines: one record per line, only ever appended (old runs are never rewritten)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
