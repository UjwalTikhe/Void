"""Fast Pandas aggregation engine with exact point-to-row-index mapping.

Every bar, line marker, histogram bin, or scatter dot carries the exact list
of DataFrame positional row indices behind it, so clicking or box-selecting on
the graph always points the chatbot at the real underlying rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

ChartKind = Literal["bar", "line", "scatter", "histogram", "table"]
AggregateKind = Literal["count", "sum", "mean", "median", "min", "max", "none"]
SortKind = Literal["x", "value_desc", "value_asc"]


@dataclass(frozen=True)
class ChartRequest:
    kind: ChartKind = "bar"
    x_col: str = ""
    y_col: str | None = None
    aggregate: AggregateKind = "count"
    sort: SortKind = "x"
    limit: int | None = 20


@dataclass
class ChartData:
    kind: ChartKind
    x_col: str
    y_col: str | None
    aggregate: AggregateKind
    title: str
    labels: list[str] = field(default_factory=list)
    x_values: list[float] = field(default_factory=list)
    y_values: list[float] = field(default_factory=list)
    point_row_indices: list[list[int]] = field(default_factory=list)
    point_descriptions: list[str] = field(default_factory=list)
    total_rows: int = 0
    truncated: bool = False
    warning: str | None = None


def _clean_number(val: object) -> float:
    try:
        num = float(val)  # type: ignore[arg-type]
        return num if np.isfinite(num) else 0.0
    except (TypeError, ValueError):
        return 0.0


def _pick_y_label(req: ChartRequest) -> str:
    if req.kind == "histogram":
        return "count"
    if req.kind == "scatter":
        return req.y_col or ""
    if req.aggregate == "count" or not req.y_col:
        return "count"
    return f"{req.aggregate}({req.y_col})"


def build_chart_data(df: pd.DataFrame, req: ChartRequest) -> ChartData:
    """Compute plot-ready arrays and exact positional row indices for ``df``."""
    total = len(df)
    if df.empty or req.x_col not in df.columns:
        return ChartData(
            kind=req.kind,
            x_col=req.x_col,
            y_col=req.y_col,
            aggregate=req.aggregate,
            title="No data to plot",
            total_rows=total,
            warning="Select a dataset and valid X column." if req.x_col not in df.columns else "Dataset is empty.",
        )

    # Work against explicit positional row indices 0..len-1.
    pos_index = np.arange(total, dtype=int)
    x_series = df[req.x_col]

    if req.kind == "table":
        return ChartData(
            kind="table",
            x_col=req.x_col,
            y_col=req.y_col,
            aggregate="none",
            title=f"Data Table ({total:,} rows)",
            total_rows=total,
        )

    if req.kind == "scatter":
        y_col = req.y_col
        if not y_col or y_col not in df.columns:
            return ChartData(
                kind="scatter",
                x_col=req.x_col,
                y_col=y_col,
                aggregate="none",
                title="Scatter requires a Y column",
                total_rows=total,
                warning="Pick a numeric Y column for a scatter plot.",
            )
        x_num = pd.to_numeric(x_series, errors="coerce")
        y_num = pd.to_numeric(df[y_col], errors="coerce")
        valid = x_num.notna() & y_num.notna()
        valid_pos = pos_index[valid.to_numpy()]
        if len(valid_pos) == 0:
            return ChartData(
                kind="scatter",
                x_col=req.x_col,
                y_col=y_col,
                aggregate="none",
                title=f"{y_col} vs {req.x_col}",
                total_rows=total,
                warning="No numeric pairs found for the selected X and Y columns.",
            )
        truncated = False
        max_pts = req.limit if (req.limit and req.limit > 0) else 2000
        if len(valid_pos) > max_pts:
            # Keep extreme y values + even spread? Deterministic even sample keeps it fast.
            step = max(1, len(valid_pos) // max_pts)
            valid_pos = valid_pos[::step][:max_pts]
            truncated = True
        xs = x_num.iloc[valid_pos].astype(float).tolist()
        ys = y_num.iloc[valid_pos].astype(float).tolist()
        labels = [f"row #{int(p)}" for p in valid_pos]
        descs = [
            f"row #{int(p)}: {req.x_col}={xv:.4g}, {y_col}={yv:.4g}"
            for p, xv, yv in zip(valid_pos, xs, ys)
        ]
        return ChartData(
            kind="scatter",
            x_col=req.x_col,
            y_col=y_col,
            aggregate="none",
            title=f"{y_col} vs {req.x_col}",
            labels=labels,
            x_values=xs,
            y_values=ys,
            point_row_indices=[[int(p)] for p in valid_pos],
            point_descriptions=descs,
            total_rows=total,
            truncated=truncated,
        )

    if req.kind == "histogram":
        num = pd.to_numeric(x_series, errors="coerce")
        valid = num.notna()
        valid_pos = pos_index[valid.to_numpy()]
        vals = num.iloc[valid_pos].to_numpy(dtype=float)
        if len(vals) == 0:
            return ChartData(
                kind="histogram",
                x_col=req.x_col,
                y_col=None,
                aggregate="count",
                title=f"Distribution of {req.x_col}",
                total_rows=total,
                warning=f"Column '{req.x_col}' has no numeric values.",
            )
        bins = min(max(5, int(req.limit or 15)), 40)
        counts, edges = np.histogram(vals, bins=bins)
        bin_idx = np.clip(np.searchsorted(edges[1:], vals, side="left"), 0, bins - 1)
        labels: list[str] = []
        xs: list[float] = []
        ys: list[float] = []
        row_groups: list[list[int]] = []
        descs: list[str] = []
        for i in range(bins):
            lo, hi = float(edges[i]), float(edges[i + 1])
            mask = bin_idx == i
            rows_in_bin = valid_pos[mask].astype(int).tolist()
            label = f"{lo:.3g}–{hi:.3g}"
            labels.append(label)
            xs.append(float(i))
            ys.append(float(counts[i]))
            row_groups.append(rows_in_bin)
            descs.append(f"{req.x_col} in [{label}] ({len(rows_in_bin)} rows)")
        return ChartData(
            kind="histogram",
            x_col=req.x_col,
            y_col=None,
            aggregate="count",
            title=f"Distribution of {req.x_col}",
            labels=labels,
            x_values=xs,
            y_values=ys,
            point_row_indices=row_groups,
            point_descriptions=descs,
            total_rows=total,
        )

    # Bar / Line grouped aggregations.
    agg = req.aggregate
    y_col = req.y_col if req.y_col in df.columns else None
    if agg != "count" and not y_col:
        agg = "count"

    group_keys = x_series.fillna("(missing)").astype(str)
    grouped_positions: dict[str, list[int]] = {}
    for pos, key in zip(pos_index.tolist(), group_keys.tolist()):
        grouped_positions.setdefault(key, []).append(pos)

    if agg == "count" or y_col is None:
        records = [
            (key, float(len(rows)), rows)
            for key, rows in grouped_positions.items()
        ]
    else:
        y_num = pd.to_numeric(df[y_col], errors="coerce")
        records = []
        for key, rows in grouped_positions.items():
            subset = y_num.iloc[rows].dropna()
            if subset.empty:
                val = 0.0
            elif agg == "sum":
                val = _clean_number(subset.sum())
            elif agg == "mean":
                val = _clean_number(subset.mean())
            elif agg == "median":
                val = _clean_number(subset.median())
            elif agg == "min":
                val = _clean_number(subset.min())
            elif agg == "max":
                val = _clean_number(subset.max())
            else:
                val = float(len(rows))
            records.append((key, val, rows))

    if req.sort == "value_desc":
        records.sort(key=lambda r: (-r[1], r[0]))
    elif req.sort == "value_asc":
        records.sort(key=lambda r: (r[1], r[0]))
    else:
        # Sort numerically if all keys parse as numbers, else lexicographically.
        try:
            records.sort(key=lambda r: float(r[0]))
        except ValueError:
            records.sort(key=lambda r: r[0].lower())

    truncated = False
    if req.limit and req.limit > 0 and len(records) > req.limit:
        records = records[: req.limit]
        truncated = True

    y_label = _pick_y_label(ChartRequest(req.kind, req.x_col, y_col, agg, req.sort, req.limit))
    labels = [r[0] for r in records]
    ys = [r[1] for r in records]
    xs = [float(i) for i in range(len(records))]
    row_groups = [r[2] for r in records]
    descs = [f"{req.x_col}='{lbl}' ({len(rows)} rows, {y_label}={yv:.4g})" for lbl, yv, rows in records]

    return ChartData(
        kind=req.kind,
        x_col=req.x_col,
        y_col=y_col,
        aggregate=agg,
        title=f"{y_label} by {req.x_col}",
        labels=labels,
        x_values=xs,
        y_values=ys,
        point_row_indices=row_groups,
        point_descriptions=descs,
        total_rows=total,
        truncated=truncated,
    )
