"""What kind of document a file is (K16): exam, lecture, lab, article, book or other.

Decided from the path (folder and file names), plus one content rule for books. The first rule that
matches wins, in the order of RULES. Words are matched as whole words of the path, so "lab" matches
"Labs/Lab1.pdf" but not "Collaborative.pdf". Course-neutral: no course names, only common words.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import PurePosixPath

# (doc_type, whole words in the path that give it). Order = priority: Labs/booksim_manual.pdf is a lab.
RULES: list[tuple[str, set[str]]] = [
    ("exam", {"exam", "exams", "tenta", "tentor", "tentamen", "solution", "solutions", "answer", "answers",
              "withanswers"}),
    ("lab", {"lab", "labs", "labb", "labbar", "laboration", "laborationer"}),
    ("lecture", {"lecture", "lectures", "föreläsning", "föreläsningar", "slides"}),
    ("article", {"article", "articles", "paper", "papers"}),
]
LECTURE_NUMBER = re.compile(r"L\d")  # "myL3-routing.pdf", "L10.pdf": a numbered lecture (file name only)
BOOK_COURSE_SUFFIX = "-bok"  # a course that is a book on its own, e.g. "<code>-bok"
BOOK_MIN_PAGES = 100  # a book: a PDF this long ...
BOOK_MIN_EXERCISE_PAGES = 2  # ... with "Exercises" section headings on at least this many pages
EXERCISE_HEADING = re.compile(r"^(?:\d+\.\d+\s+)?(?:Exercises|Problems|Övningar|Uppgifter)\b", re.M)


def path_words(file: str) -> set[str]:
    """Lower-case words of the path; camelCase and digits split words ("DAT278_Lab1" -> dat, lab)."""
    text = unicodedata.normalize("NFC", file)  # macOS stores "ö" as two characters (NFD)
    text = re.sub(r"(?<=[a-zåäö])(?=[A-ZÅÄÖ])", " ", text)  # "ExamSolution" -> "Exam Solution"
    return {w for w in re.split(r"[^a-zåäö]+", text.lower()) if w}


def doc_type(course: str, file: str, pages: list[str] | None = None) -> str:
    """pages = the text of each PDF page (None for other files); only the book rule reads it."""
    words, name = path_words(file), PurePosixPath(file).name
    for kind, keywords in RULES:
        if words & keywords or (kind == "lecture" and LECTURE_NUMBER.search(name)):
            return kind
    if course.endswith(BOOK_COURSE_SUFFIX):
        return "book"
    if pages and len(pages) >= BOOK_MIN_PAGES and \
            sum(1 for text in pages if EXERCISE_HEADING.search(text)) >= BOOK_MIN_EXERCISE_PAGES:
        return "book"
    return "other"
