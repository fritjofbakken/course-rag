"""Pipeline step 4: text -> embedding vectors (lists of floats).

Every embedder has the same interface (Embedder below), so the rest of the program does not
care which model is used:
- OllamaEmbedder: the real model, running locally in Ollama.
- FakeEmbedder: deterministic vectors from a hash, for tests and CI (no Ollama needed).
"""

from __future__ import annotations

import hashlib
import math
from typing import Protocol

import ollama

DEFAULT_MODEL = "qwen3-embedding:0.6b"

# Q1: qwen3-embedding is trained with an instruction in front of the QUERY only (documents stay raw,
# so no re-ingest is needed). Format from the Qwen3-Embedding model card: "Instruct: {task}\nQuery:{q}".
# 0 = no instruction (iteration 0). Each version is a run-log tag (config.prefix_version): never edit
# a task text once it has been measured; add a new version instead.
QUERY_TASKS = {
    0: None,
    1: "Given a web search query, retrieve relevant passages that answer the query",  # the model card's default
    2: "Given a student's question about their university course, retrieve the lecture slide, "
       "lab instruction, exam or code file that answers it",  # our own, domain-specific
}
DEFAULT_BATCH_SIZE = 32  # S1 (M38): embed 35.9 s -> 27.6 s; flat from 8 to 64 (compute-bound)
DEFAULT_PREFIX_VERSION = 1 # Q1 (M37): dev r@5 +6 pp, MRR +1 pp; 7 questions better, 7 worse


def query_text(query: str, prefix_version: int = DEFAULT_PREFIX_VERSION) -> str:
    """The text that is actually embedded for a search query."""
    task = QUERY_TASKS[prefix_version]
    return query if task is None else f"Instruct: {task}\nQuery:{query}"


class Embedder(Protocol):
    name: str  # stored in the index so vectors from different models are never mixed

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class OllamaEmbedder:
    def __init__(self, model: str = DEFAULT_MODEL, prefix_version: int = DEFAULT_PREFIX_VERSION,
                 batch_size: int = DEFAULT_BATCH_SIZE) -> None:
        self.name = model
        self.prefix_version = prefix_version  # only affects queries, so not part of `name`
        self.batch_size = batch_size  # S1: chunks per Ollama call when embedding documents
        self._check_ready()

    def _check_ready(self) -> None:
        """Fail early with a clear message instead of a long traceback in the middle of ingest."""
        try:
            ollama.show(self.name)
        except ConnectionError:
            raise RuntimeError("Ollama is not running: start the Ollama app and try again.") from None
        except ollama.ResponseError as e:
            if e.status_code == 404:
                raise RuntimeError(f"Model {self.name!r} is missing: run `ollama pull {self.name}`.") from None
            raise

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """S1: `batch_size` texts per Ollama call (1 = iteration 0). The per-call overhead (HTTP, JSON,
        starting work on the GPU) is then paid once per batch instead of once per chunk."""
        vectors = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start:start + self.batch_size]
            vectors += ollama.embed(model=self.name, input=batch)["embeddings"]  # same order as `batch`
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(query_text(text, self.prefix_version))  # Q1: instruction, if any

    def _embed_one(self, text: str) -> list[float]:
        return ollama.embed(model=self.name, input=text)["embeddings"][0]


class FakeEmbedder:
    """Same interface, no model: the SHA-256 of the text becomes a short unit vector (dim <= 32)."""

    def __init__(self, dim: int = 8) -> None:
        self.name = f"fake-{dim}"
        self.dim = dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode()).digest()
        vector = [byte - 127.5 for byte in digest[: self.dim]]
        norm = math.sqrt(sum(x * x for x in vector))
        return [x / norm for x in vector]
