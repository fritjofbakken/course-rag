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


def test_iter0_makes_one_ollama_call_per_chunk(monkeypatch):
    calls = []

    def fake_embed(model, input):
        calls.append(input)
        return {"embeddings": [[0.0, 1.0]]}

    monkeypatch.setattr(ollama, "show", lambda model: None)
    monkeypatch.setattr(ollama, "embed", fake_embed)

    vectors = OllamaEmbedder().embed_documents(["a", "b", "c"])

    assert len(vectors) == 3
    assert calls == ["a", "b", "c"]  # ITER-0: one call each; S1 changes this to batches


def test_query_text_version_0_is_the_raw_query():
    assert query_text("what is a torus?", 0) == "what is a torus?"  # iteration 0 unchanged


def test_query_text_adds_the_qwen3_instruction_format():
    text = query_text("what is a torus?", 1)
    assert text == f"Instruct: {QUERY_TASKS[1]}\nQuery:what is a torus?"  # model-card format, no space
