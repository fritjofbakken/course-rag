import zipfile

import pytest

from course_rag.ingest import common_dir_prefix, ingest_zip, is_safe_member, is_supported

EXPORT = "DAT999-export/viewer/files"


def make_zip(path, members: dict[str, bytes]):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def canvas_like_zip(tmp_path):
    """A tiny zip shaped like a real Canvas export (see PLAN.md §5)."""
    return make_zip(
        tmp_path / "export.zip",
        {
            f"{EXPORT}/Lectures/L1.PDF": b"%PDF fake",
            f"{EXPORT}/Labs/lab1/run.cfg": b"topology = torus;",
            f"{EXPORT}/Uploaded Media/lecture.mp4": b"video",
            f"{EXPORT}/.DS_Store": b"junk",
            "DAT999-export/index.html": b"<html>",
            "__MACOSX/DAT999-export/._L1.pdf": b"junk",
        },
    )


@pytest.mark.parametrize(
    "name, expected",
    [
        ("a/lecture.pdf", True),
        ("a/LECTURE.PDF", True),  # extension check is case-insensitive
        ("a/run.cfg", True),
        ("a/video.mp4", False),
        ("a/", False),  # directory entry
        ("a/.DS_Store", False),
        ("__MACOSX/a/._x.pdf", False),
    ],
)
def test_is_supported(name, expected):
    assert is_supported(name) is expected


@pytest.mark.parametrize(
    "name, expected",
    [("a/b.pdf", True), ("../evil.pdf", False), ("a/../../evil.pdf", False), ("/etc/x.pdf", False)],
)
def test_is_safe_member(name, expected):
    assert is_safe_member(name) is expected


def test_common_dir_prefix():
    names = [f"{EXPORT}/Lectures/L1.pdf", f"{EXPORT}/Labs/lab1/run.cfg"]
    assert common_dir_prefix(names) == ("DAT999-export", "viewer", "files")
    assert common_dir_prefix([]) == ()


def test_ingest_extracts_only_supported_files_with_clean_paths(tmp_path):
    report = ingest_zip(canvas_like_zip(tmp_path), "DAT999", tmp_path / "courses")

    course = tmp_path / "courses" / "DAT999"
    files = sorted(p.relative_to(course).as_posix() for p in course.rglob("*") if p.is_file())
    assert files == ["Labs/lab1/run.cfg", "Lectures/L1.PDF"]
    assert (course / "Labs/lab1/run.cfg").read_bytes() == b"topology = torus;"
    assert report.stripped_prefix == EXPORT
    assert report.selected == {".pdf": 1, ".cfg": 1}
    assert report.skipped[".mp4"] == 1


def test_rerun_removes_files_missing_from_new_zip(tmp_path):
    courses = tmp_path / "courses"
    ingest_zip(canvas_like_zip(tmp_path), "DAT999", courses)
    smaller = make_zip(tmp_path / "v2.zip", {f"{EXPORT}/Lectures/L1.pdf": b"new"})

    ingest_zip(smaller, "DAT999", courses)

    assert not (courses / "DAT999/Labs").exists()
    assert not (courses / ".DAT999.staging").exists()


def test_unsafe_members_are_refused(tmp_path):
    evil = make_zip(tmp_path / "evil.zip", {"../evil.pdf": b"x", "ok/a.pdf": b"y"})
    report = ingest_zip(evil, "DAT999", tmp_path / "courses")
    assert report.unsafe == ["../evil.pdf"]
    assert not (tmp_path / "evil.pdf").exists()


def test_invalid_course_code(tmp_path):
    with pytest.raises(ValueError):
        ingest_zip(canvas_like_zip(tmp_path), "../oops", tmp_path / "courses")
