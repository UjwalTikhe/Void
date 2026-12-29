"""Stage 3a - lexical retrieval: Okapi BM25, so exact terms are never missed."""

from __future__ import annotations

import math
from collections import Counter

from app.core.text import keywords


def tokenise(text: str) -> list[str]:
    return keywords(text)


class BM25Index:
    """Okapi BM25 over an in-memory corpus using an inverted index.

    Vector similarity alone misses rare exact terms - a column name, an
    algorithm acronym, "MNAR" - which are precisely the terms a data question
    hinges on. BM25 is the half of the hybrid that catches them.
    """

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self._terms = [Counter(tokenise(document)) for document in documents]
        self._lengths = [sum(counts.values()) for counts in self._terms]
        self._avgdl = sum(self._lengths) / len(self._lengths) if self._lengths else 0.0

        self._postings: dict[str, list[tuple[int, int]]] = {}
        for doc_index, counts in enumerate(self._terms):
            for term, frequency in counts.items():
                self._postings.setdefault(term, []).append((doc_index, frequency))

        total = len(self._terms)
        self._idf = {
            term: math.log(1 + (total - len(entries) + 0.5) / (len(entries) + 0.5))
            for term, entries in self._postings.items()
        }
        self._norms = [
            self.k1 * (1 - self.b + self.b * (length / self._avgdl if self._avgdl else 0.0))
            for length in self._lengths
        ]

    def scores(self, query: str) -> list[float]:
        terms = tokenise(query)
        count = len(self._terms)
        if not terms or not count:
            return [0.0] * count

        results = [0.0] * count
        k1_plus_1 = self.k1 + 1
        for term in terms:
            entries = self._postings.get(term)
            if not entries:
                continue
            idf = self._idf[term]
            for doc_index, frequency in entries:
                results[doc_index] += idf * frequency * k1_plus_1 / (frequency + self._norms[doc_index])
        return results

    def ranking(self, query: str, top_k: int) -> list[tuple[int, float]]:
        terms = tokenise(query)
        if not terms or not self._terms or top_k <= 0:
            return []

        totals: dict[int, float] = {}
        k1_plus_1 = self.k1 + 1
        for term in terms:
            entries = self._postings.get(term)
            if not entries:
                continue
            idf = self._idf[term]
            for doc_index, frequency in entries:
                totals[doc_index] = totals.get(doc_index, 0.0) + (
                    idf * frequency * k1_plus_1 / (frequency + self._norms[doc_index])
                )
        if not totals:
            return []
        scored = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))
        return scored[:top_k]