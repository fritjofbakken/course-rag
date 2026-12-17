import unicodedata

import pytest

from course_rag.doctype import doc_type


@pytest.mark.parametrize("file, expected", [
    ("EXAMS/X-Exam-250821-Solution.pdf", "exam"),
    ("2025/EXAMS_2025/X_240113_solution.pdf", "exam"),
    ("X-January2025_withanswers.pdf", "exam"),
    ("Tentor/tenta_2024.pdf", "exam"),
    ("Labs/booksim_manual.pdf", "lab"),        # exam > lab > lecture: the folder decides
    ("Labs/lab2/X_Lab2.pdf", "lab"),
    ("Lectures/myL3-routing.pdf", "lecture"),
    ("L10.pdf", "lecture"),                    # numbered lecture, from the file name
    ("ARTICLES/R01-Carbon-2021.pdf", "article"),
    ("OTHER/Study Guide.pdf", "other"),
    ("Collaborative_labeling.pdf", "other"),  # whole words only: not "lab"
])
def test_doc_type_from_the_path(file, expected):
    assert doc_type("C", file) == expected


def test_swedish_words_match_also_when_macos_decomposes_them():
    assert doc_type("C", unicodedata.normalize("NFD", "Föreläsningar/intro.pdf")) == "lecture"


def test_book_by_course_name_or_by_exercise_sections():
    assert doc_type("C-bok", "anything.pdf") == "book"
    pages = ["text"] * 120
    pages[30] = "Intro\n2.7 Exercises\n2.1 First. Do this."
    pages[60] = "3.7 Exercises\n3.1 Second. Do that."
    assert doc_type("C", "big.pdf", pages) == "book"
    assert doc_type("C", "big.pdf", pages[:50]) == "other"  # too short to be a book
    assert doc_type("C", "big.pdf", ["text"] * 120) == "other"  # long, but no exercise sections
