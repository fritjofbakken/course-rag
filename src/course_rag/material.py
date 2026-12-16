"""Add material (a file, a folder or a zip on this Mac) to a course's source folder (A6).

Adds, never removes: unlike `course-rag ingest` (which replaces the folder from a new export),
existing files stay. A file whose SHA-256 is already in the course is skipped (idempotent), and a
different file with a name that already exists is skipped too, never overwritten.
The caller then re-indexes the whole course (pipeline.index_course).
"""

from __future__ import annotations

import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from course_rag.ingest import SUPPORTED_EXTENSIONS, check_course_code, extension, extract_supported, is_supported
from course_rag.pages import file_sha256

MAX_ADD_BYTES = 500 * 1024 * 1024  # per call, supported files only; the largest course so far is 31 MB


@dataclass
class AddResult:
    added: list[str] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)  # {"file": ..., "reason": ...}


def resolve_source(path: str, courses_root: Path) -> Path:
    """The real path (symlinks followed), or ValueError with a sentence the user can read."""
    source = Path(path).expanduser()
    if not source.exists():
        raise ValueError(f"No file or folder at {path}.")
    real = source.resolve()
    if not real.is_relative_to(Path.home().resolve()):
        raise ValueError(f"Only files inside your home folder can be added, not {real}.")
    if real.is_relative_to(courses_root.resolve()):
        raise ValueError("That path is inside course-rag's own data folder.")
    if real.is_file() and real.suffix.lower() != ".zip" and not is_supported(real.name):
        raise ValueError(f"Unsupported file type {extension(real.name)}. Supported: a folder, .zip, "
                         f"{', '.join(sorted(SUPPORTED_EXTENSIONS))}.")
    return real


def stage(source: Path, staging: Path, course: str, result: AddResult) -> None:
    """Copy the supported files of source into staging. Unsupported files in a zip or folder are
    reported once per file type; files that are not really inside the home folder are refused."""
    unsupported: Counter[str] = Counter()
    if source.is_file() and source.suffix.lower() == ".zip":
        report = extract_supported(source, staging, course, max_bytes=MAX_ADD_BYTES)
        unsupported = report.skipped
        result.skipped += [{"file": name, "reason": "unsafe path in zip (refused)"} for name in report.unsafe]
    elif source.is_file():
        _check_size(source.stat().st_size)
        shutil.copy2(source, staging / source.name)
    else:
        home = Path.home().resolve()
        files = [f for f in sorted(source.rglob("*")) if f.is_file()]
        wanted = []
        for f in files:
            name = f"{source.name}/{f.relative_to(source).as_posix()}"  # keep the folder's own name
            if not f.resolve().is_relative_to(home):  # e.g. a symlink inside the folder pointing out
                result.skipped.append({"file": name, "reason": "points outside the home folder (refused)"})
            elif is_supported(name):
                wanted.append((f, name))
            elif f.name != ".DS_Store":
                unsupported[extension(name)] += 1
        _check_size(sum(f.stat().st_size for f, _ in wanted))
        for f, name in wanted:
            (staging / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, staging / name)
    result.skipped += [{"file": f"*{ext} ({n} files)", "reason": "unsupported file type"}
                       for ext, n in sorted(unsupported.items())]


def _check_size(total: int) -> None:
    if total > MAX_ADD_BYTES:
        raise ValueError(f"The material is {total / 1e6:.0f} MB; the limit is {MAX_ADD_BYTES / 1e6:.0f} MB.")


def add_material(course: str, path: str, courses_root: Path) -> AddResult:
    """Copy new files into courses_root/<course>/ (created if missing). Returns what was added/skipped."""
    check_course_code(course)
    source = resolve_source(path, courses_root)
    dest = courses_root / course
    staging = courses_root / f".{course}.adding"
    shutil.rmtree(staging, ignore_errors=True)  # leftover from a crashed run
    staging.mkdir(parents=True)
    result = AddResult()
    try:
        stage(source, staging, course, result)
        existing = {file_sha256(p) for p in dest.rglob("*") if p.is_file()} if dest.exists() else set()
        for f in sorted(p for p in staging.rglob("*") if p.is_file()):
            name = f.relative_to(staging).as_posix()
            digest = file_sha256(f)
            if digest in existing:
                result.skipped.append({"file": name, "reason": "already in the course (same SHA-256)"})
                continue
            target = dest / name
            if target.exists():
                result.skipped.append({"file": name, "reason": "a different file with this name exists; not overwritten"})
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            f.rename(target)  # same file system: a move, not a copy
            existing.add(digest)
            result.added.append(name)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return result
