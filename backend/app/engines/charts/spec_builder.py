from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field

from app.core.exceptions import ChartBuildError

from .fields import FieldIndex, looks_like_year, normalise, singular, split_values
from .schemas import (
    Aggregate,
    ChartField,
    ChartFilter,
    ChartKind,
    ChartSpec,
    ColumnInfo,
    FilterOp,
    SortMode,
)

WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15,
    "twenty": 20, "thirty": 30, "fifty": 50, "hundred": 100,
}

CHART_WORDS = (
    "chart", "graph", "plot", "visual", "visualise", "visualize", "diagram",
    "histogram", "dashboard", "draw",
)

# Spelled the way `normalise` leaves them, so "what's a" is written "what s a".
CONCEPT_STARTS = (
    "what is", "what are", "what s a", "how do", "how does", "how can",
    "why ", "explain", "define", "difference between", "should i", "can you tell me",
    "tell me about", "help me understand",
)

# "what are the total sales by region" opens like a concept question but names a
# measure and a grouping, so it is really a request for the picture.
ASKS_ABOUT_THE_DATA = ("what is", "what are", "what s a")

GROUPING_WORDS = re.compile(r"\b(by|per|over time|vs|versus|against|trend|each|every)\b")
MEASURE_WORDS = re.compile(
    r"\b(total|sum|average|mean|count|number of|how many|highest|lowest|largest|"
    r"smallest|biggest|maximum|minimum|most|least)\b"
)
REQUEST_VERBS = re.compile(r"\b(show|give|make|build|create|generate|display)\b")

# Words that only make sense if the reader is talking about a chart that is
# already on screen, so an unrelated question is left alone.
EDIT_WORDS = re.compile(
    r"\b(exclude|excluding|include|including|remove|drop|hide|hidden|filter|filtered|"
    r"sort|sorted|order|limit|change|switch|swap|instead|only|undo|clear|reset|show|"
    r"split|group|grouped|colour|color|stack|stacked|top|bottom|highest|lowest|"
    r"average|total|count|sum|trend|everything|make it|turn it|"
    r"(?:put|bring|add|give)\s+[a-z0-9']+\s+back)\b"
)

# Checked in this order: the first kind with a hit wins, so "sales by month over
# time" resolves to a line chart rather than a bar chart.
KIND_HINTS: list[tuple[ChartKind, tuple[str, ...]]] = [
    (ChartKind.SCATTER, ("scatter", "relationship between", "correlation", " versus ", " vs ", " vs.", "against each other")),
    (ChartKind.PIE, ("pie", "share of", "proportion", "percentage of", "split of", "composition of", "donut", "doughnut")),
    (ChartKind.AREA, ("area chart", "stacked area", "cumulative")),
    (ChartKind.LINE, ("line", "over time", "trend", "timeline", "time series", "monthly", "by month", "per month", "each month", "yearly", "by year", "per year", "each year", "over the years", "across years", "growth", "day by day", "week by week")),
    (ChartKind.TABLE, ("table", "list all", "list the", "raw data", "show the data", "in rows")),
    (ChartKind.BAR, ("bar", "compare", "comparison", "breakdown", "count", "how many", "total", "highest", "lowest", "top ", "bottom ", " by ", " per ", "each ", "every ", "column chart")),
]

AGGREGATE_HINTS: list[tuple[Aggregate, tuple[str, ...]]] = [
    (Aggregate.COUNT, ("how many", "count", "number of", "how often", "frequency", "most common", "most frequent")),
    (Aggregate.MEAN, ("average", "mean", "avg", "typical")),
    (Aggregate.MAX, ("highest", "maximum", "largest", "biggest", "best", "most", "peak", "top")),
    (Aggregate.MIN, ("lowest", "minimum", "smallest", "least", "worst", "bottom", "cheapest")),
    (Aggregate.SUM, ("total", "sum", "overall", "combined", "altogether", "grand total")),
]

# "top 5" is a limit, not a maximum, so ranking words must not become aggregates.
RANKING_ONLY = (Aggregate.MAX, Aggregate.MIN)

# Prepositions that double as ordinary English ("over time") are only treated as
# comparisons when what follows is a number or a value that really exists.
AMBIGUOUS_COMPARISONS = {"over", "above", "under", "below", "after", "since", "before", "until", "up to"}
NOT_VALUES = {
    "time", "the", "a", "an", "all", "it", "that", "this", "these", "those", "years",
    "year", "months", "month", "days", "day", "again", "now", "then", "here", "there",
    "anything", "something", "nothing", "them", "they", "you", "me", "us", "and", "or",
}

EXCLUDE_VERBS = (
    "exclude", "remove", "drop", "without", "skip", "ignore", "leave out",
    "filter out", "get rid of", "take out", "omit", "hide",
)
INCLUDE_VERBS = (
    "only show", "show only", "only include", "include only", "only keep",
    "keep only", "only use", "use only", "only look at", "limit to", "limited to",
    "restricted to", "filter to", "just show", "just the", "only the",
)

NOISE_WORDS = re.compile(
    r"\b(?:readings?|rows?|points?|data\s?points?|datapoints?|data|entries|values?|"
    r"bars?|records?|samples?|items?|observations?|figures?|numbers?|the chart|"
    r"the graph|from the chart|in the chart|on the chart|from the graph|please|"
    r"kindly|can you|could you|i want to|i would like to)\b",
    re.IGNORECASE,
)

YEAR_RANGE = re.compile(r"\b((?:19|20)\d{2})\s*(?:-|–|—|to|through|till|until)\s*((?:19|20)\d{2})\b")
NUMBER_RANGE = re.compile(r"\bbetween\s+(-?[\d.,]+)\s+and\s+(-?[\d.,]+)\b", re.IGNORECASE)
TOP_N = re.compile(r"\b(?:top|highest|largest|best|biggest|most)\s+(\d+|[a-z]+)\b", re.IGNORECASE)
BOTTOM_N = re.compile(r"\b(?:bottom|lowest|smallest|worst|least)\s+(\d+|[a-z]+)\b", re.IGNORECASE)
N_HIGHEST = re.compile(r"\b(\d+|[a-z]+)\s+(?:highest|largest|biggest|best|top)\b", re.IGNORECASE)
N_LOWEST = re.compile(r"\b(\d+|[a-z]+)\s+(?:lowest|smallest|worst|bottom)\b", re.IGNORECASE)
SPLIT_BY = re.compile(r"\b(?:split|group(?:ed)?|broken|break|segment(?:ed)?|colou?red|colou?r)\s+(?:by|on|per)\s+([^.?]{1,40})", re.IGNORECASE)

COMPARISONS: list[tuple[FilterOp, tuple[str, ...]]] = [
    (FilterOp.GTE, ("at least", "no less than", "minimum of", ">=", "greater than or equal", "more than or equal")),
    (FilterOp.LTE, ("at most", "no more than", "maximum of", "<=", "less than or equal", "lower than or equal", "up to")),
    (FilterOp.GT, ("greater than", "more than", "higher than", "above", "over", "after", "since", "later than", ">")),
    (FilterOp.LT, ("less than", "lower than", "below", "under", "fewer than", "before", "earlier than", "until", "<")),
]

DROP_ALL = ("clear all filters", "remove all filters", "reset the filters", "no filters",
            "show everything", "show all of it", "undo all", "start over", "clear the filters")

# Each pattern captures what the user wants back on the chart, so both "put North
# back" and "stop hiding 2024" say what they mean.
DROP_PATTERNS = (
    r"\b(?:put|bring|add|give|show)\s+([^.?]{1,60}?)\s+back\b",
    r"\b(?:put|bring|add)\s+back\s+([^.?]{1,60})",
    r"\b(?:include|show|use|add)\s+([^.?]{1,60}?)\s+again\b",
    r"\bstop\s+(?:excluding|hiding|filtering|removing)\s+([^.?]{1,60})",
    r"\b(?:remove|drop|clear|cancel|undo|reverse)\s+(?:the\s+|that\s+|my\s+)?filters?\b\s*(?:on|for|about|of)?\s*([^.?]{1,60})",
    r"\b(?:undo|reverse|cancel)\s+(?:the\s+)?([^.?]{1,60})",
)

# "only show East and West in the sales chart": the trailing clause names the
# chart, not another value, so it is cut before the values are read.
TRAILING_CLAUSE = re.compile(
    r"\s+(?:in|from|on|for|into|inside|out of)\s+(?:the|this|that|my|our|your|a|an)\b.*$",
    re.IGNORECASE,
)

ABOUT_FILTERS = re.compile(r"\bfilters?\b|\bfiltering\b|\bfiltered\b", re.IGNORECASE)


@dataclass
class ParsedRequest:
    """Everything one sentence told us, before any defaults are applied."""

    wants_chart: bool = False
    kind: ChartKind | None = None
    x: ColumnInfo | None = None
    y: ColumnInfo | None = None
    series: ColumnInfo | None = None
    aggregate: Aggregate | None = None
    limit: int | None = None
    sort: SortMode | None = None
    filters: list[ChartFilter] = dataclass_field(default_factory=list)
    drop_all_filters: bool = False
    drop_values: list[str] = dataclass_field(default_factory=list)
    unresolved: list[str] = dataclass_field(default_factory=list)
    is_edit: bool = False


def wants_a_chart(text: str) -> bool:
    """True when the sentence asks for a picture rather than an explanation."""
    lowered = normalise(text)
    if not lowered:
        return False
    names_a_measure = bool(MEASURE_WORDS.search(lowered))
    groups_it = bool(GROUPING_WORDS.search(lowered))
    if lowered.startswith(CONCEPT_STARTS):
        return lowered.startswith(ASKS_ABOUT_THE_DATA) and names_a_measure and groups_it
    if any(word in lowered for word in CHART_WORDS):
        return True
    if re.search(r"\b(plot|graph|chart|visuali[sz]e|draw)\b", lowered):
        return True
    # "total sales by region" carries no verb at all and still asks for a picture.
    if names_a_measure and groups_it:
        return True
    return bool(REQUEST_VERBS.search(lowered) and (groups_it or names_a_measure))


def looks_like_a_chart_edit(text: str) -> bool:
    """True when a follow-up sentence is about the chart already on screen.

    Without this, "what is overfitting?" asked under an open chart would come
    back with the chart redrawn and a note that nothing changed.
    """
    lowered = normalise(text)
    if not lowered:
        return False
    if lowered.startswith(CONCEPT_STARTS) and not lowered.startswith(ASKS_ABOUT_THE_DATA):
        return False
    return bool(EDIT_WORDS.search(lowered))


def detect_kind(text: str) -> ChartKind | None:
    haystack = f" {normalise(text)} "
    for kind, hints in KIND_HINTS:
        if any(hint in haystack for hint in hints):
            return kind
    return None


def detect_aggregate(text: str, has_limit: bool = False) -> Aggregate | None:
    haystack = f" {normalise(text)} "
    for aggregate, hints in AGGREGATE_HINTS:
        if has_limit and aggregate in RANKING_ONLY:
            continue
        if any(hint in haystack for hint in hints):
            return aggregate
    return None


def _number(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    return WORD_NUMBERS.get(token)


def detect_limit(text: str) -> tuple[int | None, SortMode | None]:
    lowered = text.lower()
    for pattern, sort in ((TOP_N, "value_desc"), (N_HIGHEST, "value_desc")):
        match = pattern.search(lowered)
        if match:
            count = _number(match.group(1))
            if count:
                return count, sort
    for pattern, sort in ((BOTTOM_N, "value_asc"), (N_LOWEST, "value_asc")):
        match = pattern.search(lowered)
        if match:
            count = _number(match.group(1))
            if count:
                return count, sort
    if re.search(r"\b(highest|largest|most|best)\b", lowered):
        return None, "value_desc"
    if re.search(r"\b(lowest|smallest|least|worst)\b", lowered):
        return None, "value_asc"
    return None, None


def _clean_body(body: str) -> str:
    cleaned = TRAILING_CLAUSE.sub(" ", body)
    cleaned = NOISE_WORDS.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:!?")
    return cleaned


def _tokens_of(body: str) -> list[str]:
    tokens: list[str] = []
    for part in split_values(body):
        part = part.strip()
        part = re.sub(r"^(?:the|any|all|both|each|of|for|me|us)\s+", "", part, flags=re.IGNORECASE)
        part = re.sub(r"\s+(?:only|again|back|too|as well)$", "", part, flags=re.IGNORECASE)
        part = part.strip(" ,.")
        if part:
            tokens.append(part)
    return tokens


def _pick_field(
    body: str,
    tokens: list[str],
    index: FieldIndex,
    preferred: list[ColumnInfo | None],
    year_range: tuple[str, str] | None,
) -> ColumnInfo | None:
    """Attach a filter to the column its values actually live in."""
    named = index.mentioned(body)
    if len(named) == 1:
        return named[0]

    ordered = [column for column in preferred if column] + [
        column for column in (index.temporal + index.categorical + index.numeric)
        if column not in preferred
    ]

    if year_range:
        low, high = year_range
        for column in ordered:
            if column.semantic_type == "datetime":
                return column
        for column in ordered:
            years = {value for value in column.values if looks_like_year(value)}
            if years and any(low <= year <= high for year in years):
                return column
        for column in ordered:
            if index.owners_of(low) or index.owners_of(high):
                owners = index.owners_of(low) + index.owners_of(high)
                return owners[0]
        return None

    for token in tokens:
        owners = index.owners_of(token)
        if not owners:
            continue
        for column in ordered:
            if column in owners:
                return column
        return owners[0]

    if tokens and all(looks_like_year(token) for token in tokens):
        # "exclude 2024" names a year, which lives in a date column as full dates.
        for column in ordered:
            if column.semantic_type == "datetime":
                return column
        for column in ordered:
            if any(looks_like_year(value) for value in column.values):
                return column

    if len(named) > 1:
        return named[0]
    return None


def _resolved_values(column: ColumnInfo, tokens: list[str]) -> tuple[list[str], list[str]]:
    """Snap user words onto the values that really exist in the column.

    Words that match nothing are only kept when they could still be a value; a
    long unmatched phrase is a clause we misread, so it comes back as unresolved
    and the reader is told instead of getting a filter that hides nothing.
    """
    known = {normalise(value): value for value in column.values}
    values: list[str] = []
    leftovers: list[str] = []
    for token in tokens:
        needle = normalise(token)
        hit = known.get(needle)
        if hit is None:
            hit = known.get(singular(needle))
        if hit is not None:
            values.append(hit)
        elif not column.values or len(token.split()) <= 2:
            values.append(token)
        else:
            leftovers.append(token)
    return values, leftovers


def _year_bounds(year_range: tuple[str, str], column: ColumnInfo) -> tuple[str, str]:
    low, high = sorted(year_range)
    if column.semantic_type == "datetime":
        return f"{low}-01-01", f"{high}-12-31"
    return low, high


def _describe(op: FilterOp, values: list[str], lower: str | None, upper: str | None) -> str:
    shown = ", ".join(values) if values else ""
    if op is FilterOp.NOT_IN:
        return f"Excludes {shown}"
    if op is FilterOp.IN:
        return f"Only {shown}"
    if op is FilterOp.GT:
        return f"Above {lower}"
    if op is FilterOp.GTE:
        return f"{lower} or more"
    if op is FilterOp.LT:
        return f"Below {lower}"
    if op is FilterOp.LTE:
        return f"Up to {lower}"
    if op is FilterOp.BETWEEN:
        return f"Between {lower} and {upper}"
    return f"Excludes {lower} to {upper}"


def _make_filter(
    column: ColumnInfo,
    op: FilterOp,
    values: list[str],
    lower: str | None,
    upper: str | None,
    origin: str = "chat",
) -> ChartFilter:
    field = ChartField(
        name=column.name,
        column=column.reference,
        table=column.table,
        semantic_type=column.semantic_type,
    )
    return ChartFilter(
        field=field,
        op=op,
        values=values,
        lower=lower,
        upper=upper,
        label=f"{column.name}: {_describe(op, values, lower, upper)}",
        origin=origin,  # type: ignore[arg-type]
    )


def _comparison_filters(text: str, index: FieldIndex, preferred: list[ColumnInfo | None]) -> list[ChartFilter]:
    lowered = text.lower()
    found: list[ChartFilter] = []

    between = NUMBER_RANGE.search(lowered)
    if between:
        column = _pick_field(lowered[between.start():between.end()], [], index, preferred, None)
        column = column or _numeric_for(index, preferred)
        if column:
            found.append(_make_filter(column, FilterOp.BETWEEN, [], between.group(1), between.group(2)))

    for op, phrases in COMPARISONS:
        for phrase in phrases:
            match = re.search(rf"\b{re.escape(phrase)}\s+([^.?,]{{1,30}})", lowered)
            if not match:
                continue
            body = _clean_body(match.group(1))
            value = body.split(" ")[0] if body else ""
            if not value or value in NOT_VALUES:
                continue
            known_value = bool(index.owners_of(value))
            if phrase in AMBIGUOUS_COMPARISONS and not _is_number(value) and not known_value:
                # "over time" is English, not a comparison.
                continue
            column = _pick_field(body, [value], index, preferred, None)
            if column is None:
                column = _numeric_for(index, preferred) if _is_number(value) else None
            if column is None:
                continue
            found.append(_make_filter(column, op, [], value, None))
            break
    return found


def _is_number(value: str) -> bool:
    try:
        float(value.replace(",", ""))
    except ValueError:
        return False
    return True


def _numeric_for(index: FieldIndex, preferred: list[ColumnInfo | None]) -> ColumnInfo | None:
    for column in preferred:
        if column and column.semantic_type == "numerical":
            return column
    return index.numeric[0] if index.numeric else None


def _filter_from_phrase(
    body: str,
    index: FieldIndex,
    preferred: list[ColumnInfo | None],
    include: bool,
) -> tuple[ChartFilter | None, list[str]]:
    """One exclude/include phrase becomes one filter, or words we could not place."""
    year_range = _year_range(body)
    tokens = [] if year_range else _tokens_of(body)
    if not year_range and not tokens:
        return None, []

    column = _pick_field(body, tokens, index, preferred, year_range)
    if column is None:
        return None, tokens

    if year_range:
        low, high = _year_bounds(year_range, column)
    else:
        years = [token for token in tokens if looks_like_year(token)]
        if years and len(years) == len(tokens) and column.semantic_type == "datetime":
            # "exclude 2024" is a whole year, not a value called 2024.
            low, high = _year_bounds((min(years), max(years)), column)
        else:
            values, leftovers = _resolved_values(column, tokens)
            if not values:
                return None, leftovers or tokens
            op = FilterOp.IN if include else FilterOp.NOT_IN
            return _make_filter(column, op, values, None, None), []

    op = FilterOp.BETWEEN if include else FilterOp.NOT_BETWEEN
    return _make_filter(column, op, [], low, high), []


def _verb_filters(
    text: str, index: FieldIndex, preferred: list[ColumnInfo | None]
) -> tuple[list[ChartFilter], list[str], list[str]]:
    """Exclude/include phrases, plus the values the user asked to bring back."""
    filters: list[ChartFilter] = []
    bring_back: list[str] = []
    unresolved: list[str] = []

    for verb in INCLUDE_VERBS:
        match = re.search(rf"\b{re.escape(verb)}\s+([^.?]{{1,80}})", text, re.IGNORECASE)
        if not match:
            continue
        body = _clean_body(match.group(1))
        if not body or ABOUT_FILTERS.search(body):
            continue
        chart_filter, leftovers = _filter_from_phrase(body, index, preferred, include=True)
        if chart_filter:
            filters.append(chart_filter)
            break
        unresolved.extend(leftovers)

    for verb in EXCLUDE_VERBS:
        for match in re.finditer(rf"\b{re.escape(verb)}\s+([^.?]{{1,80}})", text, re.IGNORECASE):
            body = _clean_body(match.group(1))
            if not body or ABOUT_FILTERS.search(body):
                continue
            chart_filter, leftovers = _filter_from_phrase(body, index, preferred, include=False)
            if chart_filter:
                filters.append(chart_filter)
            else:
                unresolved.extend(leftovers)

    for pattern in DROP_PATTERNS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            body = _clean_body(match.group(1))
            if not body:
                continue
            year_range = _year_range(body)
            if year_range:
                low, high = year_range
                bring_back.extend(str(year) for year in range(int(low), int(high) + 1))
                continue
            for token in _tokens_of(body):
                if normalise(token) not in {normalise(value) for value in bring_back}:
                    bring_back.append(token)
            column = index.find(body)
            if column and normalise(column.name) not in {normalise(v) for v in bring_back}:
                bring_back.append(column.name)

    return filters, bring_back, unresolved


def _year_range(body: str) -> tuple[str, str] | None:
    match = YEAR_RANGE.search(body)
    if not match:
        return None
    low, high = int(match.group(1)), int(match.group(2))
    if low > high:
        low, high = high, low
    return str(low), str(high)


def parse_request(text: str, index: FieldIndex, *, has_chart: bool = False) -> ParsedRequest:
    """Read one sentence against the columns that really exist."""
    parsed = ParsedRequest(wants_chart=wants_a_chart(text), is_edit=has_chart)
    lowered = text.lower()

    parsed.kind = detect_kind(text)
    parsed.limit, parsed.sort = detect_limit(text)
    parsed.aggregate = detect_aggregate(text, parsed.limit is not None)

    if any(phrase in lowered for phrase in DROP_ALL):
        parsed.drop_all_filters = True

    mentioned = index.mentioned(text)
    numeric = [column for column in mentioned if column.semantic_type == "numerical"]
    temporal = [column for column in mentioned if column.semantic_type == "datetime"]
    categorical = [column for column in mentioned if column.semantic_type in ("categorical", "boolean")]

    if parsed.kind is ChartKind.SCATTER and len(numeric) >= 2:
        parsed.x, parsed.y = numeric[0], numeric[1]
    elif numeric and (temporal or categorical):
        parsed.y = numeric[0]
        parsed.x = (temporal or categorical)[0]
    elif numeric:
        parsed.y = numeric[0]
    elif temporal or categorical:
        parsed.x = (temporal or categorical)[0]
        if numeric:
            parsed.y = numeric[0]
    if temporal and parsed.x is None:
        parsed.x = temporal[0]

    split = SPLIT_BY.search(lowered)
    if split:
        candidate = index.find(split.group(1))
        if candidate and candidate is not parsed.x:
            parsed.series = candidate

    preferred = [parsed.x, parsed.series, parsed.y]
    verb_filters, bring_back, unresolved = _verb_filters(text, index, preferred)
    parsed.filters.extend(verb_filters)
    parsed.filters.extend(_comparison_filters(text, index, preferred))
    parsed.drop_values = bring_back
    parsed.unresolved = unresolved
    return parsed


def _default_kind(x: ColumnInfo | None, y: ColumnInfo | None) -> ChartKind:
    if x and x.semantic_type == "datetime":
        return ChartKind.LINE
    if x and y and x.semantic_type == "numerical" and y.semantic_type == "numerical":
        return ChartKind.SCATTER
    if x and y is None:
        return ChartKind.BAR
    return ChartKind.BAR


def _default_aggregate(x: ColumnInfo | None, y: ColumnInfo | None, kind: ChartKind) -> Aggregate:
    if y is None:
        return Aggregate.COUNT
    if kind is ChartKind.SCATTER or (x and x.semantic_type == "numerical"):
        return Aggregate.NONE
    return Aggregate.SUM


def field_of(column: ColumnInfo) -> ChartField:
    return ChartField(
        name=column.name,
        column=column.reference,
        table=column.table,
        semantic_type=column.semantic_type,
    )


def scatter_axes(index: FieldIndex, keep_y: str | None) -> tuple[ChartField, ChartField] | None:
    """Two number columns for a scatter plot, or None when the data has no pair.

    A category on the horizontal axis would stack every mark on the same spot, so
    both axes are taken from the number columns and the measure already on screen
    is kept where it is.
    """
    numbers = [column for column in index.columns if column.semantic_type == "numerical"]
    if len(numbers) < 2:
        return None
    y_column = next((column for column in numbers if column.name == keep_y), numbers[1])
    x_column = next(column for column in numbers if column is not y_column)
    return field_of(x_column), field_of(y_column)


def _title(spec: ChartSpec) -> str:
    x_name = spec.x.name
    if spec.aggregate is Aggregate.COUNT:
        return f"Count of {spec.y.name if spec.y else 'records'} by {x_name}"
    if spec.y is None:
        return f"Records by {x_name}"
    if spec.aggregate is Aggregate.SUM:
        return f"Total {spec.y.name} by {x_name}"
    if spec.aggregate is Aggregate.MEAN:
        return f"Average {spec.y.name} by {x_name}"
    if spec.aggregate is Aggregate.MAX:
        return f"Highest {spec.y.name} by {x_name}"
    if spec.aggregate is Aggregate.MIN:
        return f"Lowest {spec.y.name} by {x_name}"
    if spec.kind is ChartKind.SCATTER:
        return f"{spec.y.name} against {x_name}"
    return f"{spec.y.name} by {x_name}"


def _relabel(spec: ChartSpec) -> None:
    """Drop the column prefix when the filter is already about the x axis."""
    for chart_filter in spec.filters:
        if chart_filter.field.name == spec.x.name and ": " in chart_filter.label:
            chart_filter.label = chart_filter.label.split(": ", 1)[1]


def _resolve_x(parsed: ParsedRequest, index: FieldIndex, kind: ChartKind | None) -> ColumnInfo | None:
    if parsed.x:
        return parsed.x
    if kind in (ChartKind.LINE, ChartKind.AREA) and index.temporal:
        return index.temporal[0]
    if index.groupable:
        return index.groupable[0]
    if index.temporal:
        return index.temporal[0]
    return index.columns[0] if index.columns else None


def _resolve_y(parsed: ParsedRequest, index: FieldIndex, x: ColumnInfo | None) -> ColumnInfo | None:
    if parsed.y and parsed.y is not x:
        return parsed.y
    for column in index.numeric:
        if column is not x:
            return column
    return None


def build_spec(parsed: ParsedRequest, index: FieldIndex) -> ChartSpec:
    """Turn a parse into a spec, filling in the obvious defaults."""
    if not index.columns:
        raise ChartBuildError(
            "This dataset has no readable columns yet, so there is nothing to plot. "
            "Upload a CSV or Excel file first."
        )

    kind = parsed.kind or _default_kind(parsed.x, parsed.y)
    x = _resolve_x(parsed, index, kind)
    if x is None:
        raise ChartBuildError("I could not find a column to plot on the horizontal axis.")
    y = _resolve_y(parsed, index, x)
    if kind in (ChartKind.LINE, ChartKind.AREA) and y is None:
        kind = ChartKind.BAR
    aggregate = parsed.aggregate or _default_aggregate(x, y, kind)
    if aggregate is Aggregate.COUNT:
        # Counting records per group has no measure column.
        y = None
    elif y is None:
        aggregate = Aggregate.COUNT

    sort: SortMode = parsed.sort or (
        "x" if kind in (ChartKind.LINE, ChartKind.AREA, ChartKind.TABLE)
        else "value_desc" if kind in (ChartKind.PIE, ChartKind.BAR)
        else "x"
    )

    spec = ChartSpec(
        kind=kind,
        x=field_of(x),
        y=field_of(y) if y else None,
        aggregate=aggregate,
        series=field_of(parsed.series) if parsed.series else None,
        filters=list(parsed.filters),
        sort=sort,
        limit=parsed.limit,
    )
    spec.title = _title(spec)
    _relabel(spec)
    return spec


def apply_edit(spec: ChartSpec, parsed: ParsedRequest, index: FieldIndex) -> tuple[ChartSpec, list[str]]:
    """Apply a follow-up sentence to the chart that is already on screen."""
    changes: list[str] = []
    updated = spec.model_copy(deep=True)

    if parsed.kind and parsed.kind is not spec.kind:
        if parsed.kind is ChartKind.SCATTER and updated.aggregate is not Aggregate.NONE:
            axes = scatter_axes(index, updated.y.name if updated.y else None)
            if axes is None:
                changes.append(
                    "A scatter chart needs two number columns and this data does not have a pair, "
                    "so the chart was left as it is."
                )
            else:
                updated.kind = ChartKind.SCATTER
                updated.x, updated.y = axes
                updated.aggregate = Aggregate.NONE
                changes.append(
                    f"Chart type changed to scatter, plotting {updated.y.name} against {updated.x.name}."
                )
        else:
            updated.kind = parsed.kind
            changes.append(f"Chart type changed to {parsed.kind.value}.")

    if parsed.x and parsed.x.name != updated.x.name:
        updated.x = field_of(parsed.x)
        changes.append(f"Horizontal axis changed to {parsed.x.name}.")
    if parsed.y and (updated.y is None or parsed.y.name != updated.y.name):
        updated.y = field_of(parsed.y)
        if updated.aggregate is Aggregate.COUNT:
            updated.aggregate = parsed.aggregate or Aggregate.SUM
        changes.append(f"Plotted {parsed.y.name} on the vertical axis.")
    if parsed.series and (spec.series is None or parsed.series.name != spec.series.name):
        updated.series = field_of(parsed.series)
        changes.append(f"Split into groups by {parsed.series.name}.")

    if parsed.aggregate and parsed.aggregate is not spec.aggregate and updated.y is not None:
        updated.aggregate = parsed.aggregate
        changes.append(f"Now showing the {parsed.aggregate.value} of {updated.y.name}.")

    if parsed.limit and parsed.limit != spec.limit:
        updated.limit = parsed.limit
        changes.append(f"Showing the {'top' if (parsed.sort or 'desc') == 'value_desc' else 'bottom'} {parsed.limit}.")
    if parsed.sort and parsed.sort != spec.sort:
        updated.sort = parsed.sort

    if parsed.drop_all_filters and spec.filters:
        count = len(spec.filters)
        updated.filters = []
        changes.append(f"Removed all {count} view filter{'s' if count != 1 else ''}.")
    elif parsed.drop_values and spec.filters:
        wanted = {normalise(value) for value in parsed.drop_values}
        kept: list[ChartFilter] = []
        dropped: list[ChartFilter] = []
        for chart_filter in spec.filters:
            if _hides_wanted(chart_filter, wanted):
                dropped.append(chart_filter)
            else:
                kept.append(chart_filter)
        if dropped:
            updated.filters = kept
            changes.append(f"Stopped hiding {_hidden_names(dropped, parsed.drop_values)}.")

    existing = {_filter_key(item) for item in updated.filters}
    added: list[ChartFilter] = []
    for chart_filter in parsed.filters:
        key = _filter_key(chart_filter)
        if key in existing:
            continue
        updated.filters.append(chart_filter)
        existing.add(key)
        added.append(chart_filter)

    updated.title = _title(updated)
    _relabel(updated)
    # Worded after relabelling so the sentence matches the chip on screen.
    for chart_filter in added:
        changes.append(chart_filter.label + ".")
    if not changes:
        changes.append("Nothing in that message changed the chart.")
    return updated, changes


def _filter_key(chart_filter: ChartFilter) -> tuple[str, str, str, str, str]:
    return (
        chart_filter.field.name,
        chart_filter.op.value,
        ",".join(sorted(chart_filter.values)),
        chart_filter.lower or "",
        chart_filter.upper or "",
    )


def _hides_wanted(chart_filter: ChartFilter, wanted: set[str]) -> bool:
    """True when this filter is hiding something the user asked to see again."""
    if {normalise(value) for value in chart_filter.values} & wanted:
        return True
    if {normalise(bound) for bound in (chart_filter.lower, chart_filter.upper) if bound} & wanted:
        return True
    if normalise(chart_filter.field.name) in wanted:
        # "remove the filter on Region" names the column rather than a value.
        return True
    years = {value for value in wanted if looks_like_year(value)}
    if years and chart_filter.lower and chart_filter.upper:
        return _range_covers_years(chart_filter, years)
    return False


def _hidden_names(dropped: list[ChartFilter], fallback: list[str]) -> str:
    """Name what came back, using the values the chart was actually hiding."""
    names: list[str] = []
    for chart_filter in dropped:
        if chart_filter.values:
            names.extend(chart_filter.values)
        elif chart_filter.lower and chart_filter.upper:
            names.append(f"{chart_filter.lower} to {chart_filter.upper}")
        else:
            names.append(chart_filter.field.name)
    unique = list(dict.fromkeys(names)) or list(fallback)
    return ", ".join(unique)


def _range_covers_years(chart_filter: ChartFilter, years: set[str]) -> bool:
    digits = re.findall(r"(?:19|20)\d{2}", f"{chart_filter.lower} {chart_filter.upper}")
    return bool(digits) and any(year in digits for year in years)


def filters_from_selection(
    spec: ChartSpec,
    points: list[tuple[str, str, str | None]],
    intent: str,
) -> ChartFilter | None:
    """Turn points marked on the chart into one non-destructive filter.

    ``points`` carries ``(id, raw x value, series)`` for each marked point.
    """
    if not points:
        return None
    op = FilterOp.IN if intent == "include" else FilterOp.NOT_IN
    values = sorted({raw for _, raw, _ in points if raw})
    if not values:
        return None
    field = spec.series if intent == "focus" and spec.series else spec.x
    shown = ", ".join(values[:4]) + ("…" if len(values) > 4 else "")
    label = f"Only {shown}" if op is FilterOp.IN else f"Excludes {shown}"
    return ChartFilter(
        field=field,
        op=op,
        values=values,
        label=label,
        origin="chart",
    )


def understanding_of(spec: ChartSpec, source_name: str) -> str:
    """Restate what DataMentor is about to draw, in one plain sentence."""
    parts = [f"A {spec.kind.value} chart"]
    if spec.aggregate is Aggregate.COUNT:
        parts.append(f"counting records by {spec.x.name}")
    elif spec.aggregate is Aggregate.NONE and spec.y:
        parts.append(f"with one mark per row, plotting {spec.y.name} against {spec.x.name}")
    elif spec.y:
        parts.append(f"of the {spec.aggregate.value} of {spec.y.name} by {spec.x.name}")
    else:
        parts.append(f"of {spec.x.name}")
    if spec.series:
        parts.append(f"split by {spec.series.name}")
    text = " ".join(parts)
    if spec.limit:
        text += f", limited to the {spec.limit} {'largest' if spec.sort == 'value_desc' else 'smallest'}"
    if spec.filters:
        text += ". Hidden from view: " + "; ".join(item.label for item in spec.filters)
    text += f". Source: {source_name}. Nothing in the source file is changed."
    return text
