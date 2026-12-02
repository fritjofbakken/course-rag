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


class Embedder(Protocol):
    name: str  # stored in the index so vectors from different models are never mixed

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class OllamaEmbedder:
    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        self.name = model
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
        # ITER-0: one Ollama call per chunk (slow on purpose). Batched in S1.
        return [self._embed_one(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        # ITER-0: no query prefix; the query is embedded like a document. Prefix added in Q1.
        return self._embed_one(text)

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
