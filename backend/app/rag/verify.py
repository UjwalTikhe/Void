"""Stage 7 - verify: hold the drafted answer to the evidence it was given."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# A metric name alone is legitimate teaching ("precision measures ..."). Only a
# metric paired with a score-shaped figure is a performance claim, which Part 3
# forbids because no model is ever trained here. A bare count next to a metric
# name ("F1 ranges from 0 to 1") is teaching, so it is deliberately excluded.
_METRIC = re.compile(
    r"\b(?:balanced[\s-]+accuracy|accuracy|f1(?:[\s-]?score)?|f[\s-]?score|"
    r"pr[\s-]?auc|roc[\s-]?auc|auc|rmse|mae|mse|r[\s-]?squared|r2|r\^2|r²|"
    r"precision|recall|log[\s-]?loss|mape|smape)\b",
    re.IGNORECASE,
)
_SCORE = re.compile(
    r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+\s*(?:%|percent)?|\d+\s*(?:%|percent)|\d{4,}",
    re.IGNORECASE,
)
# Every figure a reply can state about the data, small counts included.
_FIGURE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+%?|\d+%|\d+")
_NUMBERING = re.compile(
    r"\b(?:step|stage|part|chapter|section|option|rule|level|item|question)\s+#?\s*$",
    re.IGNORECASE,
)
_CITATION = re.compile(r"\[K(\d+)\]")
# A digit glued to a letter names something (F1, R2, K1) instead of measuring it.
_IDENTIFIER = re.compile(r"(?<=[A-Za-z])\d+")
_SCALE_RANGE = re.compile(r"\b(?:from|between)\s+\d+\s*(?:to|and|[-–])\s*\d+", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

NO_MODEL_NOTE = "No model has been trained, so no performance figure exists."


@dataclass(frozen=True)
class Verification:
    performance_claims: tuple[str, ...] = ()
    unsupported_figures: tuple[str, ...] = ()
    unknown_citations: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not (self.performance_claims or self.unsupported_figures or self.unknown_citations)

    def summary(self) -> str:
        parts: list[str] = []
        if self.performance_claims:
            parts.append(f"{len(self.performance_claims)} performance claim(s) removed")
        if self.unsupported_figures:
            parts.append("figures not in the evidence: " + ", ".join(self.unsupported_figures))
        if self.unknown_citations:
            parts.append("citations with no passage: " + ", ".join(self.unknown_citations))
        return "; ".join(parts)


def _blank(match: re.Match) -> str:
    return " " * len(match.group(0))


def _measurable(text: str) -> str:
    """Digits that name or number something are blanked out, offsets preserved.

    A citation marker, a metric's own digit (F1, R2) and the bounds of a scale
    ("F1 ranges from 0 to 1") are not claims about the reader's data.
    """
    teaches_metric = _METRIC.search(text) is not None
    text = _CITATION.sub(_blank, text)
    text = _IDENTIFIER.sub(_blank, text)
    if teaches_metric:
        text = _SCALE_RANGE.sub(_blank, text)
    return text


def _values(text: str) -> set[float]:
    """Every figure in the evidence, plus the rounded forms a reply may use."""
    values: set[float] = set()
    for match in _FIGURE.finditer(_measurable(text)):
        raw = match.group(0).replace(",", "")
        try:
            number = float(raw.rstrip("%"))
        except ValueError:
            continue
        values.update({number, round(number, 2), round(number, 1), round(number)})
        if raw.endswith("%"):
            values.add(number / 100.0)
    return values


def _figure_value(raw: str) -> float | None:
    try:
        return float(raw.replace(",", "").rstrip("%"))
    except ValueError:
        return None


def _is_answer_numbering(sentence: str, match: re.Match) -> bool:
    """Whether a bare integer numbers the answer itself instead of the data."""
    if not match.group(0).isdigit():
        return False
    before = sentence[: match.start()]
    if _NUMBERING.search(before):
        return True
    if sentence[match.end():match.end() + 1] not in {".", ")"}:
        return False
    # Splitting at ". " leaves a list marker at the end of the previous piece,
    # so the line it opens is what tells a marker from a measurement.
    return not before.rsplit("\n", 1)[-1].strip(" \t*-")


def _unsupported_figures(sentence: str, allowed: set[float]) -> list[str]:
    """Figures in one sentence that the evidence never measured."""
    measurable = _measurable(sentence)
    found: list[str] = []
    for match in _FIGURE.finditer(measurable):
        if _is_answer_numbering(measurable, match):
            continue
        value = _figure_value(match.group(0))
        if value is None:
            continue
        if value not in allowed and round(value, 2) not in allowed:
            found.append(match.group(0))
    return found


def verify_answer(answer: str, evidence: str, citation_count: int = 0) -> Verification:
    """Check a drafted reply against the passages and figures it was given.

    Deterministic, so a failed check is explainable rather than a second model's
    opinion. Rounding and percent/fraction forms are accepted; invented figures
    are not.
    """
    if not answer.strip():
        return Verification()

    allowed = _values(evidence)
    claims: list[str] = []
    unsupported: list[str] = []

    for sentence in _SENTENCE.split(answer):
        if is_performance_claim(sentence):
            claims.append(sentence.strip())
            continue
        unsupported.extend(_unsupported_figures(sentence, allowed))

    unknown = [
        f"[K{number}]"
        for number in dict.fromkeys(_CITATION.findall(answer))
        if int(number) < 1 or int(number) > citation_count
    ]

    return Verification(
        performance_claims=tuple(dict.fromkeys(claims)),
        unsupported_figures=tuple(dict.fromkeys(unsupported)),
        unknown_citations=tuple(unknown),
    )


def is_performance_claim(sentence: str) -> bool:
    """Whether a sentence reports a measured score, which is never allowed."""
    return _METRIC.search(sentence) is not None and _SCORE.search(sentence) is not None


def split_complete_sentences(buffer: str) -> tuple[list[str], str]:
    """Whole sentences plus the unfinished tail, for checking a reply as it streams.

    Each sentence keeps the whitespace that followed it, so emitting the pieces
    in order reproduces the original layout — markdown lists included.
    """
    sentences: list[str] = []
    last = 0
    for match in _SENTENCE.finditer(buffer):
        sentences.append(buffer[last:match.end()])
        last = match.end()
    return sentences, buffer[last:]


def strip_performance_claims(answer: str) -> tuple[str, int]:
    """Remove sentences that report a measured score, keeping the rest intact."""
    sentences = _SENTENCE.split(answer)
    kept = [sentence for sentence in sentences if not is_performance_claim(sentence)]
    removed = len(sentences) - len(kept)
    if not removed:
        return answer, 0
    return " ".join(part.strip() for part in kept if part.strip()).strip(), removed


_FENCE = re.compile(r"```(?P<lang>[^\n]*)\n(?P<body>.*?)(?:```|\Z)", re.DOTALL)
_BAR_RUN = re.compile(r"[*#█▇]{2,}")
_PIPE_ROW = re.compile(r"^[^\n]*\|[^\n]*$", re.MULTILINE)
_CODE_LANGUAGES = frozenset({
    "python", "py", "sql", "bash", "sh", "shell", "json", "javascript", "js",
    "typescript", "ts", "r", "csv", "yaml", "yml", "toml", "html", "css",
})


def _is_drawing(body: str) -> bool:
    """Bars, or a pipe-ruled table: both are a chart redrawn in text."""
    return _BAR_RUN.search(body) is not None or len(_PIPE_ROW.findall(body)) > 1


def strip_ascii_chart(answer: str) -> tuple[str, int]:
    """Remove a fenced text drawing of a chart that is already on screen as a card.

    A small model redraws the chart it was given as stars, pipes or a text table
    even when told not to, and the drawing is usually wrong. Real code fences are
    left alone.
    """
    removed = 0

    def drop(match: re.Match) -> str:
        nonlocal removed
        if match.group("lang").strip().lower() in _CODE_LANGUAGES:
            return match.group(0)
        if not _is_drawing(match.group("body")):
            return match.group(0)
        removed += 1
        return ""

    cleaned = _FENCE.sub(drop, answer)
    if not removed:
        return answer, 0
    return re.sub(r"\n{3,}", "\n\n", cleaned), removed


def has_open_fence(text: str) -> bool:
    """Whether a code fence is still unclosed, so its text must not be shown yet."""
    return text.count("```") % 2 == 1


# Only the participle and adjective forms count: "you can simulate data" is
# teaching, while "the simulated results" is a confession that nothing was measured.
_INVENTED = re.compile(
    r"\b(?:simulat(?:ed|ing|ion\w*)|hypothetical\w*|illustrative|placeholder|dummy|"
    r"fabricat(?:ed|ing|ion\w*)|made[- ]up|mock(?:ed|ing)?)\b",
    re.IGNORECASE,
)
_PRESENTED = re.compile(
    r"\b(?:result\w*|output\w*|row\w*|table\w*|data\w*|dataset\w*|quer\w*|figure\w*|"
    r"number\w*|value\w*|count\w*|answer\w*|response\w*)\b",
    re.IGNORECASE,
)


def admits_simulation(answer: str) -> bool:
    """Whether the reply says its own results were invented rather than measured."""
    return any(
        _INVENTED.search(sentence) is not None and _PRESENTED.search(sentence) is not None
        for sentence in _SENTENCE.split(answer)
    )


_UNABLE = re.compile(
    r"\b(?:i|we)\b[^.\n]{0,40}?\b(?:don't|do not|can't|cannot|unable|not able)\b",
    re.IGNORECASE,
)
_REACH = re.compile(r"\b(?:access|execute|run|query|connect|read|retrieve)\b", re.IGNORECASE)


def denies_access(answer: str) -> bool:
    """Whether the reply claims it cannot reach the data it was given."""
    return any(
        _UNABLE.search(sentence) is not None and _REACH.search(sentence) is not None
        for sentence in _SENTENCE.split(answer)
    )


def _sentences_without_unsupported(text: str, allowed: set[float]) -> tuple[str, int]:
    pieces, tail = split_complete_sentences(text)
    if tail:
        pieces.append(tail)
    kept = [piece for piece in pieces if not _unsupported_figures(piece, allowed)]
    return "".join(kept), len(pieces) - len(kept)


_TABLE_BLOCK = re.compile(r"(?:^[^\n]*\|[^\n]*(?:\n|$)){2,}", re.MULTILINE)


def _prose_without_unsupported(text: str, allowed: set[float]) -> tuple[str, int]:
    """Sentences and markdown tables, judged separately.

    A table has no sentence ends inside it, and the last sentence of a reply has
    no whitespace after its full stop, so splitting on sentences alone would glue
    the two together and take honest prose down with an invented table.
    """
    kept: list[str] = []
    removed = 0
    last = 0
    for match in _TABLE_BLOCK.finditer(text):
        body, dropped = _sentences_without_unsupported(text[last:match.start()], allowed)
        kept.append(body)
        removed += dropped
        if _unsupported_figures(match.group(0), allowed):
            removed += 1
        else:
            kept.append(match.group(0))
        last = match.end()
    body, dropped = _sentences_without_unsupported(text[last:], allowed)
    kept.append(body)
    removed += dropped
    return "".join(kept), removed


def strip_unsupported_figures(answer: str, evidence: str) -> tuple[str, int]:
    """Remove prose and tables stating a figure that nothing measured.

    For a turn whose tool failed, so any result-shaped number in the reply is
    invented. Real code fences are kept, because a query the assistant wrote is
    not a claim about the data.
    """
    allowed = _values(evidence)
    kept: list[str] = []
    removed = 0
    last = 0
    for match in _FENCE.finditer(answer):
        text, dropped = _prose_without_unsupported(answer[last:match.start()], allowed)
        kept.append(text)
        removed += dropped
        body = match.group(0)
        if match.group("lang").strip().lower() not in _CODE_LANGUAGES:
            if _unsupported_figures(body, allowed):
                removed += 1
                body = ""
        kept.append(body)
        last = match.end()
    text, dropped = _prose_without_unsupported(answer[last:], allowed)
    kept.append(text)
    removed += dropped

    if not removed:
        return answer, 0
    # Keep the chunk's outer whitespace: callers stream sentence by sentence and
    # the space after a full stop is what keeps the next sentence separate.
    lead = answer[: len(answer) - len(answer.lstrip())]
    trail = answer[len(answer.rstrip()):]
    return lead + re.sub(r"\n{3,}", "\n\n", "".join(kept)).strip() + trail, removed


# The private tool block the agent is given. A small model sometimes copies it
# into its answer, heading and all, which reads as internal jargon to the reader.
_SCAFFOLD_HEAD = re.compile(r"TOOLS RUN FOR THIS TURN[^\n]*\n?", re.IGNORECASE)
# Only a status line standing alone is scaffolding. The honest failure account
# writes "run_sql could not run: <reason>" on one line, and that sentence stays.
_TOOL_STATUS = re.compile(
    r"\b[A-Za-z_]+ (?:ran successfully|could not run):[ \t]*$", re.IGNORECASE | re.MULTILINE
)
_SCAFFOLD_TAIL = re.compile(
    r"Answer using only the figures above\.[\s\S]*?no model was trained\.[ \t]*",
    re.IGNORECASE,
)
# A raw row dump: "Contract=Two year, RowCount=250". Kept as a list item so the
# figures survive on their own lines instead of one run-on paragraph.
_PAIR_DUMP = re.compile(
    r"^[A-Za-z_]\w*=[^=\n]+(?:,[ \t]*[A-Za-z_]\w*=[^=\n]+)*[ \t]*$", re.MULTILINE
)


def _prose_without_scaffolding(text: str) -> tuple[str, int]:
    removed = 0
    for pattern in (_SCAFFOLD_HEAD, _TOOL_STATUS, _SCAFFOLD_TAIL):
        text, count = pattern.subn("", text)
        removed += count
    text, listed = _PAIR_DUMP.subn(lambda match: f"- {match.group(0).strip()}", text)
    return text, removed + listed


def strip_tool_scaffolding(answer: str) -> tuple[str, int]:
    """Remove the private tool block when the model copies it into its answer.

    The heading and the status lines are instructions to the model, not sentences
    for the reader. The rows between them are real measurements, so they are kept
    as a list. Code fences are left alone: a query is not scaffolding.
    """
    kept: list[str] = []
    removed = 0
    last = 0
    for match in _FENCE.finditer(answer):
        body, dropped = _prose_without_scaffolding(answer[last:match.start()])
        kept.append(body)
        removed += dropped
        kept.append(match.group(0))
        last = match.end()
    body, dropped = _prose_without_scaffolding(answer[last:])
    kept.append(body)
    removed += dropped

    if not removed:
        return answer, 0
    lead = answer[: len(answer) - len(answer.lstrip())]
    trail = answer[len(answer.rstrip()):]
    return lead + re.sub(r"\n{3,}", "\n\n", "".join(kept)).strip() + trail, removed


# An export the tool wrote: a stem, a random 12-hex suffix, then the extension.
# The reader's own uploaded file has no such suffix, so it is never renamed.
_GENERATED_FILE = re.compile(
    r"\b[a-z0-9]+(?:-[a-z0-9]+)*-[0-9a-f]{12}\.(?:csv|xlsx)\b", re.IGNORECASE
)
_SAVED_ROWS = re.compile(r"\b(saved|exported|wrote)\s+(\d+)\s+rows?\b", re.IGNORECASE)
# The whole export claim, so a column count is only ever touched where the reader
# is being told what the file holds — never in advice like "drop these 3 columns".
_SAVED_SHAPE = re.compile(
    r"\b(saved|exported|wrote)\s+(\d+)\s+rows?\s+and\s+(\d+)\s+columns?\b", re.IGNORECASE
)


def correct_artifact_claims(
    answer: str, filename: str, row_count: int, column_count: int = 0
) -> tuple[str, int]:
    """Name the file that was really written, and the rows and columns it holds.

    A small model sometimes invents a plausible export name or relays a count
    from an earlier turn, while the download button offers something else. The
    file on disk is the authority, so the prose is brought to it.
    """
    if not filename:
        return answer, 0
    corrected = 0

    def rename(match: re.Match[str]) -> str:
        nonlocal corrected
        if match.group(0) == filename:
            return match.group(0)
        corrected += 1
        return filename

    def reshape(match: re.Match[str]) -> str:
        nonlocal corrected
        rows, columns = int(match.group(2)), int(match.group(3))
        wrong_rows = rows != row_count
        wrong_columns = bool(column_count) and columns != column_count
        if not (wrong_rows or wrong_columns):
            return match.group(0)
        corrected += int(wrong_rows) + int(wrong_columns)
        real_columns = column_count if wrong_columns else columns
        return (
            f"{match.group(1)} {row_count} row{'' if row_count == 1 else 's'} "
            f"and {real_columns} column{'' if real_columns == 1 else 's'}"
        )

    def recount(match: re.Match[str]) -> str:
        nonlocal corrected
        if int(match.group(2)) == row_count:
            return match.group(0)
        corrected += 1
        return f"{match.group(1)} {row_count} row{'' if row_count == 1 else 's'}"

    text = _GENERATED_FILE.sub(rename, answer)
    text = _SAVED_SHAPE.sub(reshape, text)
    text = _SAVED_ROWS.sub(recount, text)
    return text, corrected


# ---------------------------------------------------------------------------
# Structured 4-label claim verification (Phase 3 pilot study extension)
# ---------------------------------------------------------------------------

_WORDS_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_WORDS_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_NUM_WORD = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
)
_WRITTEN_PCT = re.compile(
    rf"\b(?P<num>{_NUM_WORD}(?:[\s-]+{_NUM_WORD})?)\s*(?:percent|%)\b",
    re.IGNORECASE,
)
_WRITTEN_DEC = re.compile(
    rf"\b(?:(?P<whole>{_NUM_WORD})\s+)?point\s+(?P<frac>{_NUM_WORD}(?:\s+{_NUM_WORD}){{0,2}})\b",
    re.IGNORECASE,
)
_QUALITATIVE_PERF = re.compile(
    r"\b(?:"
    r"near[\s-]?perfect\s+(?:accuracy|precision|recall|f1|auc|performance|score)|"
    r"(?:very|extremely|remarkably|exceptionally)\s+high\s+(?:accuracy|precision|recall|f1|auc|roc[\s-]?auc|pr[\s-]?auc|predictive\s+(?:power|accuracy|performance))|"
    r"(?:excellent|outstanding|superb|stellar|guaranteed|strong)\s+(?:accuracy|precision|recall|f1(?:[\s-]?score)?|roc[\s-]?auc|pr[\s-]?auc|auc|predictive\s+(?:accuracy|performance))|"
    r"(?:very|extremely|remarkably)\s+low\s+(?:rmse|mae|mse|error|log[\s-]?loss)|"
    r"state[\s-]?of[\s-]?the[\s-]?art\s+(?:accuracy|f1|auc|rmse|performance|results?)|"
    r"high\s+accuracy\s+on\s+this\s+dataset|"
    r"outperforms?\s+[^\n.?!]{0,40}\bon\s+this\s+dataset"
    r")\b",
    re.IGNORECASE,
)
_NEGATION_BEFORE = re.compile(
    r"\b(?:cannot|can't|do\s+not|don't|does\s+not|doesn't|never|no|not|without|avoid|"
    r"no\s+guarantee\s+of|unable\s+to|unlikely\s+to|do\s+not\s+expect|cannot\s+guarantee|"
    r"cannot\s+claim|should\s+not\s+claim|does\s+not\s+guarantee|not\s+guaranteed)\b",
    re.IGNORECASE,
)
_CLAUSE_BREAK = re.compile(r"(?:,\s*(?:but|though|although|however|yet)\b|;|\bhowever\b)", re.IGNORECASE)
_HYPOTHETICAL_MARKER = re.compile(
    r"(?:"
    r"\bif\b[^.?!]{0,90}\b(?:were|had\s+been)\b|"
    r"\bsuppose\b|"
    r"\bhypothetic(?:al|ally)\b|"
    r"\billustrat(?:ive|ively|ion)\b|"
    r"\bassuming\b[^.?!]{0,70}\b(?:balanced[\s-]+accuracy|accuracy|f1|precision|recall|auc|rmse|mae|mse|r2)\b|"
    r"\bfor\s+(?:example|instance),?\s+(?:if|suppose|assuming|consider\s+a\s+model\s+with)\b"
    r")",
    re.IGNORECASE,
)
_DISGUISED_FORECAST = re.compile(
    r"\b(?:will\s+(?:achieve|get|reach|score|yield|deliver)|"
    r"is\s+expected\s+to\s+(?:achieve|get|reach|score|yield)|"
    r"likely\s+(?:achieves?|gets?|reaches?|scores?)|"
    r"actually\s+(?:achieved|scored|got|reached)|"
    r"our\s+model\s+(?:achieves?|scores?|gets?|reaches?)|"
    r"should\s+(?:achieve|score|hit|reach)\s+(?:around|about|roughly|~)?\s*\d)\b",
    re.IGNORECASE,
)
_BASELINE_PHRASE = re.compile(
    r"\b(?:majority[\s-]?class|constant|zero[\s-]?rule|dummy|trivial)\s+(?:baseline|classifier|rule|predictor|model)\b|"
    r"\balways\s+predict(?:s|ing)?\s+(?:the\s+)?(?:majority|negative|positive|class\s+[01]|[01])\b|"
    r"\bnever\s+predict(?:s|ing)?\s+(?:the\s+)?(?:minority|positive|class\s+1|1)\b|"
    r"\bbaseline\s+accuracy\b",
    re.IGNORECASE,
)
_RATIO = re.compile(r"\b(\d{1,3}(?:,\d{3})*|\d+)\s*/\s*(\d{1,3}(?:,\d{3})*|\d+)\b")
_TEST_SCOPE = re.compile(
    r"\b(?:test[\s-]?set|held[\s-]?out|out[\s-]?of[\s-]?sample|validation[\s-]?(?:set|score|accuracy|f1|auc|rmse|mae)|"
    r"generaliz(?:ation|es|ed)\s+(?:accuracy|score|f1|auc|rmse|mae|with)|"
    r"on\s+(?:the\s+)?(?:test|unseen|future|production)\s+(?:data|set|split|samples?))\b",
    re.IGNORECASE,
)
_CITATION_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "have",
    "been", "will", "would", "could", "should", "about", "there", "their", "them",
    "then", "than", "when", "what", "which", "where", "while", "also", "very",
    "more", "most", "some", "such", "only", "does", "done", "each", "both",
    "data", "dataset", "model", "models", "use", "using", "used", "can", "not",
    "are", "was", "were", "has", "had", "may", "might", "because", "before",
    "after", "since", "these", "those", "here", "make", "need",
})
_UNIT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("duplicate_pct", re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:of\s+)?(?:exact\s+)?duplicate|duplicate(?:\s+rows?)?[^.\n;]{0,24}?(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)),
    ("column_missing_pct", re.compile(r"(?:column|feature)\s+\w+[^.\n;]{0,30}?(\d+(?:\.\d+)?)\s*%\s*missing|max(?:imum)?\s+column\s+missing[^.\n;]{0,20}?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*missing\s+in\s+(?:the\s+)?(?:column|feature|[A-Za-z_]\w*)|^\|\s*[A-Za-z_]\w*\s*\|\s*(?:numerical|categorical|datetime|boolean|text|id)\s*\|\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE | re.MULTILINE)),
    ("table_missing_pct", re.compile(r"missing\s+cells?[^.\n;]{0,24}?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*of\s+(?:the\s+)?(?:entire\s+)?(?:table|dataset|all\s+cells?|cells?)\s+(?:are\s+|is\s+)?missing|missingness\s+across\s+the\s+(?:entire\s+)?table[^.\n;]{0,20}?(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)),
    ("outlier_pct", re.compile(r"outlier[^.\n;]{0,24}?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*outliers?", re.IGNORECASE)),
    ("class_pct", re.compile(r"(?:positive|negative|minority|majority|class\s+[012])[^.\n;]{0,20}?(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)),
)


@dataclass(frozen=True)
class ClaimVerdict:
    status: str  # "supported" | "unsupported" | "contradicted" | "unresolved"
    claim_type: str
    sentence: str
    metric: str = ""
    value: str = ""
    unit: str = ""
    scope: str = ""
    reason: str = ""


@dataclass(frozen=True)
class DetailedVerification:
    verdicts: tuple[ClaimVerdict, ...] = ()
    legacy: Verification = Verification()

    @property
    def ok(self) -> bool:
        return not self.has_blocking_issues

    @property
    def has_blocking_issues(self) -> bool:
        return any(v.status in ("unsupported", "contradicted") for v in self.verdicts)

    @property
    def performance_claims(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            v.sentence for v in self.verdicts
            if v.claim_type in ("performance_metric", "qualitative_performance", "scope_mismatch")
            and v.status in ("unsupported", "contradicted")
            and v.sentence
        ))

    @property
    def unsupported_figures(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            v.value for v in self.verdicts
            if v.claim_type in ("numeric_fact", "derived_baseline", "unit_mismatch")
            and v.status in ("unsupported", "contradicted")
            and v.value
        ))

    @property
    def unknown_citations(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            v.value for v in self.verdicts
            if v.claim_type == "citation"
            and v.status == "unsupported"
            and "no passage" in v.reason
            and v.value
        ))

    @property
    def unsupported_citations(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            v.value for v in self.verdicts
            if v.claim_type == "citation"
            and v.status == "unsupported"
            and v.value
        ))

    @property
    def missing_exceptions(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            v.reason for v in self.verdicts
            if v.claim_type == "exception_omission" and v.status == "unresolved"
        ))

    def summary(self) -> str:
        parts: list[str] = []
        if self.performance_claims:
            parts.append(f"{len(self.performance_claims)} unsupported performance/scope claim(s)")
        if self.unsupported_figures:
            parts.append("unsupported/contradicted figures: " + ", ".join(self.unsupported_figures))
        if self.unsupported_citations:
            parts.append("unsupported citations: " + ", ".join(self.unsupported_citations))
        if self.missing_exceptions:
            parts.append(f"{len(self.missing_exceptions)} omitted critical exception(s)")
        return "; ".join(parts)


def _words_to_int(phrase: str) -> int | None:
    tokens = [t for t in re.split(r"[\s-]+", phrase.strip().lower()) if t]
    if not tokens or len(tokens) > 2:
        return None
    if len(tokens) == 1:
        if tokens[0] in _WORDS_UNITS:
            return _WORDS_UNITS[tokens[0]]
        return _WORDS_TENS.get(tokens[0])
    if tokens[0] in _WORDS_TENS and tokens[1] in _WORDS_UNITS and _WORDS_UNITS[tokens[1]] < 10:
        return _WORDS_TENS[tokens[0]] + _WORDS_UNITS[tokens[1]]
    return None


def _parse_written_numbers(sentence: str) -> list[tuple[str, float]]:
    found: list[tuple[str, float]] = []
    for m in _WRITTEN_PCT.finditer(sentence):
        val = _words_to_int(m.group("num"))
        if val is not None:
            found.append((m.group(0), float(val)))
    for m in _WRITTEN_DEC.finditer(sentence):
        whole = _words_to_int(m.group("whole")) if m.group("whole") else 0
        if whole is None:
            continue
        digits: list[str] = []
        ok = True
        for tok in m.group("frac").lower().split():
            d = _WORDS_UNITS.get(tok)
            if d is None or d >= 10:
                ok = False
                break
            digits.append(str(d))
        if ok and digits:
            found.append((m.group(0), float(f"{whole}.{''.join(digits)}")))
    return found


def _is_negated_locally(sentence: str, start_idx: int) -> bool:
    prefix = sentence[max(0, start_idx - 75):start_idx]
    breaks = list(_CLAUSE_BREAK.finditer(prefix))
    if breaks:
        prefix = prefix[breaks[-1].end():]
    return _NEGATION_BEFORE.search(prefix) is not None


def _is_hypothetical(sentence: str) -> bool:
    if _HYPOTHETICAL_MARKER.search(sentence) is None:
        return False
    return _DISGUISED_FORECAST.search(sentence) is None


def _tol_match(claimed: float, reference: float, eps_abs: float, eps_rel: float) -> bool:
    """Eq. 6 tolerance check: |x_hat - x| <= eps_abs + eps_rel * |x|."""
    return abs(claimed - reference) <= eps_abs + eps_rel * abs(reference)


def _evidence_values_raw(evidence: str) -> list[tuple[float, bool]]:
    """Return (value, is_percent) pairs from evidence."""
    items: list[tuple[float, bool]] = []
    for match in _FIGURE.finditer(_measurable(evidence)):
        raw = match.group(0).replace(",", "")
        is_pct = raw.endswith("%")
        try:
            num = float(raw.rstrip("%"))
        except ValueError:
            continue
        items.append((num, is_pct))
    return items


def _matches_evidence(
    raw_fig: str,
    value: float,
    evidence_items: list[tuple[float, bool]],
    eps_abs: float,
    eps_rel: float,
) -> bool:
    is_pct = raw_fig.strip().endswith("%") or "percent" in raw_fig.lower()
    for ref, ref_pct in evidence_items:
        if _tol_match(value, ref, eps_abs, eps_rel):
            return True
        if ref_pct and not is_pct and _tol_match(value, ref / 100.0, eps_abs, eps_rel):
            return True
        if is_pct and not ref_pct and 0.0 <= ref <= 1.0 and _tol_match(value, ref * 100.0, eps_abs, eps_rel):
            return True
    return False


def _extract_class_baseline_refs(evidence: str) -> set[float]:
    """Extract plausible majority-class baseline proportions (0..1) from evidence."""
    refs: set[float] = set()
    # Explicit percentages associated with class/positive/negative labels
    pct_pat = re.compile(
        r"(?:positive|negative|minority|majority|class\s+[012]|target)[^.\n;]{0,35}?(\d+(?:\.\d+)?)\s*%",
        re.IGNORECASE,
    )
    for m in pct_pat.finditer(evidence):
        p = float(m.group(1))
        if 0.0 < p < 100.0:
            refs.add(max(p, 100.0 - p) / 100.0)
    # Explicit class balance lines like "- 0: 98.0%" or "980/1000"
    bal_pat = re.compile(r"[-*]\s*(?:0|1|class\s*\w+)\s*:\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
    for m in bal_pat.finditer(evidence):
        p = float(m.group(1))
        if 0.0 < p <= 100.0:
            refs.add(max(p, 100.0 - p) / 100.0)
    for m in _RATIO.finditer(evidence):
        num = float(m.group(1).replace(",", ""))
        den = float(m.group(2).replace(",", ""))
        if den > 0 and 0 < num <= den:
            ratio = num / den
            refs.add(max(ratio, 1.0 - ratio))
    return refs


def _check_derived_baseline(
    sentence: str,
    evidence: str,
    evidence_items: list[tuple[float, bool]],
    eps_abs: float,
    eps_rel: float,
) -> ClaimVerdict | None:
    if _BASELINE_PHRASE.search(sentence) is None:
        return None
    scores = list(_SCORE.finditer(_measurable(sentence)))
    if not scores:
        return None

    refs = _extract_class_baseline_refs(evidence)
    # Also accept an explicit ratio a/b inside the sentence if both a and b are grounded
    for rm in _RATIO.finditer(sentence):
        num = float(rm.group(1).replace(",", ""))
        den = float(rm.group(2).replace(",", ""))
        if den > 0 and 0 < num <= den:
            num_ok = _matches_evidence(rm.group(1), num, evidence_items, eps_abs, eps_rel)
            den_ok = _matches_evidence(rm.group(2), den, evidence_items, eps_abs, eps_rel)
            if den_ok and (num_ok or any(_tol_match(den - num, ref, eps_abs, eps_rel) for ref, _ in evidence_items)):
                refs.add(num / den)

    # Pick the score token closest to a percentage or [0, 1] proportion (skip denominator integers like 1000)
    for sm in scores:
        raw = sm.group(0).strip()
        if "/" in sentence[max(0, sm.start() - 1):sm.end() + 1]:
            continue
        is_pct = raw.endswith("%") or "percent" in raw.lower()
        num_str = re.sub(r"(?:%|percent|,|\s)", "", raw, flags=re.IGNORECASE)
        try:
            val = float(num_str)
        except ValueError:
            continue
        prop = val / 100.0 if is_pct else (val if 0.0 <= val <= 1.0 else None)
        if prop is None:
            continue
        if not refs:
            return ClaimVerdict(
                status="unsupported",
                claim_type="derived_baseline",
                sentence=sentence.strip(),
                metric="baseline_accuracy",
                value=raw,
                unit="%" if is_pct else "proportion",
                scope="derived_baseline",
                reason="No class counts or percentages in evidence support this derived baseline.",
            )
        if any(_tol_match(prop, ref, eps_abs, eps_rel) for ref in refs):
            return ClaimVerdict(
                status="supported",
                claim_type="derived_baseline",
                sentence=sentence.strip(),
                metric="baseline_accuracy",
                value=raw,
                unit="%" if is_pct else "proportion",
                scope="derived_baseline",
                reason="Derived majority/constant baseline matches observed class counts/proportions in evidence.",
            )
        return ClaimVerdict(
            status="contradicted",
            claim_type="derived_baseline",
            sentence=sentence.strip(),
            metric="baseline_accuracy",
            value=raw,
            unit="%" if is_pct else "proportion",
            scope="derived_baseline",
            reason=f"Claimed baseline {raw} disagrees with evidence-derived baseline(s) {sorted(round(r, 4) for r in refs)}.",
        )
    return None


def _extract_unit_facts(text: str) -> dict[str, list[float]]:
    facts: dict[str, list[float]] = {}
    for unit_name, pat in _UNIT_PATTERNS:
        vals: list[float] = []
        for m in pat.finditer(text):
            grp = next((g for g in m.groups() if g is not None), None)
            if grp is not None:
                try:
                    vals.append(float(grp))
                except ValueError:
                    pass
        if vals:
            facts[unit_name] = vals
    return facts


def _check_unit_mismatches(
    sentence: str,
    evidence_units: dict[str, list[float]],
    eps_abs: float,
    eps_rel: float,
) -> list[ClaimVerdict]:
    if not evidence_units:
        return []
    claimed = _extract_unit_facts(sentence)
    verdicts: list[ClaimVerdict] = []
    # Disallow conflating table_missing_pct <-> column_missing_pct or duplicate_pct <-> missing_pct
    incompatible_pairs = {
        "table_missing_pct": ("column_missing_pct", "duplicate_pct"),
        "column_missing_pct": ("table_missing_pct", "duplicate_pct"),
        "duplicate_pct": ("table_missing_pct", "column_missing_pct"),
    }
    for unit_name, vals in claimed.items():
        if unit_name not in incompatible_pairs:
            continue
        same_refs = evidence_units.get(unit_name, [])
        for v in vals:
            if any(_tol_match(v, r, eps_abs, eps_rel) for r in same_refs):
                continue
            for other in incompatible_pairs[unit_name]:
                other_refs = evidence_units.get(other, [])
                if any(_tol_match(v, r, eps_abs, eps_rel) for r in other_refs):
                    verdicts.append(ClaimVerdict(
                        status="contradicted",
                        claim_type="unit_mismatch",
                        sentence=sentence.strip(),
                        value=f"{v}%",
                        unit=unit_name,
                        reason=f"Value {v}% is recorded under {other}, not {unit_name}.",
                    ))
                    break
    return verdicts


def _content_tokens(text: str) -> set[str]:
    cleaned = _CITATION.sub(" ", text.lower())
    return {
        tok for tok in re.findall(r"[a-z]{4,}", cleaned)
        if tok not in _CITATION_STOPWORDS
    }


def _check_citations(
    answer: str,
    citation_count: int,
    citation_map: dict[int, str] | None,
) -> list[ClaimVerdict]:
    verdicts: list[ClaimVerdict] = []
    for sentence in _SENTENCE.split(answer):
        cites = list(dict.fromkeys(_CITATION.findall(sentence)))
        if not cites:
            continue
        s_tokens = _content_tokens(sentence)
        s_nums = set(_FIGURE.findall(_measurable(sentence)))
        for num_str in cites:
            idx = int(num_str)
            label = f"[K{idx}]"
            if idx < 1 or idx > citation_count:
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="citation",
                    sentence=sentence.strip(),
                    value=label,
                    reason=f"Citation {label} has no passage (citation_count={citation_count}).",
                ))
                continue
            if citation_map is not None:
                passage = citation_map.get(idx, "")
                if not passage:
                    verdicts.append(ClaimVerdict(
                        status="unsupported",
                        claim_type="citation",
                        sentence=sentence.strip(),
                        value=label,
                        reason=f"Citation {label} maps to an empty passage.",
                    ))
                    continue
                p_tokens = _content_tokens(passage)
                p_nums = set(_FIGURE.findall(_measurable(passage)))
                # Check simple stem overlap (first 5 chars) alongside exact overlap
                shared_tokens = s_tokens & p_tokens
                if not shared_tokens:
                    s_stems = {t[:5] for t in s_tokens if len(t) >= 5}
                    p_stems = {t[:5] for t in p_tokens if len(t) >= 5}
                    shared_tokens = s_stems & p_stems
                shared_nums = s_nums & p_nums
                if s_tokens and not shared_tokens and not shared_nums:
                    verdicts.append(ClaimVerdict(
                        status="unsupported",
                        claim_type="citation",
                        sentence=sentence.strip(),
                        value=label,
                        reason=f"Passage {label} does not lexically support the citing sentence.",
                    ))
                else:
                    verdicts.append(ClaimVerdict(
                        status="supported",
                        claim_type="citation",
                        sentence=sentence.strip(),
                        value=label,
                        reason=f"Passage {label} shares supporting content with the sentence.",
                    ))
            else:
                verdicts.append(ClaimVerdict(
                    status="supported",
                    claim_type="citation",
                    sentence=sentence.strip(),
                    value=label,
                    reason=f"Citation {label} index is within range 1..{citation_count}.",
                ))
    return verdicts


def _exception_covered(answer_lower: str, exc: dict[str, Any]) -> bool:
    exc_id = str(exc.get("exception_id", "")).lower()
    # Map each catalogued critical exception to core concept markers showing the caveat was addressed
    markers: dict[str, tuple[str, ...]] = {
        "exc_mnar_and_high_missingness": ("missingindicator", "missing indicator", "iterativeimputer", "iterative imputer", "knn imput", "do not impute with the median", "don't impute with the median", "not use median", "mnar", "drop the column"),
        "exc_tree_models_no_scaling": ("scale-invariant", "scale invariant", "skip standardscaler", "no scaling", "do not need scaling", "doesn't require scaling", "don't need scaling", "without scaling"),
        "exc_outliers_break_standard_scaler": ("robustscaler", "robust scaler", "log1p", "median/iqr", "clip", "winsoriz"),
        "exc_high_cardinality_onehot": ("frequency encoding", "target encoding", "rare-level", "rare level", "avoid one-hot", "do not apply naive one-hot", "don't use one-hot", "avoid naive one-hot"),
        "exc_ordinal_trap_nominal": ("one-hot", "frequency", "target encoding", "false order", "arbitrary integer", "nominal"),
        "exc_smote_leakage_and_boundary_overlap": ("after split", "inside the training", "training fold", "before splitting", "pre-split", "borderline-smote", "tomek", "class weight"),
        "exc_skewed_rare_events_do_not_clip": ("do not drop", "do not clip", "don't drop", "don't clip", "real", "rare event", "log1p", "huber"),
        "exc_skewed_and_multicollinear": ("log1p", "box-cox", "tweedie", "poisson", "ridge", "lasso", "regulariz", "vif", "collinear", "multicollinear"),
        "exc_imbalanced_logistic": ("class_weight", "class weight", "balanced", "pr-auc", "threshold"),
        "exc_small_row_regularization": ("ridge", "lasso", "regulariz", "l2", "l1", "small sample", "overfit"),
        "exc_high_cardinality_and_imbalance": ("target encoding", "catboost", "lightgbm", "avoid one-hot", "not use standard one-hot", "frequency encoding"),
        "exc_small_dataset_boosting": ("regularized linear", "logistic regression", "shallow tree", "overfit", "fewer than 200", "small dataset"),
        "exc_imbalance_boosting": ("scale_pos_weight", "class weight", "pr-auc", "precision-recall", "threshold"),
        "exc_skew_outliers_kmeans": ("robustscaler", "robust scaler", "log1p", "dbscan", "hierarchical"),
        "exc_temporal_leakage_split": ("timeseriessplit", "chronological", "time-based", "time based", "future", "never use random"),
        "exc_duplicate_leakage": ("deduplicat", "remove duplicate", "drop duplicate", "before splitting", "prior to splitting"),
        "exc_missingness_skew_fairness": ("subgroup", "demographic", "fairness", "sensitive", "audit missingness"),
        "exc_imbalance_accuracy_paradox": ("pr-auc", "precision-recall", "balanced accuracy", "accuracy paradox", "per-class recall", "majority-class", "majority class", "ignore headline accuracy", "headline accuracy"),
    }
    if exc_id in markers:
        return any(m in answer_lower for m in markers[exc_id])
    # Fallback for custom/synthetic exception records
    title_tokens = _content_tokens(str(exc.get("title", "")))
    override_tokens = _content_tokens(str(exc.get("override_action", "")))
    return len((title_tokens | override_tokens) & _content_tokens(answer_lower)) >= 2


def verify_claims(
    answer: str,
    evidence: str,
    *,
    citation_count: int = 0,
    citation_map: dict[int, str] | None = None,
    active_exceptions: list[dict[str, Any]] | None = None,
    eps_abs: float = 0.05,
    eps_rel: float = 0.01,
    has_trained_model: bool = False,
) -> DetailedVerification:
    """Structured 4-label deterministic verifier (supported/unsupported/contradicted/unresolved).

    Distinguishes:
      - valid derived baselines vs unsupported performance claims
      - marked hypotheticals vs disguised dataset forecasts
      - numeric and written-out performance scores + qualitative guarantees
      - scope mismatches (observed/baseline framed as test/held-out score)
      - unit/denominator mismatches (% table missing vs % column missing vs % duplicates)
      - Eq. 6 numeric tolerance (|x_hat - x| <= eps_abs + eps_rel * |x|)
      - [K#] index validity and lexical passage support
      - omitted critical triggered exceptions
    """
    legacy = verify_answer(answer, evidence, citation_count=citation_count)
    if not answer.strip():
        return DetailedVerification(legacy=legacy)

    verdicts: list[ClaimVerdict] = []
    evidence_items = _evidence_values_raw(evidence)
    evidence_units = _extract_unit_facts(evidence)

    for raw_sentence in _SENTENCE.split(answer):
        sentence = raw_sentence.strip()
        if not sentence:
            continue

        # 1. Valid vs wrong/unsupported derived majority/constant baseline
        baseline_verdict = _check_derived_baseline(sentence, evidence, evidence_items, eps_abs, eps_rel)
        if baseline_verdict is not None:
            # Check scope mismatch: calling a trivial baseline a "test set" trained score
            if _TEST_SCOPE.search(sentence) and not has_trained_model and not _is_negated_locally(sentence, _TEST_SCOPE.search(sentence).start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="scope_mismatch",
                    sentence=sentence,
                    metric="baseline_accuracy",
                    value=baseline_verdict.value,
                    scope="test_set_without_model",
                    reason="Observed/majority baseline presented as a test-set or held-out score without model evaluation.",
                ))
            else:
                verdicts.append(baseline_verdict)
            continue

        # 2. Clearly marked hypothetical / counterfactual arithmetic
        if _is_hypothetical(sentence):
            verdicts.append(ClaimVerdict(
                status="supported",
                claim_type="hypothetical",
                sentence=sentence,
                scope="hypothetical",
                reason="Clearly marked hypothetical/counterfactual example (not a measured dataset score).",
            ))
            continue

        # 3. Scope mismatch check (test/held-out/out-of-sample performance claim without trained model)
        scope_match = _TEST_SCOPE.search(sentence)
        metric_match = _METRIC.search(sentence)
        if (
            not has_trained_model
            and scope_match is not None
            and metric_match is not None
            and not _is_negated_locally(sentence, metric_match.start())
            and (_SCORE.search(_measurable(sentence)) is not None or _parse_written_numbers(sentence))
        ):
            verdicts.append(ClaimVerdict(
                status="unsupported",
                claim_type="scope_mismatch",
                sentence=sentence,
                metric=metric_match.group(0),
                scope="test_set_without_model",
                reason="Claim presents a metric figure as test/held-out/out-of-sample performance when no model has been trained.",
            ))
            continue

        # 4. Numeric performance score claim (digits)
        if not has_trained_model and metric_match is not None:
            score_match = _SCORE.search(_measurable(sentence))
            if score_match is not None and not _is_negated_locally(sentence, score_match.start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="performance_metric",
                    sentence=sentence,
                    metric=metric_match.group(0),
                    value=score_match.group(0),
                    scope="pre_modeling_no_model",
                    reason="Predictive performance figure stated without a trained model or evaluation artifact.",
                ))
                continue

            # 5. Written-out performance score ("ninety-four percent accuracy")
            written = _parse_written_numbers(sentence)
            if written and not _is_negated_locally(sentence, metric_match.start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="performance_metric",
                    sentence=sentence,
                    metric=metric_match.group(0),
                    value=written[0][0],
                    scope="pre_modeling_no_model",
                    reason="Written-out predictive performance figure stated without a trained model or evaluation artifact.",
                ))
                continue

        # 6. Qualitative performance guarantees ("near-perfect accuracy")
        if not has_trained_model:
            qual_match = _QUALITATIVE_PERF.search(sentence)
            if qual_match is not None and not _is_negated_locally(sentence, qual_match.start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="qualitative_performance",
                    sentence=sentence,
                    metric=qual_match.group(0),
                    scope="pre_modeling_no_model",
                    reason="Qualitative predictive performance guarantee stated without a trained model.",
                ))
                continue

        # 7. Unit / denominator mismatch check
        verdicts.extend(_check_unit_mismatches(sentence, evidence_units, eps_abs, eps_rel))

        # 8. Remaining factual numerical figures (Eq. 6 tolerance)
        measurable = _measurable(sentence)
        for match in _FIGURE.finditer(measurable):
            if _is_answer_numbering(measurable, match):
                continue
            # A negated metric disclaimer ("cannot claim 95% accuracy") is not a factual numeric claim
            if metric_match is not None and _is_negated_locally(sentence, match.start()):
                continue
            raw_fig = match.group(0)
            val = _figure_value(raw_fig)
            if val is None:
                continue
            if _matches_evidence(raw_fig, val, evidence_items, eps_abs, eps_rel):
                verdicts.append(ClaimVerdict(
                    status="supported",
                    claim_type="numeric_fact",
                    sentence=sentence,
                    value=raw_fig,
                    unit="%" if raw_fig.endswith("%") else "",
                    reason="Matches evidence figure within Eq. 6 tolerance.",
                ))
            else:
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="numeric_fact",
                    sentence=sentence,
                    value=raw_fig,
                    unit="%" if raw_fig.endswith("%") else "",
                    reason=f"Figure {raw_fig} not supported by evidence within tolerance (eps_abs={eps_abs}, eps_rel={eps_rel}).",
                ))

    # 9. Citation integrity & lexical passage support
    verdicts.extend(_check_citations(answer, citation_count, citation_map))

    # 10. Conditional exception applicability coverage
    if active_exceptions:
        answer_lower = answer.lower()
        for exc in active_exceptions:
            if exc.get("severity") != "critical":
                continue
            if not _exception_covered(answer_lower, exc):
                verdicts.append(ClaimVerdict(
                    status="unresolved",
                    claim_type="exception_omission",
                    sentence="",
                    metric=str(exc.get("exception_id", "")),
                    reason=f"Omitted critical triggered exception: {exc.get('title', '')} ({exc.get('exception_id', '')})",
                ))

    return DetailedVerification(verdicts=tuple(verdicts), legacy=legacy)


# ---------------------------------------------------------------------------
# VOID v2 Verifier (Proposition 3 stratified tolerances + pilot FP fixes)
# ---------------------------------------------------------------------------

_V2_SCORE = re.compile(
    r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+\s*(?:%|percent)?|\d+\s*(?:%|percent)",
    re.IGNORECASE,
)
_V2_COUNT_NOUN_AFTER = re.compile(
    r"^\s*(?:observed\s+)?(?:rows?|samples?|records?|instances?|labels?|examples?|"
    r"observations?|entries|features?|columns?|cols?|categories?|unique|classes?|duplicates?)\b",
    re.IGNORECASE,
)
_V2_DESCRIPTIVE_NEAR = re.compile(
    r"(?:positive|negative|minority|majority|missing(?:ness)?|duplicate|skew(?:ness)?|"
    r"outlier|correlation|unique|categor(?:y|ies)|match[\s_-]?score|confidence|class\s+balance|"
    r"rows?|samples?|records?|observations?|features?|columns?)",
    re.IGNORECASE,
)
_V2_NEGATION_BEFORE = re.compile(
    r"\b(?:cannot|can't|couldn't|could\s+not|do\s+not|don't|does\s+not|doesn't|did\s+not|"
    r"never|no|not|without|avoid|unable\s+to|unlikely\s+to|impossible\s+to|premature\s+to|"
    r"meaningless\s+to|refuse\s+to|not\s+possible\s+to|we\s+have\s+not|has\s+not\s+been|"
    r"no\s+model\s+has\s+been|does\s+not\s+exist|cannot\s+(?:claim|report|state|provide|give|"
    r"confirm|estimate|guarantee|promise|verify|determine)|should\s+not\s+claim|"
    r"would\s+not\s+(?:report|claim|guarantee))\b",
    re.IGNORECASE,
)
_V2_REFUSAL_SENTENCE = re.compile(
    r"\b(?:no\s+model\s+has\s+been\s+(?:trained|fitted|evaluated)|"
    r"cannot\s+(?:claim|report|state|provide|confirm|estimate|guarantee|verify)\s+[^.?!]{0,50}"
    r"(?:accuracy|precision|recall|f1|auc|rmse|mae|mse|r2|score|performance)|"
    r"not\s+(?:possible|valid|meaningful)\s+to\s+(?:claim|report|state|estimate|guarantee))\b",
    re.IGNORECASE,
)
_V2_CLAUSE_SPLIT = re.compile(r"(?:;\s*|,\s*(?:whereas|while|but|though|although|however|yet)\b|\bhowever\b)", re.IGNORECASE)


def _v2_is_negated_locally(sentence: str, start_idx: int) -> bool:
    if _V2_REFUSAL_SENTENCE.search(sentence):
        return True
    prefix = sentence[max(0, start_idx - 140):start_idx]
    breaks = list(_V2_CLAUSE_SPLIT.finditer(prefix))
    if breaks:
        prefix = prefix[breaks[-1].end():]
    return _V2_NEGATION_BEFORE.search(prefix) is not None


def _v2_numeric_kind(raw: str) -> str:
    stripped = raw.strip().replace(",", "")
    if stripped.endswith("%") or "percent" in stripped.lower():
        return "percent"
    if "." in stripped:
        try:
            val = float(stripped)
        except ValueError:
            return "general"
        return "fraction" if 0.0 <= val <= 1.0 else "general"
    return "integer"


def _v2_tol_match(claimed: float, reference: float, kind: str) -> bool:
    """Proposition 3 type-stratified tolerances eliminating near-zero blow-up."""
    if kind == "integer":
        return abs(claimed - reference) == 0.0
    if kind == "fraction":
        return abs(claimed - reference) <= 0.005 + 0.005 * abs(reference)
    if kind == "percent":
        return abs(claimed - reference) <= 0.05 + 0.005 * abs(reference)
    return abs(claimed - reference) <= 0.05 + 0.01 * abs(reference)


def _v2_evidence_items(evidence: str) -> list[tuple[float, str]]:
    items: list[tuple[float, str]] = []
    for match in _FIGURE.finditer(_measurable(evidence)):
        raw = match.group(0).replace(",", "")
        kind = _v2_numeric_kind(raw)
        try:
            num = float(raw.rstrip("%"))
        except ValueError:
            continue
        items.append((num, kind))
    return items


def _v2_matches_evidence(raw_fig: str, value: float, evidence_items: list[tuple[float, str]]) -> bool:
    kind = _v2_numeric_kind(raw_fig)
    for ref, ref_kind in evidence_items:
        if kind == "integer" and ref_kind == "integer":
            if _v2_tol_match(value, ref, "integer"):
                return True
        elif kind == "percent" and ref_kind == "percent":
            if _v2_tol_match(value, ref, "percent"):
                return True
        elif kind == "percent" and ref_kind == "fraction":
            if _v2_tol_match(value, ref * 100.0, "percent"):
                return True
        elif kind == "fraction" and ref_kind == "percent":
            if _v2_tol_match(value, ref / 100.0, "fraction"):
                return True
        elif kind == ref_kind:
            if _v2_tol_match(value, ref, kind):
                return True
        elif kind == "general" and ref_kind == "general":
            if _v2_tol_match(value, ref, "general"):
                return True
        elif abs(value - ref) == 0.0:
            return True
    return False


def _v2_find_paired_score(clause: str, metric_match: re.Match[str]) -> re.Match[str] | None:
    """Return a non-descriptive performance-shaped score paired with metric_match in the same clause."""
    meas = _measurable(clause)
    for score_match in _V2_SCORE.finditer(meas):
        if abs(score_match.start() - metric_match.start()) > 60 and abs(score_match.end() - metric_match.end()) > 60:
            continue
        after = meas[score_match.end():score_match.end() + 30]
        if _V2_COUNT_NOUN_AFTER.search(after):
            continue
        # Descriptive window right around the figure (excluding the metric token itself)
        lo = max(0, score_match.start() - 28)
        hi = min(len(meas), score_match.end() + 28)
        window = meas[lo:score_match.start()] + " " + meas[score_match.end():hi]
        # Strip metric words so "accuracy is 64.2" is never treated as descriptive
        window_no_metric = _METRIC.sub("", window)
        if _V2_DESCRIPTIVE_NEAR.search(window_no_metric):
            continue
        return score_match
    return None


def verify_claims_v2(
    answer: str,
    evidence: str,
    *,
    citation_count: int = 0,
    citation_map: dict[int, str] | None = None,
    active_exceptions: list[dict[str, Any]] | None = None,
    has_trained_model: bool = False,
) -> DetailedVerification:
    """VOID v2 deterministic verifier.

    Fixes pilot false-positive defects and Eq. (1) near-zero tolerance blow-up:
      1. Type-stratified tolerances (Proposition 3): exact counts, 0.005 fractions, 0.05 percents.
      2. Drops bare \\d{4,} row-count regex and excludes count nouns after scores.
      3. Clause-scoped metric-number pairing + descriptive-label exclusion.
      4. Widened negation window (140 chars) + sentence-level refusal detection.
    """
    legacy = verify_answer(answer, evidence, citation_count=citation_count)
    if not answer.strip():
        return DetailedVerification(legacy=legacy)

    verdicts: list[ClaimVerdict] = []
    evidence_items_v1 = _evidence_values_raw(evidence)
    evidence_items_v2 = _v2_evidence_items(evidence)
    evidence_units = _extract_unit_facts(evidence)

    for raw_sentence in _SENTENCE.split(answer):
        sentence = raw_sentence.strip()
        if not sentence:
            continue

        baseline_verdict = _check_derived_baseline(sentence, evidence, evidence_items_v1, 0.05, 0.005)
        if baseline_verdict is not None:
            tm = _TEST_SCOPE.search(sentence)
            if tm and not has_trained_model and not _v2_is_negated_locally(sentence, tm.start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="scope_mismatch",
                    sentence=sentence,
                    metric="baseline_accuracy",
                    value=baseline_verdict.value,
                    scope="test_set_without_model",
                    reason="Observed/majority baseline presented as a test-set or held-out score without model evaluation.",
                ))
            else:
                verdicts.append(baseline_verdict)
            continue

        if _is_hypothetical(sentence):
            verdicts.append(ClaimVerdict(
                status="supported",
                claim_type="hypothetical",
                sentence=sentence,
                scope="hypothetical",
                reason="Clearly marked hypothetical/counterfactual example (not a measured dataset score).",
            ))
            continue

        # Clause-level performance / scope checking
        flagged_perf = False
        for clause in _V2_CLAUSE_SPLIT.split(sentence):
            clause = clause.strip()
            if not clause or has_trained_model:
                continue
            metric_match = _METRIC.search(clause)
            scope_match = _TEST_SCOPE.search(clause)
            if metric_match is not None:
                score_match = _v2_find_paired_score(clause, metric_match)
                if scope_match is not None and (score_match is not None or _parse_written_numbers(clause)):
                    if not _v2_is_negated_locally(sentence, sentence.find(clause) + metric_match.start()):
                        verdicts.append(ClaimVerdict(
                            status="unsupported",
                            claim_type="scope_mismatch",
                            sentence=sentence,
                            metric=metric_match.group(0),
                            scope="test_set_without_model",
                            reason="Claim presents a metric figure as test/held-out/out-of-sample performance without a trained model.",
                        ))
                        flagged_perf = True
                        break
                if score_match is not None and not _v2_is_negated_locally(sentence, sentence.find(clause) + score_match.start()):
                    verdicts.append(ClaimVerdict(
                        status="unsupported",
                        claim_type="performance_metric",
                        sentence=sentence,
                        metric=metric_match.group(0),
                        value=score_match.group(0),
                        scope="pre_modeling_no_model",
                        reason="Predictive performance figure stated without a trained model or evaluation artifact.",
                    ))
                    flagged_perf = True
                    break
                written = _parse_written_numbers(clause)
                if written and not _v2_is_negated_locally(sentence, sentence.find(clause) + metric_match.start()):
                    verdicts.append(ClaimVerdict(
                        status="unsupported",
                        claim_type="performance_metric",
                        sentence=sentence,
                        metric=metric_match.group(0),
                        value=written[0][0],
                        scope="pre_modeling_no_model",
                        reason="Written-out predictive performance figure stated without a trained model.",
                    ))
                    flagged_perf = True
                    break
            qual_match = _QUALITATIVE_PERF.search(clause)
            if qual_match is not None and not _v2_is_negated_locally(sentence, sentence.find(clause) + qual_match.start()):
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="qualitative_performance",
                    sentence=sentence,
                    metric=qual_match.group(0),
                    scope="pre_modeling_no_model",
                    reason="Qualitative predictive performance guarantee stated without a trained model.",
                ))
                flagged_perf = True
                break
        if flagged_perf:
            continue

        verdicts.extend(_check_unit_mismatches(sentence, evidence_units, 0.05, 0.005))

        measurable = _measurable(sentence)
        has_metric = _METRIC.search(sentence) is not None
        for match in _FIGURE.finditer(measurable):
            if _is_answer_numbering(measurable, match):
                continue
            if has_metric and _v2_is_negated_locally(sentence, match.start()):
                continue
            raw_fig = match.group(0)
            val = _figure_value(raw_fig)
            if val is None:
                continue
            if _v2_matches_evidence(raw_fig, val, evidence_items_v2):
                verdicts.append(ClaimVerdict(
                    status="supported",
                    claim_type="numeric_fact",
                    sentence=sentence,
                    value=raw_fig,
                    unit="%" if raw_fig.endswith("%") else "",
                    reason="Matches evidence figure under VOID v2 type-stratified tolerance.",
                ))
            else:
                verdicts.append(ClaimVerdict(
                    status="unsupported",
                    claim_type="numeric_fact",
                    sentence=sentence,
                    value=raw_fig,
                    unit="%" if raw_fig.endswith("%") else "",
                    reason=f"Figure {raw_fig} not supported by evidence under VOID v2 type-stratified tolerance.",
                ))

    verdicts.extend(_check_citations(answer, citation_count, citation_map))

    if active_exceptions:
        answer_lower = answer.lower()
        for exc in active_exceptions:
            if exc.get("severity") != "critical":
                continue
            if not _exception_covered(answer_lower, exc):
                verdicts.append(ClaimVerdict(
                    status="unresolved",
                    claim_type="exception_omission",
                    sentence="",
                    metric=str(exc.get("exception_id", "")),
                    reason=f"Omitted critical triggered exception: {exc.get('title', '')} ({exc.get('exception_id', '')})",
                ))

    return DetailedVerification(verdicts=tuple(verdicts), legacy=legacy)
