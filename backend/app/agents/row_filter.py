"""A row filter written in plain words, turned into SQL over the real columns.

A beginner asks for "only the rows where Contract is 'Two year'", not for a WHERE
clause. The column has to exist in the profile and the value becomes a quoted
literal, so nothing the reader types reaches the engine as executable text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

# Longest first: at one position "is not" must win over "is", and ">=" over ">".
_OPERATORS: tuple[tuple[str, str], ...] = (
    ("is not equal to", "!="),
    ("not equal to", "!="),
    ("is not", "!="),
    ("!=", "!="),
    ("<>", "!="),
    ("greater than or equal to", ">="),
    ("less than or equal to", "<="),
    ("at least", ">="),
    ("at most", "<="),
    (">=", ">="),
    ("<=", "<="),
    ("greater than", ">"),
    ("more than", ">"),
    ("less than", "<"),
    ("above", ">"),
    ("below", "<"),
    ("over", ">"),
    ("under", "<"),
    (">", ">"),
    ("<", "<"),
    ("equals", "="),
    ("equal to", "="),
    ("is", "="),
    ("=", "="),
)


def _operator_pattern() -> re.Pattern[str]:
    parts = []
    for index, (text, _sql) in enumerate(_OPERATORS):
        body = re.escape(text)
        if text[0].isalpha():
            body = rf"\b{body}"
        if text[-1].isalpha():
            body = rf"{body}\b"
        parts.append(f"(?P<g{index}>{body})")
    return re.compile(r"\s*(?:" + "|".join(parts) + r")", re.IGNORECASE)


_OPERATOR = _operator_pattern()

_QUOTED = re.compile(r"\s*(['\"])(.*?)\1", re.DOTALL)
# A date like 2024-01-01 is not the number 2024, so a digit run only counts as a
# number when nothing word-like or date-like follows it.
_NUMBER = re.compile(r"\s*(-?\d+(?:\.\d+)?)(?![\w\-/])")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-]*")

# Where a bare value ends. "Two year to a csv file" is the value "Two year".
_VALUE_STOP = frozenset({
    "a", "an", "and", "as", "by", "csv", "download", "excel", "export", "file",
    "files", "for", "give", "in", "into", "me", "of", "on", "only", "or",
    "please", "row", "rows", "save", "the", "to", "where", "with", "xlsx",
})

_SUBSET_WORDS = ("only", "where", "just", "filter", "filtered", "excluding", "except")


def asks_for_subset(message: str) -> bool:
    """Whether the reader wanted some of the rows rather than all of them."""
    text = message.lower()
    return any(re.search(rf"\b{word}\b", text) for word in _SUBSET_WORDS)


def _value(text: str) -> tuple[str, bool] | None:
    """The literal the reader meant, and whether it reads as a number."""
    quoted = _QUOTED.match(text)
    if quoted:
        return quoted.group(2), False
    number = _NUMBER.match(text)
    if number:
        return number.group(1), True
    words: list[str] = []
    position = 0
    rest = text.lstrip()
    while True:
        match = _WORD.match(rest, position)
        if match is None:
            break
        word = match.group(0)
        if word.lower() in _VALUE_STOP:
            break
        words.append(word)
        position = match.end()
        while position < len(rest) and rest[position].isspace():
            position += 1
    return (" ".join(words), False) if words else None


def _identifier(column: str) -> str:
    return '"' + column.replace('"', '""') + '"'


def _literal(value: str, numeric: bool) -> str:
    if numeric:
        return value
    return "'" + value.replace("'", "''") + "'"


def row_filter(message: str, columns: Sequence[tuple[str, bool]]) -> str | None:
    """The conditions the reader asked for, joined by AND, or None.

    ``columns`` pairs each real column name with whether it holds numbers, so a
    comparison on Age uses a number and one on Contract uses a string.
    """
    names = sorted({name for name, _ in columns if name}, key=len, reverse=True)
    if not names:
        return None
    numeric = {name for name, is_numeric in columns if is_numeric}
    alternatives = []
    for index, name in enumerate(names):
        # "Order_Date" is written "order date" as often as it is typed exactly.
        body = r"[\s_]+".join(re.escape(part) for part in re.split(r"[\s_]+", name))
        alternatives.append(f"(?P<c{index}>\\b{body}\\b)")
    pattern = re.compile("|".join(alternatives), re.IGNORECASE)

    conditions: list[str] = []
    for match in pattern.finditer(message):
        operator = _OPERATOR.match(message, match.end())
        if operator is None or operator.lastindex is None:
            continue
        found = _value(message[operator.end():])
        if found is None:
            continue
        value, is_number = found
        column = names[int(match.lastgroup[1:])]
        sql = (
            f"{_identifier(column)} {_OPERATORS[operator.lastindex - 1][1]} "
            f"{_literal(value, is_number and column in numeric)}"
        )
        if sql not in conditions:
            conditions.append(sql)
    return " AND ".join(conditions) or None