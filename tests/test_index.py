import pytest

from course_rag.chunk import Chunk
from course_rag.embed import FakeEmbedder
from course_rag.index import load_index, save_index

EMB = FakeEmbedder(dim=8)


def chunks_for(course, texts):
    return [Chunk(id=f"{course}:f.pdf:p{i}", course=course, file="f.pdf", text=t, page=i)
            for i, t in enumerate(texts, start=1)]


def save(path, course, texts, model=EMB.name):
    return save_index(path, course, chunks_for(course, texts), EMB.embed_documents(texts), model)


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "index.json"
    size = save(path, "A", ["alpha", "beta"])

    index = load_index(path)
    assert size == path.stat().st_size
    assert (index["model"], index["dim"]) == ("fake-8", 8)
    first = index["chunks"][0]
    assert (first["id"], first["text"], first["page"]) == ("A:f.pdf:p1", "alpha", 1)
    assert first["vector"] == EMB.embed_query("alpha")


def test_reingest_replaces_only_that_course(tmp_path):
    path = tmp_path / "index.json"
    save(path, "A", ["old 1", "old 2"])
    save(path, "B", ["b 1"])

    save(path, "A", ["new 1"])

    texts = sorted(c["text"] for c in load_index(path)["chunks"])
    assert texts == ["b 1", "new 1"]  # A replaced, B untouched, no duplicates


def test_refuses_to_mix_models(tmp_path):
    path = tmp_path / "index.json"
    save(path, "A", ["alpha"])
    with pytest.raises(ValueError, match="Never mix models"):
        save(path, "B", ["beta"], model="other-model")


def test_new_model_allowed_when_course_is_alone(tmp_path):
    path = tmp_path / "index.json"
    save(path, "A", ["alpha"])
    save(path, "A", ["alpha"], model="other-model")
    assert load_index(path)["model"] == "other-model"


def test_chunk_and_vector_counts_must_match(tmp_path):
    with pytest.raises(ValueError, match="2 chunks but 1 vectors"):
        save_index(tmp_path / "index.json", "A", chunks_for("A", ["a", "b"]), [[0.0] * 8], "fake-8")


def test_missing_index_loads_as_empty(tmp_path):
    assert load_index(tmp_path / "nothing.json")["chunks"] == []
