from __future__ import annotations

import re

from app.core.text import normalise

from .schemas import ColumnInfo


def singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 3:
        return word[:-3] + "y"
    if word.endswith("ses") and len(word) > 3:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 2:
        return word[:-1]
    return word


def _tokens(text: str) -> list[str]:
    return [token for token in normalise(text).split(" ") if token]


# Splitting the camel case first keeps "CustomerID" an identifier and "Valid" a
# word, which a plain suffix test on the lowercased name cannot tell apart.
_NAME_WORDS = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_IDENTIFIER_WORDS = frozenset({"id", "ids", "key", "keys", "uuid", "guid", "pk", "index", "identifier"})


def is_identifier(name: str) -> bool:
    words = _tokens(_NAME_WORDS.sub(" ", name))
    return bool(words) and words[-1] in _IDENTIFIER_WORDS


class FieldIndex:
    """Column lookup by the loose names people actually type."""

    def __init__(self, columns: list[ColumnInfo], target: str | None = None):
        self.columns = list(columns)
        self._by_name = {column.name: column for column in self.columns}
        self._by_norm: dict[str, ColumnInfo] = {}
        for column in self.columns:
            self._by_norm.setdefault(normalise(column.name), column)
            for token in _tokens(column.name):
                self._by_norm.setdefault(token, column)
                self._by_norm.setdefault(singular(token), column)
        self.target = self._by_name.get(target) if target else None

    def __len__(self) -> int:
        return len(self.columns)

    def __iter__(self):
        return iter(self.columns)

    @property
    def names(self) -> list[str]:
        return [column.name for column in self.columns]

    @property
    def numeric(self) -> list[ColumnInfo]:
        return [c for c in self.columns if c.semantic_type == "numerical"]

    @property
    def temporal(self) -> list[ColumnInfo]:
        return [c for c in self.columns if c.semantic_type == "datetime"]

    @property
    def categorical(self) -> list[ColumnInfo]:
        return [c for c in self.columns if c.semantic_type in ("categorical", "boolean")]

    @property
    def groupable(self) -> list[ColumnInfo]:
        """Categoricals worth grouping by. An identifier gives one bar per row."""
        usable = [c for c in self.categorical if not is_identifier(c.name)]
        return usable or self.categorical

    def get(self, name: str) -> ColumnInfo | None:
        return self._by_name.get(name)

    def find(self, phrase: str) -> ColumnInfo | None:
        """Resolve one mention to a column, or None when nothing fits."""
        if not phrase:
            return None
        exact = self._by_norm.get(normalise(phrase))
        if exact:
            return exact
        if self.target is not None and re.search(r"\btarget\b", normalise(phrase)):
            return self.target
        phrase_tokens = set(_tokens(phrase))
        best: ColumnInfo | None = None
        best_score = 0
        for column in self.columns:
            column_tokens = set(_tokens(column.name))
            overlap = len(column_tokens & phrase_tokens)
            if not overlap:
                continue
            score = overlap * 10 - len(column_tokens - phrase_tokens)
            if score > best_score:
                best, best_score = column, score
        return best

    def mentioned(self, text: str) -> list[ColumnInfo]:
        """Every column whose name appears in the sentence, in order.

        Plurals count too: people write "top 3 regions" for a column called Region.
        """
        haystack = normalise(text)
        found: list[ColumnInfo] = []
        for column in self.columns:
            needle = normalise(column.name)
            if not needle:
                continue
            pattern = rf"(?<![a-z0-9]){re.escape(needle)}(?:es|s)?(?![a-z0-9])"
            if re.search(pattern, haystack):
                found.append(column)
        if self.target is not None and re.search(r"\btarget\b", haystack) and self.target not in found:
            # "counts by target" names the outcome. It is added last so a column
            # the reader named outright still wins the axis.
            found.append(self.target)
        return found

    def owners_of(self, token: str) -> list[ColumnInfo]:
        """Columns that actually contain this value, most specific first."""
        needle = normalise(token)
        if not needle:
            return []
        scored: list[tuple[int, ColumnInfo]] = []
        for column in self.columns:
            values = {normalise(value) for value in column.values}
            if needle in values:
                # A column with few distinct values is the likelier grouping.
                scored.append((len(values), column))
        scored.sort(key=lambda pair: pair[0])
        return [column for _, column in scored]

    def first_of(self, *semantic_types: str) -> ColumnInfo | None:
        for column in self.columns:
            if column.semantic_type in semantic_types:
                return column
        return None


def looks_like_year(token: str) -> bool:
    return bool(re.fullmatch(r"(19|20)\d{2}", token.strip()))


def split_values(phrase: str) -> list[str]:
    """Split 'North, South and 2024' into candidate value tokens."""
    cleaned = re.sub(r"\band\b", ",", phrase, flags=re.IGNORECASE)
    parts = [part.strip(" \t\"'") for part in re.split(r"[,;]|/", cleaned)]
    return [part for part in parts if part]
