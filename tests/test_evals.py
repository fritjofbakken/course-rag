import math

from course_rag.evals import first_correct_rank, is_correct, load_eval_set, mrr, recall_at_k
from course_rag.search import Hit


def hit(file, page=None):
    return Hit(score=0.5, id=f"X:{file}:{page}", course="X", file=file, text="", page=page)


# Hand-made ranking: the position of the first correct hit for four questions.
RANKS = [1, 4, 9, None]


def test_recall_at_k_on_hand_made_ranking():
    assert [recall_at_k(RANKS, k) for k in (1, 3, 5, 10)] == [0.25, 0.25, 0.5, 0.75]


def test_mrr_on_hand_made_ranking():
    assert math.isclose(mrr(RANKS), (1 + 1 / 4 + 1 / 9 + 0) / 4)


def test_moving_a_hit_from_4_to_1_raises_mrr_but_not_recall_at_5():
    better = [1, 1, 9, None]  # what a reranker (Q10) could do
    assert recall_at_k(better, 5) == recall_at_k(RANKS, 5)
    assert mrr(better) > mrr(RANKS)


def test_empty_eval_set_gives_zero_not_a_crash():
    assert recall_at_k([], 5) == 0.0 and mrr([]) == 0.0


def test_page_must_match_for_pdfs():
    expected = [{"file": "L5.pdf", "page": 7}]
    assert is_correct(hit("L5.pdf", 7), expected)
    assert not is_correct(hit("L5.pdf", 8), expected)  # right file, wrong page
    assert not is_correct(hit("L4.pdf", 7), expected)


def test_file_level_match_for_code():
    expected = [{"file": "Labs/run.cfg"}]  # no page: any hit in that file counts
    assert is_correct(Hit(score=0.5, id="x", course="X", file="Labs/run.cfg", text="",
                          line_start=1, line_end=48), expected)


def test_any_of_several_expected_sources_counts():
    expected = [{"file": "L5.pdf", "page": 50}, {"file": "L5.pdf", "page": 51}]
    hits = [hit("L2.pdf", 3), hit("L5.pdf", 51), hit("L5.pdf", 50)]
    assert first_correct_rank(hits, expected) == 2  # the FIRST correct hit decides


def test_no_correct_hit_gives_none():
    assert first_correct_rank([hit("L2.pdf", 3)], [{"file": "L5.pdf", "page": 7}]) is None


def test_load_eval_set_reads_one_question_per_line(tmp_path):
    path = tmp_path / "X.jsonl"
    path.write_text('{"id": "q1", "question": "a?"}\n\n{"id": "q2", "question": "b?"}\n')
    assert [q["id"] for q in load_eval_set(path)] == ["q1", "q2"]
