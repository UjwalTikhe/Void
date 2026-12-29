from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field

import numpy as np
import pandas as pd

from app.core.exceptions import ChartBuildError

from .fields import normalise
from .schemas import Aggregate, ChartFilter, ChartPoint, ChartSpec, FilterOp

MAX_POINTS = 500

_PANDAS_AGG = {
    Aggregate.SUM: "sum",
    Aggregate.MEAN: "mean",
    Aggregate.MIN: "min",
    Aggregate.MAX: "max",
}


@dataclass
class EvaluatedChart:
    points: list[ChartPoint] = dataclass_field(default_factory=list)
    series_names: list[str] = dataclass_field(default_factory=list)
    row_count: int = 0
    group_count: int = 0
    truncated: bool = False
    warning: str | None = None


def _format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{round(value, 6):g}"


def canonical_keys(series: pd.Series, semantic_type: str) -> pd.Series:
    """Stable string keys used for grouping and for matching a marked point."""
    if semantic_type == "datetime":
        parsed = pd.to_datetime(series, errors="coerce")
        return parsed.dt.strftime("%Y-%m-%d").fillna("")
    if semantic_type == "numerical":
        numeric = pd.to_numeric(series, errors="coerce")
        return numeric.map(lambda v: "" if pd.isna(v) else _format_number(float(v)))
    return series.astype(str).str.strip().str.lower()


def _display_values(series: pd.Series, semantic_type: str) -> pd.Series:
    """What the reader should see, keeping the file's own spelling and casing."""
    if semantic_type == "datetime":
        parsed = pd.to_datetime(series, errors="coerce")
        return parsed.dt.strftime("%Y-%m-%d").fillna(series.astype(str))
    if semantic_type == "numerical":
        numeric = pd.to_numeric(series, errors="coerce")
        return numeric.map(lambda v: "" if pd.isna(v) else round(float(v), 4))
    return series.astype(str)


def _coerce(series: pd.Series, semantic_type: str) -> pd.Series:
    if semantic_type == "datetime":
        return pd.to_datetime(series, errors="coerce")
    if semantic_type == "numerical":
        return pd.to_numeric(series, errors="coerce")
    return series.astype(str).str.strip().str.lower()


def _bound(series: pd.Series, raw: str | None):
    if raw is None or raw == "":
        return None
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(raw, errors="coerce")
    if pd.api.types.is_numeric_dtype(series):
        cleaned = str(raw).replace(",", "")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return normalise(raw)


def apply_filter(frame: pd.DataFrame, chart_filter: ChartFilter, column: str) -> pd.Series:
    """Boolean mask of the rows this view filter keeps. Never edits the frame."""
    semantic = chart_filter.field.semantic_type
    coerced = _coerce(frame[column], semantic)

    if chart_filter.op in (FilterOp.IN, FilterOp.NOT_IN):
        keys = canonical_keys(frame[column], semantic)
        wanted = {normalise(value) for value in chart_filter.values}
        matched = keys.isin(wanted)
        return ~matched if chart_filter.op is FilterOp.NOT_IN else matched

    operators = {
        FilterOp.GT: "gt",
        FilterOp.GTE: "ge",
        FilterOp.LT: "lt",
        FilterOp.LTE: "le",
    }
    if chart_filter.op in operators:
        bound = _bound(coerced, chart_filter.lower)
        if bound is None or (isinstance(bound, pd.Timestamp) and pd.isna(bound)):
            # An unreadable bound must not silently keep or drop everything.
            raise ChartBuildError(
                f"I could not read '{chart_filter.lower}' as a value of {chart_filter.field.name}."
            )
        return getattr(coerced, operators[chart_filter.op])(bound)

    low = _bound(coerced, chart_filter.lower)
    high = _bound(coerced, chart_filter.upper)
    if low is None or high is None:
        raise ChartBuildError(
            f"I could not read '{chart_filter.lower}' to '{chart_filter.upper}' as a range of "
            f"{chart_filter.field.name}."
        )
    inside = coerced.ge(low) & coerced.le(high)
    return inside if chart_filter.op is FilterOp.BETWEEN else ~inside


def _sort_frame(frame: pd.DataFrame, spec: ChartSpec) -> pd.DataFrame:
    if spec.sort == "value_desc":
        return frame.sort_values("value", ascending=False, kind="mergesort")
    if spec.sort == "value_asc":
        return frame.sort_values("value", ascending=True, kind="mergesort")
    if spec.sort == "none":
        return frame
    if spec.x.semantic_type == "numerical":
        numeric = pd.to_numeric(frame["x_display"], errors="coerce")
        return frame.assign(_order=numeric).sort_values("_order", kind="mergesort").drop(columns="_order")
    return frame.sort_values("x_key", kind="mergesort")


def evaluate(spec: ChartSpec, frame: pd.DataFrame) -> EvaluatedChart:
    """Run the spec against an in-memory frame and return chart-ready points."""
    missing = [
        field.column
        for field in (spec.x, spec.y, spec.series)
        if field and field.column not in frame.columns
    ]
    if missing:
        raise ChartBuildError(
            "These columns are not in the file any more: "
            + ", ".join(missing)
            + ". Ask for the chart again and I will rebuild it from the current columns."
        )

    work = frame.copy()
    for chart_filter in spec.filters:
        if chart_filter.field.column not in work.columns:
            raise ChartBuildError(
                f"The filter on {chart_filter.field.name} cannot be applied: that column is not in the file."
            )
        work = work[apply_filter(work, chart_filter, chart_filter.field.column)]

    result = EvaluatedChart(row_count=int(len(work)))
    if work.empty:
        result.warning = (
            "Every row is hidden by the current filters, so there is nothing to draw. "
            "Remove a filter below to see the data again."
        )
        return result

    if spec.aggregate is Aggregate.NONE and spec.y:
        grouped = _row_frame(spec, work)
    else:
        grouped = _grouped_frame(spec, work)

    result.group_count = int(len(grouped))
    grouped = _sort_frame(grouped, spec)
    if spec.limit:
        grouped = grouped.head(spec.limit)
    elif len(grouped) > MAX_POINTS:
        grouped = grouped.head(MAX_POINTS)
        result.truncated = True
        result.warning = (
            f"This data has {result.group_count} groups, so only the first {MAX_POINTS} are drawn. "
            "Narrow it down, for example by asking for one year or the top 10."
        )

    points: list[ChartPoint] = []
    for row in grouped.to_dict("records"):
        x_key = str(row.get("x_key", ""))
        series_key = str(row.get("s_key", ""))
        series_label = str(row.get("s_display", "")) or None
        x_display = row.get("x_display")
        if spec.x.semantic_type == "numerical":
            try:
                x_display = float(x_display)
            except (TypeError, ValueError):
                pass
        value = row.get("value")
        value = None if value is None or (isinstance(value, float) and np.isnan(value)) else round(float(value), 4)
        points.append(
            ChartPoint(
                id=str(row.get("point_id") or (f"{series_key}|{x_key}" if series_key else x_key)),
                x=x_display if x_display is not None else x_key,
                y=value,
                series=series_label,
                label=f"{x_display}" + (f" ({series_label})" if series_label else ""),
                x_raw=x_key,
            )
        )

    if spec.series:
        result.series_names = sorted({str(name) for name in grouped["s_display"].tolist() if str(name)})
    result.points = points
    if spec.kind.value == "pie" and any((point.y or 0) < 0 for point in points):
        result.warning = (
            "A pie chart cannot show negative values honestly, so this is drawn as a bar chart instead."
        )
    return result


def _axis_columns(spec: ChartSpec, work: pd.DataFrame) -> dict[str, pd.Series]:
    columns: dict[str, pd.Series] = {
        "x_key": canonical_keys(work[spec.x.column], spec.x.semantic_type),
        "x_display": _display_values(work[spec.x.column], spec.x.semantic_type),
        "s_key": pd.Series("", index=work.index, dtype="object"),
        "s_display": pd.Series("", index=work.index, dtype="object"),
    }
    if spec.series:
        columns["s_key"] = canonical_keys(work[spec.series.column], spec.series.semantic_type)
        columns["s_display"] = _display_values(work[spec.series.column], spec.series.semantic_type)
    return columns


def _row_frame(spec: ChartSpec, work: pd.DataFrame) -> pd.DataFrame:
    """One point per row: used for scatter plots, where grouping would hide data."""
    frame = pd.DataFrame(_axis_columns(spec, work))
    frame["value"] = pd.to_numeric(work[spec.y.column], errors="coerce")
    frame = frame[frame["value"].notna()].copy()
    # The row label is part of the id so that two identical measurements stay two
    # separate marks the reader can point at.
    frame["point_id"] = (
        frame["s_key"].astype(str) + "|" + frame["x_key"].astype(str)
        + "|" + frame["value"].map(lambda v: _format_number(float(v)))
        + "|" + frame.index.astype(str)
    )
    return frame


def _grouped_frame(spec: ChartSpec, work: pd.DataFrame) -> pd.DataFrame:
    frame = pd.DataFrame(_axis_columns(spec, work))
    keys = ["x_key"] + (["s_key"] if spec.series else [])

    if spec.aggregate is Aggregate.COUNT or spec.y is None:
        frame["value"] = 1
        grouped = frame.groupby(keys, dropna=False).agg(
            value=("value", "size"), x_display=("x_display", "first"), s_display=("s_display", "first")
        )
    else:
        frame["value"] = pd.to_numeric(work[spec.y.column], errors="coerce")
        grouped = frame.groupby(keys, dropna=False).agg(
            value=("value", _PANDAS_AGG[spec.aggregate]),
            x_display=("x_display", "first"),
            s_display=("s_display", "first"),
        )
    grouped = grouped.reset_index()
    grouped["s_key"] = grouped["s_key"] if "s_key" in grouped.columns else ""
    return grouped


def marks_sentence(spec: ChartSpec) -> str:
    """What one mark on this chart stands for, in plain words."""
    measure = spec.y.name if spec.y else "records"
    if spec.aggregate is Aggregate.NONE and spec.y:
        return f"Each mark is one row of the data, plotting {measure} against {spec.x.name}."
    text = f"Each mark is one {spec.x.name}"
    if spec.series:
        text += f" within each {spec.series.name}"
    text += f", showing the {spec.aggregate.value} of {measure}" if spec.y else ", counted"
    return text + "."


def explanation_of(spec: ChartSpec, evaluated: EvaluatedChart) -> str:
    """One beginner-friendly sentence about what the picture actually shows."""
    if not evaluated.points:
        return "There is nothing to draw yet."

    ranked = [point for point in evaluated.points if point.y is not None]
    if spec.sort == "value_asc" and ranked:
        ranked = sorted(ranked, key=lambda point: point.y or 0)
    elif ranked:
        ranked = sorted(ranked, key=lambda point: point.y or 0, reverse=True)

    text = marks_sentence(spec)
    if ranked:
        top = ranked[0]
        text += f" The largest is {top.label} at {top.y:,.4g}."
    if spec.filters:
        text += " " + ", ".join(item.label for item in spec.filters) + " — hidden here, still present in the file."
    return text


def columns_from_frame(frame: pd.DataFrame, profiles: dict[str, str] | None = None) -> dict[str, str]:
    """Semantic type per column, preferring the stored profile when there is one."""
    resolved: dict[str, str] = {}
    for column in frame.columns:
        name = str(column)
        if profiles and name in profiles:
            resolved[name] = profiles[name]
            continue
        if pd.api.types.is_numeric_dtype(frame[name]):
            resolved[name] = "numerical"
        elif pd.api.types.is_datetime64_any_dtype(frame[name]):
            resolved[name] = "datetime"
        else:
            # A sample is enough to tell a date column from a text column, and it
            # keeps this off the slow path for wide files.
            sample = frame[name].head(200)
            parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
            coverage = float(parsed.notna().mean()) if len(sample) else 0.0
            if coverage >= 0.9:
                resolved[name] = "datetime"
            else:
                resolved[name] = "categorical"
    return resolved


def distinct_values(frame: pd.DataFrame, column: str, limit: int = 60) -> list[str]:
    unique = frame[column].dropna().unique()[: limit * 3]
    values: list[str] = []
    seen: set[str] = set()
    for value in unique:
        if isinstance(value, float) and value == int(value):
            text = str(int(value))
        else:
            text = re.sub(r"\s+", " ", str(value)).strip()
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        values.append(text)
        if len(values) >= limit:
            break
    return values
