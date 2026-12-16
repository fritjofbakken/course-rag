"""Pipeline step 1: Canvas zip -> the course files we can index, on disk.

Input:  a Canvas course export (.zip) and a course code, e.g. "DAT575".
Output: <courses_dir>/<COURSE>/... with only supported files, plus a report.

Only selected members are extracted; the rest of the zip (videos, VM images,
the Canvas viewer) is never written to disk.
"""

from __future__ import annotations

import re
import shutil
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

# Files whose text we will extract later (extract.py).
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".pptx"}
# Plain-text files indexed as-is (decision M8: lab code and config matter).
TEXT_EXTENSIONS = {".txt", ".md", ".tex", ".py", ".c", ".h", ".cpp", ".hpp", ".cfg", ".sh"}
SUPPORTED_EXTENSIONS = DOCUMENT_EXTENSIONS | TEXT_EXTENSIONS

# macOS adds these when a zip is created in Finder; they are never course content.
JUNK_DIRS = {"__MACOSX"}
JUNK_FILES = {".DS_Store"}

# The course code becomes a folder name, so allow only safe characters.
COURSE_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

COPY_BUFFER = 1024 * 1024  # 1 MiB


@dataclass
class IngestReport:
    course: str
    dest: Path
    stripped_prefix: str
    selected: Counter[str] = field(default_factory=Counter)  # extension -> count
    skipped: Counter[str] = field(default_factory=Counter)  # extension -> count
    unsafe: list[str] = field(default_factory=list)  # member names we refused
    bytes_written: int = 0


def extension(name: str) -> str:
    """Lower-case extension like '.pdf', or '(none)'."""
    return PurePosixPath(name).suffix.lower() or "(none)"


def is_safe_member(name: str) -> bool:
    """Reject names that could write outside the target folder ("zip slip")."""
    path = PurePosixPath(name)
    return not path.is_absolute() and ".." not in path.parts


def is_supported(name: str) -> bool:
    """Should this zip member be extracted? Pure function: easy to unit-test."""
    path = PurePosixPath(name)
    if name.endswith("/"):  # directory entry
        return False
    if path.name in JUNK_FILES or JUNK_DIRS.intersection(path.parts):
        return False
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def common_dir_prefix(names: list[str]) -> tuple[str, ...]:
    """The folder path shared by all names, as a tuple of parts.

    For a Canvas export this is ('<export-name>', 'viewer', 'files'). We compute it
    instead of hard-coding it, so other export layouts also get clean paths (D6).
    """
    parents = [PurePosixPath(n).parent.parts for n in names]
    prefix: list[str] = []
    for level in zip(*parents):  # walk folder levels while all names agree
        if all(part == level[0] for part in level):
            prefix.append(level[0])
        else:
            break
    return tuple(prefix)


def check_course_code(course: str) -> None:
    if not COURSE_CODE_RE.match(course):
        raise ValueError(f"Invalid course code {course!r}: use 1-40 letters, digits, '-' or '_'.")


def ingest_zip(zip_path: Path, course: str, courses_root: Path) -> IngestReport:
    """Extract the supported files of one course zip into courses_root/<course>/.

    Re-running replaces the course folder completely, so files that disappeared
    from a newer zip do not linger on disk. (add_material in material.py adds
    instead: it reuses extract_supported() but never removes existing files.)
    """
    check_course_code(course)

    final_dir = courses_root / course
    staging_dir = courses_root / f".{course}.staging"
    if staging_dir.exists():  # leftover from a crashed run
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True)

    try:
        report = extract_supported(zip_path, staging_dir, course)
        report.dest = final_dir
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    # Swap the new folder in. Not fully atomic (brief window with no folder),
    # but the old version is only removed after the new one is complete.
    if final_dir.exists():
        shutil.rmtree(final_dir)
    staging_dir.rename(final_dir)
    return report


def extract_supported(zip_path: Path, staging_dir: Path, course: str, max_bytes: int | None = None) -> IngestReport:
    """Write the zip's supported, safe members into staging_dir (common folder prefix stripped).
    Unsafe names ("zip slip") are refused and listed in the report. max_bytes caps the total size."""
    with zipfile.ZipFile(zip_path) as zf:
        selected = []
        skipped: Counter[str] = Counter()
        unsafe: list[str] = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            if not is_safe_member(info.filename):
                unsafe.append(info.filename)
            elif is_supported(info.filename):
                selected.append(info)
            else:
                skipped[extension(info.filename)] += 1

        total = sum(i.file_size for i in selected)
        if max_bytes is not None and total > max_bytes:
            raise ValueError(f"The supported files in the zip are {total / 1e6:.0f} MB; "
                             f"the limit is {max_bytes / 1e6:.0f} MB.")
        prefix = common_dir_prefix([i.filename for i in selected])
        report = IngestReport(
            course=course,
            dest=staging_dir,
            stripped_prefix="/".join(prefix),
            skipped=skipped,
            unsafe=unsafe,
        )

        staging_resolved = staging_dir.resolve()
        for info in selected:
            relative_parts = PurePosixPath(info.filename).parts[len(prefix):]
            target = staging_dir.joinpath(*relative_parts)
            # Second line of defence against zip slip (e.g. symlink tricks).
            if not target.resolve().is_relative_to(staging_resolved):
                report.unsafe.append(info.filename)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            # Stream in blocks: never hold a whole file in memory.
            with zf.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, COPY_BUFFER)
            report.selected[extension(info.filename)] += 1
            report.bytes_written += info.file_size
    return report


def format_report(report: IngestReport) -> str:
    def counts(counter: Counter[str]) -> str:
        return ", ".join(f"{ext} {n}" for ext, n in counter.most_common()) or "none"

    lines = [
        f"Ingested {report.course} -> {report.dest}",
        f"  stripped prefix: {report.stripped_prefix or '(none)'}",
        f"  selected {sum(report.selected.values())} files "
        f"({report.bytes_written / 1e6:.1f} MB): {counts(report.selected)}",
        f"  skipped {sum(report.skipped.values())} files: {counts(report.skipped)}",
    ]
    if report.unsafe:
        lines.append(f"  REFUSED {len(report.unsafe)} unsafe paths: {report.unsafe}")
    return "\n".join(lines)
