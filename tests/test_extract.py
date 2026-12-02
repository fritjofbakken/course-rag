from docx import Document
from pypdf import PdfWriter

from course_rag.extract import (
    EXTRACTORS,
    extract_course,
    extract_docx,
    extract_pdf,
    extract_text_file,
)
from course_rag.ingest import TEXT_EXTENSIONS


def make_docx(path, paragraphs):
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(path)


def make_blank_pdf(path, pages):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    writer.write(path)


def test_text_file_is_one_unit_with_line_range(tmp_path):
    path = tmp_path / "run.cfg"
    path.write_bytes(b"k = 8;\nn = 2;\nbad byte: \xff\n")
    [unit] = extract_text_file(path, "DAT999", "Labs/run.cfg")
    assert (unit.line_start, unit.line_end, unit.page) == (1, 3, None)
    assert unit.text.startswith("k = 8;")
    assert "�" in unit.text  # invalid UTF-8 is replaced, no crash


def test_docx_paragraphs_become_lines(tmp_path):
    path = tmp_path / "report.docx"
    make_docx(path, ["Title", "Intro", "Lab 0"])
    [unit] = extract_docx(path, "DAT999", "report.docx")
    assert unit.text == "Title\nIntro\nLab 0"
    assert (unit.line_start, unit.line_end) == (1, 3)


def test_pdf_keeps_empty_pages_with_1_based_numbers(tmp_path):
    path = tmp_path / "slides.pdf"
    make_blank_pdf(path, 2)
    units = extract_pdf(path, "DAT999", "slides.pdf")
    assert [u.page for u in units] == [1, 2]
    assert all(u.text == "" for u in units)


def test_registry_covers_every_supported_text_extension():
    assert TEXT_EXTENSIONS <= EXTRACTORS.keys()
    assert {".pdf", ".docx"} <= EXTRACTORS.keys()


def test_extract_course_walks_folder_and_skips_unknown_types(tmp_path):
    (tmp_path / "Labs").mkdir()
    (tmp_path / "Labs/run.cfg").write_text("k = 8;\n")
    make_docx(tmp_path / "report.docx", ["Hello"])
    (tmp_path / "slides.pptx").write_bytes(b"no extractor yet")

    units = extract_course(tmp_path, "DAT999")

    assert sorted(u.file for u in units) == ["Labs/run.cfg", "report.docx"]
    assert all(u.course == "DAT999" for u in units)
