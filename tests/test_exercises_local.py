"""Regression test on real DAT278 exam pages. The fixture is course material, so it is git-ignored
(tests/fixtures/local/) and the test is skipped when it is missing (CI, a fresh clone).

Make the fixture: extract_course for DAT278, keep the page units of the three exam files below and
dump them as [{"file", "page", "text"}] to tests/fixtures/local/dat278_exams.json."""

import json
from collections import Counter
from pathlib import Path

import pytest

from course_rag.exercises import find_items
from course_rag.extract import TextUnit

FIXTURE = Path(__file__).parent / "fixtures" / "local" / "dat278_exams.json"
pytestmark = pytest.mark.skipif(not FIXTURE.exists(), reason="local course fixture missing (git-ignored)")


@pytest.fixture(scope="module")
def items() -> dict[tuple[str, str], dict]:
    pages = json.loads(FIXTURE.read_text())
    units = [TextUnit(course="DAT278", file=p["file"], text=p["text"], page=p["page"]) for p in pages]
    rows = [{"file": f, "doc_type": "exam", "pages": n, "sha256": None} for f, n in Counter(p["file"] for p in pages).items()]
    found, _ = find_items(units, rows)
    return {(it["exam_id"], it["number"]): it for it in found}


def test_numbered_sub_questions_without_q_are_sub_tasks(items):  # "1.1." ... "1.5." with a)-d) options
    q = items[("2024-08-22", "1")]
    assert q["subs"] == ["1", "2", "3", "4", "5"]
    assert (q["title"], q["points"], q["confidence"]) == ("Multiple choice", 10, "high")
    assert "Answer" not in q["text"] and "d) Simplified thermal management" in q["text"]


def test_question_without_sub_tasks_keeps_text_and_drops_the_answer(items):  # "Q2. (5 pts) What is ..."
    q = items[("2025-08-21", "2")]
    assert (q["subs"], q["points"], q["confidence"]) == (None, 5, "high")
    assert q["text"].startswith("Q2. (5 pts) What is the definition of computing for sustainability?")
    assert "Computing for sustainability is the use" not in q["text"]  # the solution


def test_q_numbered_sub_tasks_and_unmarked_solution_is_flagged(items):  # "Q1.1 (10 points) ..."
    q = items[("2024-01-13", "1")]
    assert (q["subs"], q["sub_points"], q["points"]) == (["1", "2"], [10, 10], 20)
    assert q["confidence"] == "low" and q["solution_in_text"]
