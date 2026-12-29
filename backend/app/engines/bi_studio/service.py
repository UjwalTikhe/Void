"""Backend Local BI Studio — interactive charting and reversible DataFrame edits.

Replaces the need for an external Azure Power BI account for local datasets.
Each user/dataset pair gets an LRU-cached in-memory working DataFrame with
bounded Undo/Redo history; the original uploaded file on disk is never modified.
"""

from __future__ import annotations

import re
import threading
from collections import OrderedDict
from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

MAX_UNDO_STEPS = 25
MAX_SESSIONS = 24
MAX_PREVIEW_ROWS = 100

ChartKind = Literal["bar", "line", "area", "scatter", "pie", "histogram", "table"]
AggregateKind = Literal["count", "sum", "mean", "median", "min", "max", "none"]
SortKind = Literal["x", "value_desc", "value_asc"]


class BISelection(BaseModel):
    chart_kind: str = "bar"
    x_col: str = ""
    y_col: str | None = None
    aggregate: str = "count"
    point_labels: list[str] = Field(default_factory=list)
    row_indices: list[int] = Field(default_factory=list)


class BIChartRequest(BaseModel):
    kind: ChartKind = "bar"
    x_col: str = ""
    y_col: str | None = None
    aggregate: AggregateKind = "count"
    sort: SortKind = "value_desc"
    limit: int | None = 15


class BIChartPoint(BaseModel):
    id: str
    label: str
    x: str | float
    y: float
    row_indices: list[int] = Field(default_factory=list)


class BIChartResponse(BaseModel):
    kind: ChartKind
    title: str
    x_col: str
    y_col: str | None = None
    aggregate: AggregateKind
    points: list[BIChartPoint] = Field(default_factory=list)
    total_rows: int = 0
    truncated: bool = False
    warning: str | None = None


class BIStateResponse(BaseModel):
    dataset_id: str
    filename: str
    row_count: int
    column_count: int
    missing_percentage: float
    duplicate_rows: int
    columns: list[str]
    numeric_columns: list[str]
    categorical_columns: list[str]
    can_undo: bool
    can_redo: bool
    undo_count: int
    audit_log: list[str]
    preview_rows: list[dict[str, Any]]


class BIMutateRequest(BaseModel):
    command: str = Field(min_length=1, max_length=1000)
    selection: BISelection | None = None


class BIMutateResponse(BaseModel):
    ok: bool
    changed: bool
    action: str
    summary: str
    state: BIStateResponse


def _match_column(name: str, columns: list[str]) -> str | None:
    target = name.strip().strip("`'\" ").lower()
    if not target:
        return None
    for col in columns:
        if col.lower() == target:
            return col
    for col in columns:
        if target in col.lower():
            return col
    return None


def _parse_scalar(raw: str) -> Any:
    text = raw.strip().strip("'\"")
    if text.lower() in ("null", "none", "nan", "na"):
        return np.nan
    try:
        if "." not in text and "e" not in text.lower():
            return int(text.replace(",", ""))
        return float(text.replace(",", ""))
    except ValueError:
        return text


def _safe_num(val: object) -> float:
    try:
        num = float(val)  # type: ignore[arg-type]
        return num if np.isfinite(num) else 0.0
    except (TypeError, ValueError):
        return 0.0


def _json_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        return None if not np.isfinite(float(val)) else round(float(val), 4)
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    if pd.isna(val):
        return None
    return val if isinstance(val, (int, bool, str)) else str(val)


class BIStudioSession:
    """Thread-safe working DataFrame with Undo/Redo and NL editing."""

    def __init__(self, dataset_id: str, filename: str, df: pd.DataFrame) -> None:
        clean = df.reset_index(drop=True).copy()
        self.dataset_id = dataset_id
        self.filename = filename
        self._original_df = clean.copy()
        self.df = clean
        self._undo: list[tuple[pd.DataFrame, str]] = []
        self._redo: list[tuple[pd.DataFrame, str]] = []
        self.audit_log: list[str] = []
        self._lock = threading.Lock()

    def _snapshot(self, label: str) -> None:
        self._undo.append((self.df.copy(), label))
        if len(self._undo) > MAX_UNDO_STEPS:
            self._undo.pop(0)
        self._redo.clear()

    def state(self) -> BIStateResponse:
        with self._lock:
            df = self.df
            total_cells = max(1, len(df) * max(1, len(df.columns)))
            miss_pct = round(float(df.isna().sum().sum()) / total_cells * 100.0, 2)
            dups = int(df.duplicated().sum())
            cols = [str(c) for c in df.columns]
            num_cols = [str(c) for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            cat_cols = [c for c in cols if c not in num_cols]
            preview = [
                {str(k): _json_cell(v) for k, v in row.items()}
                for row in df.head(MAX_PREVIEW_ROWS).to_dict(orient="records")
            ]
            return BIStateResponse(
                dataset_id=self.dataset_id,
                filename=self.filename,
                row_count=len(df),
                column_count=len(df.columns),
                missing_percentage=miss_pct,
                duplicate_rows=dups,
                columns=cols,
                numeric_columns=num_cols,
                categorical_columns=cat_cols,
                can_undo=bool(self._undo),
                can_redo=bool(self._redo),
                undo_count=len(self._undo),
                audit_log=list(self.audit_log[-20:]),
                preview_rows=preview,
            )

    def chart(self, req: BIChartRequest) -> BIChartResponse:
        with self._lock:
            df = self.df
            total = len(df)
            cols = list(df.columns)
            x_col = req.x_col if req.x_col in cols else (cols[0] if cols else "")
            if df.empty or not x_col:
                return BIChartResponse(
                    kind=req.kind,
                    title="No data to plot",
                    x_col=x_col,
                    y_col=req.y_col,
                    aggregate=req.aggregate,
                    total_rows=total,
                    warning="Dataset is empty or no X column exists.",
                )

            pos = np.arange(total, dtype=int)
            if req.kind == "scatter":
                y_col = req.y_col if (req.y_col and req.y_col in cols) else None
                if not y_col:
                    return BIChartResponse(
                        kind="scatter",
                        title="Scatter requires a Y column",
                        x_col=x_col,
                        aggregate="none",
                        total_rows=total,
                        warning="Select a numeric Y column for a scatter plot.",
                    )
                xn = pd.to_numeric(df[x_col], errors="coerce")
                yn = pd.to_numeric(df[y_col], errors="coerce")
                valid = pos[(xn.notna() & yn.notna()).to_numpy()]
                max_pts = req.limit if (req.limit and req.limit > 0) else 500
                truncated = len(valid) > max_pts
                if truncated:
                    step = max(1, len(valid) // max_pts)
                    valid = valid[::step][:max_pts]
                pts = [
                    BIChartPoint(
                        id=f"row_{int(i)}",
                        label=f"row #{int(i)}",
                        x=round(float(xn.iloc[i]), 4),
                        y=round(float(yn.iloc[i]), 4),
                        row_indices=[int(i)],
                    )
                    for i in valid
                ]
                return BIChartResponse(
                    kind="scatter",
                    title=f"{y_col} vs {x_col}",
                    x_col=x_col,
                    y_col=y_col,
                    aggregate="none",
                    points=pts,
                    total_rows=total,
                    truncated=truncated,
                )

            if req.kind == "histogram":
                num = pd.to_numeric(df[x_col], errors="coerce")
                valid = pos[num.notna().to_numpy()]
                vals = num.iloc[valid].to_numpy(dtype=float)
                if len(vals) == 0:
                    return BIChartResponse(
                        kind="histogram",
                        title=f"Distribution of {x_col}",
                        x_col=x_col,
                        aggregate="count",
                        total_rows=total,
                        warning=f"Column '{x_col}' has no numeric values.",
                    )
                bins = min(max(5, int(req.limit or 15)), 30)
                counts, edges = np.histogram(vals, bins=bins)
                b_idx = np.clip(np.searchsorted(edges[1:], vals, side="left"), 0, bins - 1)
                pts = [
                    BIChartPoint(
                        id=f"bin_{i}",
                        label=f"{float(edges[i]):.3g}–{float(edges[i + 1]):.3g}",
                        x=f"{float(edges[i]):.3g}–{float(edges[i + 1]):.3g}",
                        y=float(counts[i]),
                        row_indices=valid[b_idx == i].astype(int).tolist(),
                    )
                    for i in range(bins)
                ]
                return BIChartResponse(
                    kind="histogram",
                    title=f"Distribution of {x_col}",
                    x_col=x_col,
                    aggregate="count",
                    points=pts,
                    total_rows=total,
                )

            y_col = req.y_col if (req.y_col and req.y_col in cols) else None
            agg: AggregateKind = req.aggregate if (req.aggregate == "count" or y_col) else "count"
            groups: dict[str, list[int]] = {}
            for p_i, key in zip(pos.tolist(), df[x_col].fillna("(missing)").astype(str).tolist()):
                groups.setdefault(key, []).append(p_i)

            if agg == "count" or not y_col:
                rows_agg = [(k, float(len(idxs)), idxs) for k, idxs in groups.items()]
                y_label = "count"
            else:
                yn = pd.to_numeric(df[y_col], errors="coerce")
                rows_agg = []
                for k, idxs in groups.items():
                    s = yn.iloc[idxs].dropna()
                    if s.empty:
                        v = 0.0
                    elif agg == "sum":
                        v = _safe_num(s.sum())
                    elif agg == "mean":
                        v = _safe_num(s.mean())
                    elif agg == "median":
                        v = _safe_num(s.median())
                    elif agg == "min":
                        v = _safe_num(s.min())
                    elif agg == "max":
                        v = _safe_num(s.max())
                    else:
                        v = float(len(idxs))
                    rows_agg.append((k, round(v, 4), idxs))
                y_label = f"{agg}({y_col})"

            if req.sort == "value_desc":
                rows_agg.sort(key=lambda r: (-r[1], r[0]))
            elif req.sort == "value_asc":
                rows_agg.sort(key=lambda r: (r[1], r[0]))
            else:
                try:
                    rows_agg.sort(key=lambda r: float(r[0]))
                except ValueError:
                    rows_agg.sort(key=lambda r: r[0].lower())

            truncated = False
            if req.limit and req.limit > 0 and len(rows_agg) > req.limit:
                rows_agg = rows_agg[: req.limit]
                truncated = True

            pts = [
                BIChartPoint(id=f"cat_{i}", label=lbl, x=lbl, y=val, row_indices=idxs)
                for i, (lbl, val, idxs) in enumerate(rows_agg)
            ]
            return BIChartResponse(
                kind=req.kind,
                title=f"{y_label} by {x_col}",
                x_col=x_col,
                y_col=y_col,
                aggregate=agg,
                points=pts,
                total_rows=total,
                truncated=truncated,
            )

    def _valid_indices(self, selection: BISelection | None) -> list[int]:
        if selection is None or not selection.row_indices:
            return []
        n = len(self.df)
        seen: set[int] = set()
        return [
            idx for idx in selection.row_indices
            if 0 <= idx < n and not (idx in seen or seen.add(idx))
        ]

    def _done(self, ok: bool, changed: bool, action: str, summary: str) -> BIMutateResponse:
        if changed:
            self.audit_log.append(summary)
        return BIMutateResponse(ok=ok, changed=changed, action=action, summary=summary, state=self.state())

    def undo(self) -> BIMutateResponse:
        with self._lock:
            if not self._undo:
                return BIMutateResponse(ok=False, changed=False, action="undo", summary="Nothing to undo.", state=self._state_unlocked())
            prev_df, label = self._undo.pop()
            self._redo.append((self.df.copy(), label))
            self.df = prev_df
            summary = f"Undid **{label}** (now **{len(self.df):,} rows × {len(self.df.columns)} cols**)."
            self.audit_log.append(summary)
            return BIMutateResponse(ok=True, changed=True, action="undo", summary=summary, state=self._state_unlocked())

    def redo(self) -> BIMutateResponse:
        with self._lock:
            if not self._redo:
                return BIMutateResponse(ok=False, changed=False, action="redo", summary="Nothing to redo.", state=self._state_unlocked())
            next_df, label = self._redo.pop()
            self._undo.append((self.df.copy(), label))
            self.df = next_df
            summary = f"Redid **{label}** (now **{len(self.df):,} rows × {len(self.df.columns)} cols**)."
            self.audit_log.append(summary)
            return BIMutateResponse(ok=True, changed=True, action="redo", summary=summary, state=self._state_unlocked())

    def reset(self) -> BIMutateResponse:
        with self._lock:
            self._snapshot("reset to original")
            self.df = self._original_df.copy()
            summary = f"Reset working DataFrame to original (**{len(self.df):,} rows × {len(self.df.columns)} cols**)."
            self.audit_log.append(summary)
            return BIMutateResponse(ok=True, changed=True, action="reset", summary=summary, state=self._state_unlocked())

    def _state_unlocked(self) -> BIStateResponse:
        df = self.df
        total_cells = max(1, len(df) * max(1, len(df.columns)))
        miss_pct = round(float(df.isna().sum().sum()) / total_cells * 100.0, 2)
        dups = int(df.duplicated().sum())
        cols = [str(c) for c in df.columns]
        num_cols = [str(c) for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        cat_cols = [c for c in cols if c not in num_cols]
        preview = [
            {str(k): _json_cell(v) for k, v in row.items()}
            for row in df.head(MAX_PREVIEW_ROWS).to_dict(orient="records")
        ]
        return BIStateResponse(
            dataset_id=self.dataset_id,
            filename=self.filename,
            row_count=len(df),
            column_count=len(df.columns),
            missing_percentage=miss_pct,
            duplicate_rows=dups,
            columns=cols,
            numeric_columns=num_cols,
            categorical_columns=cat_cols,
            can_undo=bool(self._undo),
            can_redo=bool(self._redo),
            undo_count=len(self._undo),
            audit_log=list(self.audit_log[-20:]),
            preview_rows=preview,
        )

    def mutate(self, message: str, selection: BISelection | None = None) -> BIMutateResponse:
        raw = message.strip()
        low = raw.lower()
        if re.fullmatch(r"undo(?:\s+last)?\.?", low):
            return self.undo()
        if re.fullmatch(r"redo\.?", low):
            return self.redo()
        if re.search(r"\b(?:reset|restore)\s+(?:to\s+)?original\b", low):
            return self.reset()

        with self._lock:
            cols = list(self.df.columns)
            idxs = self._valid_indices(selection)
            sel = selection if idxs else None

            def finish(ok: bool, changed: bool, action: str, summary: str) -> BIMutateResponse:
                if changed:
                    self.audit_log.append(summary)
                return BIMutateResponse(ok=ok, changed=changed, action=action, summary=summary, state=self._state_unlocked())

            if re.search(r"\b(?:drop|remove|delete)\s+(?:all\s+)?duplicates?\b", low):
                dup_count = int(self.df.duplicated().sum())
                if dup_count == 0:
                    return finish(True, False, "drop_duplicates", "No duplicate rows found.")
                before = len(self.df)
                self._snapshot(f"drop {dup_count} duplicates")
                self.df = self.df.drop_duplicates().reset_index(drop=True)
                return finish(True, True, "drop_duplicates", f"Removed **{dup_count:,} duplicate row(s)** ({before:,} → **{len(self.df):,} rows**).")

            if re.search(r"\b(?:keep\s+only|only\s+keep|filter\s+to)\b", low) and sel:
                before = len(self.df)
                self._snapshot(f"keep {len(idxs)} marked rows")
                self.df = self.df.iloc[sorted(idxs)].reset_index(drop=True)
                return finish(True, True, "keep_only_marked", f"Kept only **{len(self.df):,} marked row(s)** (dropped **{before - len(self.df):,}**).")

            if re.search(r"\b(?:remove|delete|drop|exclude|hide)\b", low) and sel and any(
                w in low for w in ("mark", "select", "these", "this", "point", "bar", "bin", "row", "outlier")
            ):
                before = len(self.df)
                self._snapshot(f"remove {len(idxs)} marked rows")
                keep = np.ones(before, dtype=bool)
                keep[idxs] = False
                self.df = self.df.iloc[keep].reset_index(drop=True)
                return finish(True, True, "remove_marked", f"Removed **{len(idxs):,} marked row(s)** ({before:,} → **{len(self.df):,} rows**).")

            m_ren = re.search(r"\brename\s+(?:column\s+)?[`'\"]?([^'\"`]+?)[`'\"]?\s+to\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
            if m_ren:
                col = _match_column(m_ren.group(1), cols)
                new_name = m_ren.group(2).strip().strip("`'\" ")
                if not col or not new_name or new_name in cols:
                    return finish(False, False, "rename_column", "Column not found or target name already exists.")
                self._snapshot(f"rename {col} -> {new_name}")
                self.df = self.df.rename(columns={col: new_name})
                return finish(True, True, "rename_column", f"Renamed `{col}` → **`{new_name}`**.")

            m_drop_col = re.search(r"\b(?:drop|remove|delete)\s+column\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
            if m_drop_col:
                col = _match_column(m_drop_col.group(1), cols)
                if not col or len(cols) <= 1:
                    return finish(False, False, "drop_column", "Column not found or cannot drop last column.")
                self._snapshot(f"drop column {col}")
                self.df = self.df.drop(columns=[col])
                return finish(True, True, "drop_column", f"Dropped column **`{col}`**.")

            if re.search(r"\b(?:drop|remove|delete)\s+(?:rows?\s+with\s+)?(?:missing|null|na|nan)\b", low):
                before = len(self.df)
                cleaned = self.df.dropna().reset_index(drop=True)
                dropped = before - len(cleaned)
                if dropped == 0:
                    return finish(True, False, "drop_missing", "No rows with missing values found.")
                self._snapshot(f"drop {dropped} rows with nulls")
                self.df = cleaned
                return finish(True, True, "drop_missing", f"Dropped **{dropped:,} row(s)** with missing values.")

            if re.search(r"\b(?:cap|clip|winsoriz\w*)\b", low):
                col_hint = (sel.y_col or sel.x_col) if sel else None
                if not col_hint or col_hint not in cols or not pd.api.types.is_numeric_dtype(self.df[col_hint]):
                    num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(self.df[c])]
                    col_hint = num_cols[0] if num_cols else None
                if not col_hint:
                    return finish(False, False, "cap_outliers", "No numeric column available to cap.")
                num = pd.to_numeric(self.df[col_hint], errors="coerce")
                q1, q3 = float(num.quantile(0.25)), float(num.quantile(0.75))
                iqr = q3 - q1
                lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                target = idxs if sel else list(range(len(self.df)))
                clipped = num.iloc[target].clip(lower=lo, upper=hi)
                affected = int((num.iloc[target] != clipped).fillna(False).sum())
                if affected == 0:
                    return finish(True, False, "cap_outliers", f"No values in `{col_hint}` exceeded IQR bounds ([**{lo:.4g}**, **{hi:.4g}**]).")
                self._snapshot(f"cap {col_hint} outliers")
                self.df[col_hint] = num
                self.df.iloc[target, self.df.columns.get_loc(col_hint)] = clipped.to_numpy()
                return finish(True, True, "cap_outliers", f"Capped **{affected:,} value(s)** in `{col_hint}` to IQR bounds ([**{lo:.4g}**, **{hi:.4g}**]).")

            m_rep = re.search(r"\breplace\s+[`'\"]?(.+?)[`'\"]?\s+with\s+[`'\"]?(.+?)[`'\"]?(?:\s+in\s+[`'\"]?([^'\"`]+?)[`'\"]?)?$", raw, re.IGNORECASE)
            if m_rep:
                old_s = m_rep.group(1).strip().strip("'\"")
                new_v = _parse_scalar(m_rep.group(2))
                scope_cols = [_match_column(m_rep.group(3), cols)] if m_rep.group(3) else cols
                scope_cols = [c for c in scope_cols if c]
                target = idxs if sel else list(range(len(self.df)))
                hits: dict[str, list[int]] = {}
                total_hits = 0
                for c in scope_cols:
                    mask = self.df.iloc[target][c].astype(str).str.strip().str.lower() == old_s.lower()
                    pos_rows = [target[i] for i, h in enumerate(mask.tolist()) if h]
                    if pos_rows:
                        hits[c] = pos_rows
                        total_hits += len(pos_rows)
                if total_hits == 0:
                    return finish(True, False, "replace_value", f"No matches found for `{old_s}`.")
                self._snapshot(f"replace {old_s} -> {new_v}")
                for c, pos_rows in hits.items():
                    self.df.loc[pos_rows, c] = new_v
                return finish(True, True, "replace_value", f"Replaced **{total_hits:,} occurrence(s)** of `{old_s}` with **`{new_v}`**.")

            m_set = re.search(r"\bset\s+[`'\"]?([^'\"`]+?)[`'\"]?\s+(?:to|=)\s+[`'\"]?([^'\"`]+?)[`'\"]?(?:\s+for\b.*)?$", raw, re.IGNORECASE)
            if m_set:
                col = _match_column(m_set.group(1), cols)
                if not col:
                    return finish(False, False, "set_value", f"Column `{m_set.group(1)}` not found.")
                val = _parse_scalar(m_set.group(2))
                self._snapshot(f"set {col} = {val}")
                if sel:
                    self.df.loc[idxs, col] = val
                    return finish(True, True, "set_value", f"Set `{col}` to **`{val}`** for **{len(idxs):,} marked row(s)**.")
                self.df[col] = val
                return finish(True, True, "set_value", f"Set `{col}` to **`{val}`** for all **{len(self.df):,} rows**.")

            if re.search(r"\b(?:fill|impute)\b", low):
                strategy = "mean" if ("mean" in low or "average" in low) else ("mode" if "mode" in low else "median")
                target = idxs if sel else list(range(len(self.df)))
                plan: list[tuple[str, Any, list[int]]] = []
                total_filled = 0
                for c in cols:
                    na_mask = self.df.iloc[target][c].isna()
                    miss_rows = [target[i] for i, h in enumerate(na_mask.tolist()) if h]
                    if not miss_rows:
                        continue
                    if pd.api.types.is_numeric_dtype(self.df[c]):
                        if strategy == "mean":
                            fv: Any = float(self.df[c].mean())
                        elif strategy == "mode":
                            m = self.df[c].mode(dropna=True)
                            fv = m.iloc[0] if not m.empty else 0
                        else:
                            fv = float(self.df[c].median())
                    else:
                        m = self.df[c].mode(dropna=True)
                        fv = m.iloc[0] if not m.empty else "Unknown"
                    plan.append((c, fv, miss_rows))
                    total_filled += len(miss_rows)
                if total_filled == 0:
                    return finish(True, False, "fill_missing", "No missing values found in the selected scope.")
                self._snapshot(f"fill missing ({strategy})")
                for c, fv, rows in plan:
                    self.df.loc[rows, c] = fv
                return finish(True, True, "fill_missing", f"Filled **{total_filled:,} missing cell(s)** using **{strategy}**.")

            if any(w in low for w in ("inspect", "summar", "describe", "stat", "mean", "median", "how many")):
                view = self.df.iloc[idxs] if sel else self.df
                scope = f"Marked selection (**{len(view):,} rows**)" if sel else f"Working DataFrame (**{len(view):,} rows**)"
                focus = []
                if sel:
                    if sel.x_col in view.columns:
                        focus.append(sel.x_col)
                    if sel.y_col and sel.y_col in view.columns and sel.y_col not in focus:
                        focus.append(sel.y_col)
                if not focus:
                    focus = list(view.columns[:3])
                lines = [scope]
                for c in focus:
                    s = view[c]
                    miss = int(s.isna().sum())
                    if pd.api.types.is_numeric_dtype(s) and s.notna().any():
                        lines.append(
                            f"- `{c}`: min **{float(s.min()):.4g}**, max **{float(s.max()):.4g}**, "
                            f"mean **{float(s.mean()):.4g}**, median **{float(s.median()):.4g}** ({miss} missing)"
                        )
                    else:
                        lines.append(f"- `{c}`: **{s.nunique(dropna=True)}** unique ({miss} missing)")
                return finish(True, False, "inspect", "\n".join(lines))

            return finish(
                False,
                False,
                "help",
                "Try: **remove marked rows**, **keep only marked**, **cap outliers**, **set `<col>` to `<val>`**, "
                "**replace `'old'` with `'new'`**, **fill missing with median**, **drop duplicates**, **drop column `<col>`**, or **undo**.",
            )


class BIStudioManager:
    """LRU-bounded cache of per-(user, dataset) working DataFrame sessions."""

    def __init__(self, max_sessions: int = MAX_SESSIONS) -> None:
        self._max_sessions = max_sessions
        self._sessions: OrderedDict[tuple[str, str], BIStudioSession] = OrderedDict()
        self._lock = threading.Lock()

    def get_or_create(self, user_id: str, dataset_id: str, filename: str, df_loader) -> BIStudioSession:
        key = (str(user_id), str(dataset_id))
        with self._lock:
            existing = self._sessions.get(key)
            if existing is not None:
                self._sessions.move_to_end(key)
                return existing
        df = df_loader()
        session = BIStudioSession(dataset_id=str(dataset_id), filename=filename, df=df)
        with self._lock:
            self._sessions[key] = session
            self._sessions.move_to_end(key)
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
        return session


bi_studio_manager = BIStudioManager()
