"""Keyword search (Q9): BM25 ranks chunks by the exact words they share with the query.

Role in the pipeline: the *sparse* half of hybrid search. Vector search (search.py) finds pages with
the same meaning; BM25 finds pages with the same rare words (`MESI`, `crossbar`, a label read by OCR).
Their two rankings are merged with Reciprocal Rank Fusion (next step).

Pure functions over plain strings: the caller decides what a document's text is (page text + OCR text).
"""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.5  # term-frequency saturation: the 5th "router" on a page adds much less than the 1st
B = 0.75  # length normalization: 0 = ignore page length, 1 = fully divide by it

_TOKEN = re.compile(r"[^\W_]+")  # Unicode letters/digits: keeps å, ä, ö (Q9 bug fix)


def tokenize(text: str) -> list[str]:
    """Lowercase words and numbers; punctuation and _ split ("DAT575-Lecture6" -> dat575, lecture6)."""
    return _TOKEN.findall(text.lower())


class BM25:
    def __init__(self, docs: list[str]) -> None:
        self.tfs = [Counter(tokenize(d)) for d in docs]  # per document: word -> count
        self.lengths = [sum(tf.values()) for tf in self.tfs]
        self.avg_len = (sum(self.lengths) / len(docs)) if docs else 0.0
        df = Counter(word for tf in self.tfs for word in tf)  # in how many documents a word occurs
        n = len(docs)
        # IDF: rare words weigh more. The "+ 1" inside the log keeps it positive even for a word in every doc.
        self.idf = {w: math.log((n - d + 0.5) / (d + 0.5) + 1) for w, d in df.items()}

    def scores(self, query: str) -> list[float]:
        """One score per document, in document order. 0 = shares no query word."""
        words = set(tokenize(query))  # a repeated query word counts once
        out = []
        for tf, length in zip(self.tfs, self.lengths):
            norm = K1 * (1 - B + B * length / self.avg_len) if self.avg_len else K1
            out.append(sum(self.idf[w] * tf[w] * (K1 + 1) / (tf[w] + norm) for w in words if w in tf))
        return out

    def rank(self, query: str, k: int) -> list[int]:
        """Indices of the k best documents, best first; documents with score 0 are left out."""
        s = self.scores(query)
        best = sorted(range(len(s)), key=lambda i: s[i], reverse=True)[:k]
        return [i for i in best if s[i] > 0]
