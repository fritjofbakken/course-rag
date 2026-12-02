from course_rag.chunk import MAX_CHARS, make_chunks
from course_rag.extract import TextUnit


def page(n, text="some slide text"):
    return TextUnit(course="DAT999", file="a.pdf", text=text, page=n)


def text_file(text, n_lines):
    return TextUnit(course="DAT999", file="run.cfg", text=text, line_start=1, line_end=n_lines)


def test_ids_are_readable_course_file_location():
    chunks = make_chunks([page(3), text_file("k = 8;\n" * 10, 10)])
    assert [c.id for c in chunks] == ["DAT999:a.pdf:p3", "DAT999:run.cfg:L1-10"]


def test_empty_pages_are_dropped():
    chunks = make_chunks([page(1), page(2, text="  \n"), page(3)])
    assert [c.page for c in chunks] == [1, 3]


def test_long_text_is_cut_and_line_range_shrinks():
    line = "x" * 99 + "\n"  # 100 chars per line
    [chunk] = make_chunks([text_file(line * 100, 100)])  # 10 000 chars, 100 lines
    assert len(chunk.text) == MAX_CHARS
    assert chunk.line_end == MAX_CHARS // 100  # only the lines we kept are cited
    assert chunk.id == f"DAT999:run.cfg:L1-{chunk.line_end}"


def test_same_input_gives_same_ids():
    units = [page(1), page(2), text_file("a\nb\n", 2)]
    assert [c.id for c in make_chunks(units)] == [c.id for c in make_chunks(units)]
