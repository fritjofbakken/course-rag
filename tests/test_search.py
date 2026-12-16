import math

import pytest

from course_rag.search import cosine, hybrid_search, rrf, search


def chunk(id, course, vector, page=1):
    return {"id": id, "course": course, "file": "f.pdf", "text": f"text of {id}",
            "page": page, "line_start": None, "line_end": None, "vector": vector}


INDEX = {
    "model": "fake", "dim": 2,
    "chunks": [
        chunk("A:p1", "A", [1.0, 0.0]),   # same direction as the query below
        chunk("A:p2", "A", [0.0, 1.0]),   # orthogonal
        chunk("A:p3", "A", [1.0, 1.0]),   # 45 degrees
        chunk("B:p1", "B", [1.0, 0.01]),  # almost the same, but another course
    ],
}


@pytest.mark.parametrize(
    "a, b, expected",
    [
        ([1, 0], [1, 0], 1.0),         # same direction
        ([1, 0], [5, 0], 1.0),         # length does not matter, only direction
        ([1, 0], [0, 1], 0.0),         # orthogonal: unrelated
        ([1, 0], [-1, 0], -1.0),       # opposite
        ([1, 0], [1, 1], 1 / math.sqrt(2)),
        ([0, 0], [1, 0], 0.0),         # zero vector: no division by zero
    ],
)
def test_cosine_on_hand_made_vectors(a, b, expected):
    assert math.isclose(cosine(a, b), expected, abs_tol=1e-9)


def test_search_returns_k_best_first():
    hits = search(INDEX, [1.0, 0.0], k=3)
    assert [h.id for h in hits] == ["A:p1", "B:p1", "A:p3"]
    assert hits[0].score >= hits[1].score >= hits[2].score


def test_course_filter_keeps_only_that_course():
    hits = search(INDEX, [1.0, 0.0], k=10, course="A")
    assert [h.id for h in hits] == ["A:p1", "A:p3", "A:p2"]


def test_hit_has_source_but_no_vector():
    [hit] = search(INDEX, [1.0, 0.0], k=1)
    assert (hit.file, hit.page, hit.text) == ("f.pdf", 1, "text of A:p1")
    assert not hasattr(hit, "vector")


def test_query_with_wrong_dimension_is_refused():
    with pytest.raises(ValueError, match="dims"):
        search(INDEX, [1.0, 0.0, 0.0])


def test_rrf_rewards_agreement():
    # "b" is 2nd in both lists, "a" 1st in one only: agreement wins
    fused = dict(rrf([["a", "b", "c"], ["d", "b", "e"]]))
    assert fused["b"] > fused["a"]
    assert fused["b"] == pytest.approx(2 / 62)


def test_hybrid_finds_exact_word_that_vectors_miss():
    # query vector points at A:p1, but only A:p2's OCR text has the rare word "mesi"
    fake_ocr = lambda course, file, page: "MESI states" if page == 2 else None
    idx = {**INDEX, "chunks": [chunk("A:p1", "A", [1.0, 0.0], page=1),
                               chunk("A:p2", "A", [0.0, 1.0], page=2),
                               chunk("A:p3", "A", [-1.0, 0.0], page=3)]}
    hits = hybrid_search(idx, [1.0, 0.0], "mesi", k=3, course="A", ocr_text=fake_ocr)
    assert hits[0].id == "A:p2"  # 2nd by vector + 1st by BM25 beats 1st by vector only
    assert hits[0].text == "text of A:p2"  # the stored (shown) text is unchanged; OCR only helps ranking


def test_rrf_weight_lowers_a_list():
    # with BM25 at half weight, the vector list's #1 beats the BM25 list's #1
    fused = rrf([["v"], ["b"]], weights=[1.0, 0.5])
    assert [id_ for id_, _ in fused] == ["v", "b"]
    assert dict(fused)["b"] == pytest.approx(0.5 / 61)
