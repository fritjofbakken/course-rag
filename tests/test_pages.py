import pypdfium2 as pdfium
import pytest

from course_rag import pages
from course_rag.pages import PageNotFound, find_page, render_page

INDEX = {"chunks": [
    {"course": "A", "file": "L1.pdf", "page": p, "text": f"page {p}"} for p in (1, 2)
] + [{"course": "A", "file": "run.cfg", "page": None, "text": "k = 8;"}]}


@pytest.fixture
def pdf(tmp_path, monkeypatch):
    """A 2-page PDF made in the test (no course material), under a temp COURSE_RAG_HOME."""
    monkeypatch.setenv("COURSE_RAG_HOME", str(tmp_path))
    path = tmp_path / "courses" / "A" / "L1.pdf"
    path.parent.mkdir(parents=True)
    doc = pdfium.PdfDocument.new()
    for _ in range(2):
        doc.new_page(720, 540)  # a 4:3 slide in points
    doc.save(path)
    return path


def test_find_page_returns_the_chunk():
    assert find_page(INDEX, "A", "L1.pdf", 2)["text"] == "page 2"


@pytest.mark.parametrize("course, file, page, message", [
    ("B", "L1.pdf", 1, "Available: A"),  # unknown course: names the valid ones
    ("A", "nope.pdf", 1, "exactly as a search hit shows"),  # unknown file
    ("A", "run.cfg", 1, "No PDF"),  # a code file has no pages
    ("A", "L1.pdf", 9, "pages 1-2"),  # page out of range: says which exist
])
def test_find_page_errors_are_helpful(course, file, page, message):
    with pytest.raises(PageNotFound, match=message):
        find_page(INDEX, course, file, page)


def test_render_page_writes_a_png_of_the_requested_width(pdf):
    out = render_page("A", "L1.pdf", 2, width=400)
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert out.name == "p2-w400.png"


def test_second_call_uses_the_cache(pdf, monkeypatch):
    first = render_page("A", "L1.pdf", 1, width=200)
    monkeypatch.setattr(pages.pdfium, "PdfDocument", lambda *a: pytest.fail("rendered twice"))
    assert render_page("A", "L1.pdf", 1, width=200) == first


def test_a_changed_pdf_gets_a_new_cache_folder(pdf):
    first = render_page("A", "L1.pdf", 1, width=200)
    doc = pdfium.PdfDocument.new()
    doc.new_page(720, 540)
    doc.save(pdf)  # same name, different content
    assert render_page("A", "L1.pdf", 1, width=200).parent != first.parent
