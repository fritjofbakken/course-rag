import math

from course_rag.evals import (all_found_rank, first_correct_rank, is_correct, load_eval_set, mrr,
                              recall_at_k, summarize)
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


def test_load_eval_set_filters_by_split_and_missing_split_counts_as_dev(tmp_path):
    path = tmp_path / "X.jsonl"
    path.write_text('{"id": "q1", "split": "dev"}\n{"id": "q2", "split": "test"}\n{"id": "q3"}\n')
    assert [q["id"] for q in load_eval_set(path, "dev")] == ["q1", "q3"]
    assert [q["id"] for q in load_eval_set(path, "test")] == ["q2"]
    assert len(load_eval_set(path)) == 3  # no split given: all questions


def test_multi_hop_all_needs_every_source_and_takes_the_last_rank():
    expected = [{"file": "L5.pdf", "page": 7}, {"file": "L9.pdf", "page": 2}]
    hits = [hit("L5.pdf", 7), hit("L2.pdf", 1), hit("L9.pdf", 2)]
    assert first_correct_rank(hits, expected) == 1  # "any": one source is enough
    assert all_found_rank(hits, expected) == 3  # "all": rank of the last one found
    assert all_found_rank(hits[:2], expected) is None  # L9 p.2 missing


def result(rid, source, rank, style=("direct",), match_all=False, rank_any=None):
    return {"id": rid, "source": source, "style": list(style), "rank": rank, "match_all": match_all,
            "rank_any": rank if rank_any is None else rank_any, "query_ms": 50.0, "context_chars": 100}


def test_summarize_leaves_out_none_and_canvas_page_but_reports_canvas_separately():
    results = [result("q1", "lecture", 1), result("q2", "lecture", None),
               result("q3", "none", None), result("q4", "canvas_page", None)]
    s = summarize(results)
    assert s["n"] == 2 and s["recall@5"] == 0.5  # only the two lecture questions count
    assert s["n_not_scored"] == {"canvas_page": 1, "none": 1}
    assert "canvas_page" in s["by_source"] and "none" not in s["by_source"]


def test_summarize_multi_hop_all_vs_any():
    results = [result("q1", "lecture", None, ("multi_hop",), match_all=True, rank_any=2)]
    s = summarize(results)
    assert s["multi_hop"]["all"]["recall@5"] == 0.0
    assert s["multi_hop"]["any"]["recall@5"] == 1.0
