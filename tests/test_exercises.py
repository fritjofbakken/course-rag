"""Exercise and exam-question detection on synthetic pages (no course material)."""

import pytest

from course_rag.exercises import change_items, find_items, load_items, update_course
from course_rag.extract import TextUnit


def pdf(file: str, *pages: str) -> list[TextUnit]:
    return [TextUnit(course="C", file=file, text=text, page=i) for i, text in enumerate(pages, start=1)]


def row(file: str, doc_type: str, n_pages: int) -> dict:
    return {"file": file, "doc_type": doc_type, "pages": n_pages, "sha256": None}


BOOK = ("Figure 2.3 The simple network.\nSome chapter text.",
        "More text about routing.",
        "2.7 Exercises\n2.1 Cost of the network. Use Figure 2.3 to find the cost.\n"
        "2.2 Throughput. Compute the deadlock-\nfree throughput and the aver-\nage load.",
        "CHAPTER 3\nTopology Basics\n3.1 Nomenclature text.")


def test_book_exercises_with_pages_and_figure_caption():
    items, notes = find_items(pdf("book.pdf", *BOOK), [row("book.pdf", "book", 4)])
    assert [(i["number"], i["title"], i["pages"]) for i in items] == [
        ("2.1", "Cost of the network", [3]), ("2.2", "Throughput", [3])]  # stops at the next chapter
    assert items[0]["figure_refs"] == ["Figure 2.3"] and items[0]["figure_pages"] == [1]  # caption page
    assert items[0]["has_figure"] and not items[1]["has_figure"]
    assert "aver-age" not in items[1]["text"] and "average" in items[1]["text"]  # a broken word is joined
    assert notes == []


def test_hyphen_is_kept_when_the_file_writes_the_word_with_one():
    pages = list(BOOK)
    pages[1] += "\nA deadlock-free algorithm."
    items, _ = find_items(pdf("book.pdf", *pages), [row("book.pdf", "book", 4)])
    assert "deadlock-free throughput" in items[1]["text"]


def test_book_section_with_a_gap_in_the_numbering_gives_nothing():
    pages = ("2.7 Exercises\n2.1 First. Do this.\n2.2 Second. Do that.\n2.4 Fourth. And this.",)
    items, notes = find_items(pdf("book.pdf", *pages), [row("book.pdf", "book", 1)])
    assert items == [] and "numbering not unbroken" in notes[0]


EXAM = ("Exam\nGrading scale: 30 points in total",
        "Question 1 Routing: (10 points)\nExplain routing.\nAnswer\nRouting picks a path.\n"
        "Question 2 Flow control: (20 points)\n(a) Define credits. (10 pts)\nAnswer: credits count buffers.\n"
        "(b) Define backpressure. (10 pts)\nAnswer:\nThe sender stops.")


def test_exam_questions_points_subs_and_answers():
    items, _ = find_items(pdf("exam_240113_withanswers.pdf", *EXAM), [row("exam_240113_withanswers.pdf", "exam", 2)])
    q1, q2 = items
    assert (q1["number"], q1["title"], q1["points"], q1["max_points"]) == ("1", "Routing", 10, 30)
    assert "picks a path" not in q1["text"] and q1["solution_pages"] == [2]  # the answer is not the question
    assert (q2["subs"], q2["sub_points"], q2["points"]) == (["a", "b"], [10, 10], 20)
    assert "Define backpressure" in q2["text"] and "credits count" not in q2["text"]
    assert q1["exam_id"] == "2024-01-13" and q1["confidence"] == "high" and q1["warnings"] == []


def test_points_not_adding_up_lower_the_confidence():
    pages = (EXAM[0].replace("30", "40"), EXAM[1])
    items, _ = find_items(pdf("exam.pdf", *pages), [row("exam.pdf", "exam", 2)])
    assert all(i["confidence"] == "low" for i in items)
    assert "points add up to 30, the cover says 40" in items[0]["warnings"]


def test_unmarked_solution_ends_where_the_question_gives_its_points():
    pages = ("100 points in total", "Question 1: Energy (100 points)\nExplain DVFS. (100p)\nDVFS lowers voltage.")
    items, _ = find_items(pdf("x_solution.pdf", *pages), [row("x_solution.pdf", "exam", 2)])
    assert "lowers voltage" not in items[0]["text"] and not items[0]["solution_in_text"]


def test_solution_that_cannot_be_separated_is_flagged_not_guessed():
    pages = ("100 points in total", "Question 1: Energy (100 points)\nQ1.1 (100 points) Explain DVFS.\nDVFS lowers voltage.")
    item = find_items(pdf("x_solution.pdf", *pages), [row("x_solution.pdf", "exam", 2)])[0][0]
    assert item["solution_in_text"] and item["confidence"] == "low"


def test_unknown_question_format_gives_nothing():
    pages = ("Exam info", "1 DC1\nCalculate the PUE.\nMaximum marks: 5")
    items, notes = find_items(pdf("exam.pdf", *pages), [row("exam.pdf", "exam", 2)])
    assert items == [] and "question format not recognised" in notes[0]


def test_lectures_and_other_files_are_not_searched():
    items, _ = find_items(pdf("lecture.pdf", *EXAM), [row("lecture.pdf", "lecture", 2)])
    assert items == []


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("COURSE_RAG_HOME", str(tmp_path))


def test_a_correction_survives_a_new_ingest(data):
    units, files = pdf("book.pdf", *BOOK), [row("book.pdf", "book", 4)]
    update_course("C", units, files)
    change_items("C", ["book.pdf#2.1"], lambda it: it.update(text="My corrected text.", reviewed=True))
    report = update_course("C", units, files)  # the same material again
    item = next(i for i in load_items("C") if i["id"] == "book.pdf#2.1")
    assert item["text"] == "My corrected text." and item["reviewed"] and report["conflicts"] == []
    changed = [*units[:2], TextUnit("C", "book.pdf", BOOK[2].replace("find the cost", "find the price"), page=3), units[3]]
    report = update_course("C", changed, files)  # the material itself changed: report, keep the correction
    assert report["conflicts"][0]["id"] == "book.pdf#2.1"
    assert next(i for i in load_items("C") if i["id"] == "book.pdf#2.1")["text"] == "My corrected text."
