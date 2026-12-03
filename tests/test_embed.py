import math

import ollama
import pytest

from course_rag.embed import QUERY_TASKS, FakeEmbedder, OllamaEmbedder, query_text


def test_fake_embedder_is_deterministic_unit_length():
    e = FakeEmbedder(dim=8)
    v = e.embed_query("deadlock")
    assert v == e.embed_query("deadlock")  # exactly the same, unlike a GPU model
    assert len(v) == 8
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0)
    assert v != e.embed_query("torus")


def test_fake_embedder_documents_one_vector_per_text():
    vectors = FakeEmbedder().embed_documents(["a", "b", "c"])
    assert len(vectors) == 3


def test_clear_error_when_ollama_is_not_running(monkeypatch):
    def refuse(model):
        raise ConnectionError("connection refused")

    monkeypatch.setattr(ollama, "show", refuse)
    with pytest.raises(RuntimeError, match="Ollama is not running"):
        OllamaEmbedder()


def test_clear_error_when_model_is_missing(monkeypatch):
    def not_found(model):
        raise ollama.ResponseError("model not found", 404)

    monkeypatch.setattr(ollama, "show", not_found)
    with pytest.raises(RuntimeError, match="ollama pull"):
        OllamaEmbedder("no-such-model:1b")


@pytest.mark.parametrize("batch_size, expected_calls", [
    (1, [["a"], ["b"], ["c"]]),  # iteration 0: one call per chunk
    (2, [["a", "b"], ["c"]]),  # S1: the last batch is smaller
    (64, [["a", "b", "c"]]),  # batch larger than the input: one call
])
def test_embed_documents_batches_calls_and_keeps_order(monkeypatch, batch_size, expected_calls):
    calls = []

    def fake_embed(model, input):
        calls.append(input)
        return {"embeddings": [[float(ord(text))] for text in input]}  # one vector per text, in order

    monkeypatch.setattr(ollama, "show", lambda model: None)
    monkeypatch.setattr(ollama, "embed", fake_embed)

    vectors = OllamaEmbedder(batch_size=batch_size).embed_documents(["a", "b", "c"])

    assert calls == expected_calls
    assert vectors == [[97.0], [98.0], [99.0]]  # chunk i still gets vector i: no mix-up across batches


def test_query_text_version_0_is_the_raw_query():
    assert query_text("what is a torus?", 0) == "what is a torus?"  # iteration 0 unchanged


def test_query_text_adds_the_qwen3_instruction_format():
    text = query_text("what is a torus?", 1)
    assert text == f"Instruct: {QUERY_TASKS[1]}\nQuery:what is a torus?"  # model-card format, no space
