from course_rag.bm25 import BM25, tokenize


def test_tokenize_splits_punctuation_and_lowercases():
    assert tokenize("DAT575-Lecture6: MESI!") == ["dat575", "lecture6", "mesi"]


def test_tokenize_keeps_swedish_letters():
    # Q9 bug: [a-z0-9]+ split "går" into "g", "r", rare junk tokens with high IDF
    assert tokenize("Hur går det? Bäst för en fråga") == ["hur", "går", "det", "bäst", "för", "en", "fråga"]


def test_rare_word_wins():
    bm = BM25(["the router has a buffer", "the MESI protocol", "the router and the link"])
    assert bm.rank("MESI", k=3) == [1]  # only doc 1 has the word; zero-score docs are dropped


def test_rare_word_weighs_more_than_common_word():
    bm = BM25(["the cache", "the mesi", "the router", "the link"])
    s = bm.scores("the mesi")
    assert s[1] > s[0]  # "mesi" (1 doc) adds much more than "the" (all docs)


def test_tf_saturates():
    # same length (20 words) so only the count of "flit" differs: 1, 2 and 10
    bm = BM25(["flit " + "x " * 19, "flit " * 2 + "x " * 18, "flit " * 10 + "x " * 10, "other"])
    s = bm.scores("flit")
    assert s[0] < s[1] < s[2]  # more repeats help ...
    assert (s[2] - s[1]) / 8 < s[1] - s[0]  # ... but each extra one adds less (per-repeat gain shrinks)


def test_shorter_page_wins_at_same_count():
    bm = BM25(["deadlock", "deadlock " + "filler " * 50])
    assert bm.rank("deadlock", k=2) == [0, 1]


def test_empty_corpus():
    assert BM25([]).rank("anything", k=5) == []
