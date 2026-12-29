from __future__ import annotations

import re

from app.core.exceptions import ChartBuildError

from .evaluator import MAX_POINTS
from .schemas import Aggregate, ChartField, ChartFilter, ChartPoint, ChartSpec, FilterOp

_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")

MEASURE_ALIAS = {
    Aggregate.SUM: "Total {column}",
    Aggregate.MEAN: "Average {column}",
    Aggregate.MIN: "Minimum {column}",
    Aggregate.MAX: "Maximum {column}",
    Aggregate.COUNT: "Row count",
    Aggregate.NONE: "{column}",
}


def table_ref(field: ChartField) -> str:
    """`'Table'`, escaped for DAX."""
    if field.table:
        escaped = field.table.replace("'", "''")
        return escaped if escaped.startswith("'") else f"'{escaped}'"
    if field.column.startswith("'") and "[" in field.column:
        return field.column.split("[", 1)[0]
    raise ChartBuildError(
        f"I could not tell which table '{field.column}' belongs to in this Power BI dataset."
    )


def qualified(field: ChartField) -> str:
    """`'Table'[Column]`, with the table name escaped for DAX."""
    if field.column.startswith("'") and "[" in field.column:
        return field.column
    if "[" in field.column or "]" in field.column:
        raise ChartBuildError(
            f"The column '{field.column}' has a name Power BI cannot put in a query. "
            "Rename it in the dataset and try again."
        )
    return f"{table_ref(field)}[{field.column}]"


def _literal(field: ChartField, value: str) -> str:
    """Render one filter value the way DAX expects it."""
    text = str(value).strip()
    if field.semantic_type == "datetime":
        date = _DATE.match(text)
        if date:
            year, month, day = date.groups()
            return f"DATE({int(year)}, {int(month)}, {int(day)})"
    if field.semantic_type == "numerical":
        cleaned = text.replace(",", "")
        try:
            float(cleaned)
            return cleaned
        except ValueError:
            # A number that will not parse is a label, so it is quoted like one.
            pass
    return '"' + text.replace('"', '""') + '"'


def _condition(chart_filter: ChartFilter) -> str:
    column = qualified(chart_filter.field)
    op = chart_filter.op
    if op in (FilterOp.IN, FilterOp.NOT_IN):
        values = ", ".join(_literal(chart_filter.field, value) for value in chart_filter.values)
        if not values:
            raise ChartBuildError(f"The filter '{chart_filter.label}' has no values to use.")
        test = f"{column} IN {{{values}}}"
        return f"NOT({test})" if op is FilterOp.NOT_IN else test
    if op in (FilterOp.GT, FilterOp.GTE, FilterOp.LT, FilterOp.LTE):
        symbol = {FilterOp.GT: ">", FilterOp.GTE: ">=", FilterOp.LT: "<", FilterOp.LTE: "<="}[op]
        return f"{column} {symbol} {_literal(chart_filter.field, chart_filter.lower or '')}"
    low = _literal(chart_filter.field, chart_filter.lower or "")
    high = _literal(chart_filter.field, chart_filter.upper or "")
    inside = f"{column} >= {low} && {column} <= {high}"
    return inside if op is FilterOp.BETWEEN else f"NOT({inside})"


def measure_alias(spec: ChartSpec) -> str:
    if spec.y is None:
        return MEASURE_ALIAS[Aggregate.COUNT].format(column="")
    return MEASURE_ALIAS[spec.aggregate].format(column=spec.y.name)


def _measure_expression(spec: ChartSpec) -> str:
    if spec.aggregate is Aggregate.COUNT or spec.y is None:
        return f"COUNTROWS({table_ref(spec.series or spec.x)})"
    function = {
        Aggregate.SUM: "SUM",
        Aggregate.MEAN: "AVERAGE",
        Aggregate.MIN: "MIN",
        Aggregate.MAX: "MAX",
    }.get(spec.aggregate)
    if function is None:
        return qualified(spec.y)
    return f"{function}({qualified(spec.y)})"


def build_dax(spec: ChartSpec) -> str:
    """The query Power BI needs for this chart, readable enough to show the user."""
    alias = measure_alias(spec)
    grouping = [qualified(spec.x)]
    if spec.series:
        grouping.append(qualified(spec.series))
    if spec.y is not None and spec.aggregate is Aggregate.NONE:
        # A scatter plot reads two columns as they are, so both must be returned.
        grouping.append(qualified(spec.y))

    parts = list(grouping)
    for chart_filter in spec.filters:
        # SUMMARIZECOLUMNS only accepts a table as a filter argument, so the
        # condition is wrapped in FILTER over the rows of its own table.
        parts.append(
            f"FILTER(ALL({table_ref(chart_filter.field)}), {_condition(chart_filter)})"
        )

    in_output = spec.y is None or spec.aggregate is not Aggregate.NONE
    if in_output:
        safe_alias = alias.replace('"', '""')
        parts.append(f'"{safe_alias}", {_measure_expression(spec)}')

    indent = "\n    "
    summarise = "SUMMARIZECOLUMNS(" + indent + f",\n    ".join(parts) + "\n)"

    # Ranking sorts order by the measure; everything else orders by the axis, and
    # a scatter query has no measure to order by at all.
    ranks_by_value = spec.sort in ("value_desc", "value_asc") and in_output
    order_column = f"[{alias}]" if ranks_by_value else grouping[0]
    # Ordering by the axis runs forwards in time; only a ranking runs backwards.
    descending = 1 if spec.sort in ("value_desc", "none") else 0

    if spec.limit:
        body = f"TOPN({spec.limit},\n{summarise},\n{order_column}, {descending})"
        return f"EVALUATE\n{body}"

    if ranks_by_value:
        # Keeping the payload bounded means the chart still draws quickly.
        return f"EVALUATE\nTOPN({MAX_POINTS},\n{summarise},\n{order_column}, {descending})"

    return f"EVALUATE\n{summarise}\nORDER BY {order_column}"


def _pick(row: dict, candidates: list[str]) -> object | None:
    for candidate in candidates:
        if candidate in row:
            return row[candidate]
    lowered = {str(key).lower(): value for key, value in row.items()}
    for candidate in candidates:
        if candidate.lower() in lowered:
            return lowered[candidate.lower()]
    for candidate in candidates:
        bare = candidate.split("[")[-1].rstrip("]").strip("'\"").lower()
        for key, value in row.items():
            text = str(key).lower()
            if text.endswith(f"[{bare}]") or text == bare:
                return value
    return None


def _candidates(field: ChartField) -> list[str]:
    name = field.column
    bare = name.split("[")[-1].rstrip("]")
    table = (field.table or "").strip("'")
    candidates = [name, f"'{table}'[{bare}]", f"{table}[{bare}]", f"[{bare}]", bare, field.name]
    seen: list[str] = []
    for candidate in candidates:
        if candidate and candidate not in seen:
            seen.append(candidate)
    return seen


def rows_to_points(spec: ChartSpec, rows: list[dict]) -> list[ChartPoint]:
    """Map executeQuery rows back onto chart points, whatever keys Power BI used."""
    x_candidates = _candidates(spec.x)
    series_candidates = _candidates(spec.series) if spec.series else []
    alias = measure_alias(spec)
    value_candidates = (
        [alias, f"[{alias}]", spec.y.column, f"[{spec.y.column.split('[')[-1].rstrip(']')}"]
        if spec.y
        else [alias, f"[{alias}]"]
    )
    if spec.y:
        value_candidates.append(spec.y.name)

    points: list[ChartPoint] = []
    for row in rows:
        raw_x = _pick(row, x_candidates)
        if raw_x is None:
            continue
        raw_series = _pick(row, series_candidates) if series_candidates else None
        raw_value = _pick(row, value_candidates)
        try:
            value = None if raw_value is None else round(float(raw_value), 4)
        except (TypeError, ValueError):
            value = None

        x_text = str(raw_x)
        if spec.x.semantic_type == "datetime":
            # Power BI answers "2024-06-01T00:00:00"; the reader should see the day.
            day = _DATE.match(x_text)
            key = day.group(0) if day else x_text.strip()
            x_display: str | float = key
        else:
            key = x_text.lower().strip()
            x_display = x_text
            if spec.x.semantic_type == "numerical":
                try:
                    x_display = float(x_text)
                except ValueError:
                    pass

        series_label = str(raw_series) if raw_series not in (None, "") else None
        points.append(
            ChartPoint(
                id=f"{(series_label or '').lower()}|{key}" if series_label else key,
                x=x_display,
                y=value,
                series=series_label,
                label=f"{x_display}" + (f" ({series_label})" if series_label else ""),
                x_raw=key,
            )
        )
    return points
