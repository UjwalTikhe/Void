"""Reversible working-DataFrame mutation engine for the Local BI Studio.

Never modifies the original file on disk automatically. Every change runs on an
in-memory copy with bounded Undo/Redo snapshots and returns an exact measured
receipt describing what changed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

MAX_UNDO_STEPS = 25


@dataclass
class SelectionContext:
    """Exact points marked by the user on the interactive chart."""

    chart_kind: str = "bar"
    x_col: str = ""
    y_col: str | None = None
    aggregate: str = "count"
    point_labels: list[str] = field(default_factory=list)
    row_indices: list[int] = field(default_factory=list)

    @property
    def has_selection(self) -> bool:
        return bool(self.row_indices)

    def summary(self) -> str:
        if not self.row_indices:
            return "No points marked"
        n_rows = len(self.row_indices)
        sample = ", ".join(self.point_labels[:4])
        if len(self.point_labels) > 4:
            sample += f", +{len(self.point_labels) - 4} more"
        if self.chart_kind == "scatter":
            return f"{n_rows} marked point{'s' if n_rows != 1 else ''} ({sample})"
        if self.chart_kind == "histogram":
            return f"{n_rows} rows in marked bin(s): {sample}"
        return f"{self.x_col} = [{sample}] ({n_rows} rows)"


@dataclass(frozen=True)
class MutationResult:
    ok: bool
    summary: str
    action: str = "info"
    changed: bool = False
    rows_before: int = 0
    rows_after: int = 0
    cols_before: int = 0
    cols_after: int = 0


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


class DataFrameSession:
    """In-memory working DataFrame with undo/redo stack and NL mutation parser."""

    def __init__(self, df: pd.DataFrame, name: str = "dataset") -> None:
        clean = df.reset_index(drop=True).copy()
        self.name = name
        self._original_df = clean.copy()
        self.df = clean
        self._undo_stack: list[tuple[pd.DataFrame, str]] = []
        self._redo_stack: list[tuple[pd.DataFrame, str]] = []
        self.audit_log: list[str] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def undo_count(self) -> int:
        return len(self._undo_stack)

    def _snapshot(self, label: str) -> None:
        self._undo_stack.append((self.df.copy(), label))
        if len(self._undo_stack) > MAX_UNDO_STEPS:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _receipt(
        self,
        action: str,
        summary: str,
        before_shape: tuple[int, int],
        *,
        changed: bool = True,
        ok: bool = True,
    ) -> MutationResult:
        if changed:
            self.audit_log.append(summary)
        return MutationResult(
            ok=ok,
            summary=summary,
            action=action,
            changed=changed,
            rows_before=before_shape[0],
            rows_after=len(self.df),
            cols_before=before_shape[1],
            cols_after=len(self.df.columns),
        )

    def _valid_indices(self, selection: SelectionContext | None) -> list[int]:
        if selection is None or not selection.row_indices:
            return []
        n = len(self.df)
        seen: set[int] = set()
        out: list[int] = []
        for idx in selection.row_indices:
            if 0 <= idx < n and idx not in seen:
                seen.add(idx)
                out.append(idx)
        return out

    # --------------------------------------------------------- stack controls

    def undo(self) -> MutationResult:
        if not self._undo_stack:
            return self._receipt("undo", "Nothing to undo.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        prev_df, label = self._undo_stack.pop()
        self._redo_stack.append((self.df.copy(), label))
        self.df = prev_df
        return self._receipt("undo", f"Undid **{label}** (now **{len(self.df):,} rows × {len(self.df.columns)} cols**).", before)

    def redo(self) -> MutationResult:
        if not self._redo_stack:
            return self._receipt("redo", "Nothing to redo.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        next_df, label = self._redo_stack.pop()
        self._undo_stack.append((self.df.copy(), label))
        self.df = next_df
        return self._receipt("redo", f"Redid **{label}** (now **{len(self.df):,} rows × {len(self.df.columns)} cols**).", before)

    def reset(self) -> MutationResult:
        before = self.df.shape
        self._snapshot("reset to original")
        self.df = self._original_df.copy()
        return self._receipt(
            "reset",
            f"Reset working DataFrame to original (**{len(self.df):,} rows × {len(self.df.columns)} cols**).",
            before,
        )

    # --------------------------------------------------------- structured ops

    def remove_marked(self, selection: SelectionContext) -> MutationResult:
        idxs = self._valid_indices(selection)
        if not idxs:
            return self._receipt("remove_marked", "Mark at least one bar, bin, or point on the chart first.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        self._snapshot(f"remove {len(idxs)} marked rows")
        keep_mask = np.ones(len(self.df), dtype=bool)
        keep_mask[idxs] = False
        self.df = self.df.iloc[keep_mask].reset_index(drop=True)
        return self._receipt(
            "remove_marked",
            f"Removed **{len(idxs):,} marked row(s)** ({before[0]:,} → **{len(self.df):,} rows**). Graph updated.",
            before,
        )

    def keep_only_marked(self, selection: SelectionContext) -> MutationResult:
        idxs = self._valid_indices(selection)
        if not idxs:
            return self._receipt("keep_only_marked", "Mark at least one bar, bin, or point on the chart first.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        self._snapshot(f"keep {len(idxs)} marked rows")
        self.df = self.df.iloc[sorted(idxs)].reset_index(drop=True)
        return self._receipt(
            "keep_only_marked",
            f"Kept only **{len(self.df):,} marked row(s)** (dropped **{before[0] - len(self.df):,}**). Graph updated.",
            before,
        )

    def cap_outliers(
        self,
        column: str,
        selection: SelectionContext | None = None,
        *,
        method: str = "iqr",
        percentile: float = 0.95,
    ) -> MutationResult:
        col = _match_column(column, list(self.df.columns))
        if not col:
            return self._receipt("cap_outliers", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        num = pd.to_numeric(self.df[col], errors="coerce")
        if num.notna().sum() < 4:
            return self._receipt("cap_outliers", f"Column `{col}` does not have enough numeric values to cap.", self.df.shape, changed=False, ok=False)

        if method == "percentile":
            lo = float(num.quantile(1.0 - percentile))
            hi = float(num.quantile(percentile))
            desc = f"{percentile * 100:.0f}th percentile"
        else:
            q1, q3 = float(num.quantile(0.25)), float(num.quantile(0.75))
            iqr = q3 - q1
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            desc = "IQR bounds"

        idxs = self._valid_indices(selection)
        before = self.df.shape
        target = idxs if idxs else list(range(len(self.df)))
        vals = num.iloc[target]
        clipped = vals.clip(lower=lo, upper=hi)
        affected = int((vals != clipped).fillna(False).sum())
        if affected == 0:
            return self._receipt(
                "cap_outliers",
                f"No values in `{col}` exceeded **{desc}** ([**{lo:.4g}**, **{hi:.4g}**]).",
                before,
                changed=False,
            )

        self._snapshot(f"cap {col} outliers")
        self.df[col] = num
        self.df.iloc[target, self.df.columns.get_loc(col)] = clipped.to_numpy()
        scope = f"{len(idxs):,} marked rows" if idxs else "all rows"
        return self._receipt(
            "cap_outliers",
            f"Capped **{affected:,} value(s)** in `{col}` across {scope} to **{desc}** ([**{lo:.4g}**, **{hi:.4g}**]). Graph updated.",
            before,
        )

    def set_value(
        self,
        column: str,
        value: Any,
        selection: SelectionContext | None = None,
    ) -> MutationResult:
        col = _match_column(column, list(self.df.columns))
        if not col:
            return self._receipt("set_value", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        idxs = self._valid_indices(selection)
        before = self.df.shape
        self._snapshot(f"set {col} = {value}")
        if idxs:
            self.df.loc[idxs, col] = value
            scope = f"**{len(idxs):,} marked row(s)**"
        else:
            self.df[col] = value
            scope = f"all **{len(self.df):,} rows**"
        return self._receipt("set_value", f"Set `{col}` to **`{value}`** for {scope}. Graph updated.", before)

    def replace_value(
        self,
        old_val: str,
        new_val: str,
        column: str | None = None,
        selection: SelectionContext | None = None,
    ) -> MutationResult:
        old_clean = old_val.strip().strip("'\"")
        new_parsed = _parse_scalar(new_val)
        cols = [_match_column(column, list(self.df.columns))] if column else list(self.df.columns)
        cols = [c for c in cols if c]
        if not cols:
            return self._receipt("replace_value", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        idxs = self._valid_indices(selection)
        target = idxs if idxs else list(range(len(self.df)))
        total_replaced = 0
        before = self.df.shape

        # Count replacements first so we avoid useless undo snapshots.
        matches: dict[str, pd.Series] = {}
        for col in cols:
            mask = self.df.iloc[target][col].astype(str).str.strip().str.lower() == old_clean.lower()
            count = int(mask.sum())
            if count > 0:
                matches[col] = mask
                total_replaced += count

        if total_replaced == 0:
            return self._receipt("replace_value", f"No matches found for `{old_clean}`.", before, changed=False)

        self._snapshot(f"replace '{old_clean}' -> '{new_parsed}'")
        for col, mask in matches.items():
            pos_rows = [target[i] for i, hit in enumerate(mask.tolist()) if hit]
            self.df.loc[pos_rows, col] = new_parsed
        return self._receipt(
            "replace_value",
            f"Replaced **{total_replaced:,} occurrence(s)** of `{old_clean}` with **`{new_parsed}`** across `{', '.join(matches)}`. Graph updated.",
            before,
        )

    def fill_missing(
        self,
        strategy: str = "median",
        column: str | None = None,
        constant: Any = None,
        selection: SelectionContext | None = None,
    ) -> MutationResult:
        cols = [_match_column(column, list(self.df.columns))] if column else list(self.df.columns)
        cols = [c for c in cols if c]
        if not cols:
            return self._receipt("fill_missing", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        idxs = self._valid_indices(selection)
        target = idxs if idxs else list(range(len(self.df)))
        before = self.df.shape
        filled_total = 0
        plan: list[tuple[str, Any, list[int]]] = []

        for col in cols:
            na_mask = self.df.iloc[target][col].isna()
            missing_rows = [target[i] for i, hit in enumerate(na_mask.tolist()) if hit]
            if not missing_rows:
                continue
            if constant is not None:
                fill_val = constant
            elif pd.api.types.is_numeric_dtype(self.df[col]):
                if strategy == "mean":
                    fill_val = float(self.df[col].mean())
                elif strategy == "mode":
                    m = self.df[col].mode(dropna=True)
                    fill_val = m.iloc[0] if not m.empty else 0
                else:
                    fill_val = float(self.df[col].median())
            else:
                m = self.df[col].mode(dropna=True)
                fill_val = m.iloc[0] if not m.empty else "Unknown"
            plan.append((col, fill_val, missing_rows))
            filled_total += len(missing_rows)

        if filled_total == 0:
            return self._receipt("fill_missing", "No missing values found in the selected scope.", before, changed=False)

        self._snapshot(f"fill missing ({strategy})")
        for col, val, rows in plan:
            self.df.loc[rows, col] = val
        return self._receipt(
            "fill_missing",
            f"Filled **{filled_total:,} missing cell(s)** across {len(plan)} column(s) using **{strategy if constant is None else constant}**. Graph updated.",
            before,
        )

    def drop_duplicates(self) -> MutationResult:
        before = self.df.shape
        dup_count = int(self.df.duplicated().sum())
        if dup_count == 0:
            return self._receipt("drop_duplicates", "No duplicate rows found.", before, changed=False)
        self._snapshot(f"drop {dup_count} duplicates")
        self.df = self.df.drop_duplicates().reset_index(drop=True)
        return self._receipt(
            "drop_duplicates",
            f"Removed **{dup_count:,} duplicate row(s)** ({before[0]:,} → **{len(self.df):,} rows**). Graph updated.",
            before,
        )

    def drop_missing_rows(self, column: str | None = None) -> MutationResult:
        before = self.df.shape
        subset = [_match_column(column, list(self.df.columns))] if column else None
        if column and not subset[0]:
            return self._receipt("drop_missing", f"Column `{column}` not found.", before, changed=False, ok=False)
        cleaned = self.df.dropna(subset=subset if subset else None).reset_index(drop=True)
        dropped = before[0] - len(cleaned)
        if dropped == 0:
            return self._receipt("drop_missing", "No rows with missing values found.", before, changed=False)
        self._snapshot(f"drop {dropped} rows with nulls")
        self.df = cleaned
        return self._receipt(
            "drop_missing",
            f"Dropped **{dropped:,} row(s)** with missing values ({before[0]:,} → **{len(self.df):,} rows**). Graph updated.",
            before,
        )

    def drop_column(self, column: str) -> MutationResult:
        col = _match_column(column, list(self.df.columns))
        if not col:
            return self._receipt("drop_column", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        if len(self.df.columns) <= 1:
            return self._receipt("drop_column", "Cannot drop the last remaining column.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        self._snapshot(f"drop column {col}")
        self.df = self.df.drop(columns=[col])
        return self._receipt("drop_column", f"Dropped column **`{col}`** ({before[1]} → **{len(self.df.columns)} cols**).", before)

    def rename_column(self, old: str, new: str) -> MutationResult:
        col = _match_column(old, list(self.df.columns))
        clean_new = new.strip().strip("`'\" ")
        if not col:
            return self._receipt("rename_column", f"Column `{old}` not found.", self.df.shape, changed=False, ok=False)
        if not clean_new or clean_new in self.df.columns:
            return self._receipt("rename_column", f"Invalid or duplicate column name `{clean_new}`.", self.df.shape, changed=False, ok=False)
        before = self.df.shape
        self._snapshot(f"rename {col} -> {clean_new}")
        self.df = self.df.rename(columns={col: clean_new})
        return self._receipt("rename_column", f"Renamed column `{col}` → **`{clean_new}`**.", before)

    def transform_numeric(
        self,
        column: str,
        op: str,
        factor: float = 1.0,
        selection: SelectionContext | None = None,
    ) -> MutationResult:
        col = _match_column(column, list(self.df.columns))
        if not col:
            return self._receipt("transform", f"Column `{column}` not found.", self.df.shape, changed=False, ok=False)
        num = pd.to_numeric(self.df[col], errors="coerce")
        if num.notna().sum() == 0:
            return self._receipt("transform", f"Column `{col}` is not numeric.", self.df.shape, changed=False, ok=False)
        idxs = self._valid_indices(selection)
        target = idxs if idxs else list(range(len(self.df)))
        vals = num.iloc[target]
        before = self.df.shape

        if op == "multiply":
            new_vals = vals * factor
            desc = f"multiplied by **{factor:g}**"
        elif op == "add":
            new_vals = vals + factor
            desc = f"shifted by **+{factor:g}**"
        elif op == "subtract":
            new_vals = vals - factor
            desc = f"shifted by **-{factor:g}**"
        elif op == "log1p":
            new_vals = np.sign(vals) * np.log1p(np.abs(vals))
            desc = "transformed with **signed log1p**"
        elif op == "standardize":
            std = float(num.std())
            if not np.isfinite(std) or std == 0.0:
                return self._receipt("transform", f"Column `{col}` has zero variance and cannot be standardized.", before, changed=False, ok=False)
            new_vals = (vals - float(num.mean())) / std
            desc = "standardized (z-score)"
        elif op == "normalize":
            lo, hi = float(num.min()), float(num.max())
            if not np.isfinite(hi - lo) or hi == lo:
                return self._receipt("transform", f"Column `{col}` is constant and cannot be normalized.", before, changed=False, ok=False)
            new_vals = (vals - lo) / (hi - lo)
            desc = "min-max normalized to **[0, 1]**"
        else:
            return self._receipt("transform", f"Unsupported transform `{op}`.", before, changed=False, ok=False)

        self._snapshot(f"{op} {col}")
        self.df[col] = num
        self.df.iloc[target, self.df.columns.get_loc(col)] = new_vals.to_numpy()
        scope = f"**{len(idxs):,} marked rows**" if idxs else "all rows"
        return self._receipt("transform", f"Column `{col}` {desc} for {scope}. Graph updated.", before)

    def inspect_selection(self, selection: SelectionContext | None) -> MutationResult:
        idxs = self._valid_indices(selection)
        target_df = self.df.iloc[idxs] if idxs else self.df
        scope = f"Marked selection ({len(target_df):,} rows)" if idxs else f"Working DataFrame ({len(target_df):,} rows)"
        lines = [f"**{scope}:**"]
        focus_cols = []
        if selection:
            if selection.x_col and selection.x_col in target_df.columns:
                focus_cols.append(selection.x_col)
            if selection.y_col and selection.y_col in target_df.columns and selection.y_col not in focus_cols:
                focus_cols.append(selection.y_col)
        if not focus_cols:
            focus_cols = list(target_df.columns[:3])

        for col in focus_cols:
            s = target_df[col]
            miss = int(s.isna().sum())
            num = pd.to_numeric(s, errors="coerce").dropna()
            if len(num) >= max(1, int(0.8 * max(1, s.notna().sum()))):
                lines.append(
                    f"- `{col}`: min **{float(num.min()):.4g}**, max **{float(num.max()):.4g}**, "
                    f"mean **{float(num.mean()):.4g}**, median **{float(num.median()):.4g}** ({miss} missing)"
                )
            else:
                top = s.fillna("(missing)").astype(str).value_counts().head(3)
                top_str = ", ".join(f"`{k}` (**{v}**)" for k, v in top.items())
                lines.append(f"- `{col}`: **{s.nunique(dropna=True)}** unique · top: {top_str} ({miss} missing)")
        return self._receipt("inspect", "\n".join(lines), self.df.shape, changed=False)

    # --------------------------------------------------------- NL dispatcher

    def apply_command(self, message: str, selection: SelectionContext | None = None) -> MutationResult:
        """Execute a natural-language chart/dataset command deterministically."""
        raw = message.strip()
        low = raw.lower()
        cols = list(self.df.columns)
        sel = selection if (selection and selection.has_selection) else None

        if re.fullmatch(r"undo(?:\s+last)?\.?", low):
            return self.undo()
        if re.fullmatch(r"redo\.?", low):
            return self.redo()
        if re.search(r"\b(?:reset|restore)\s+(?:to\s+)?original\b", low):
            return self.reset()

        if re.search(r"\b(?:drop|remove|delete)\s+(?:all\s+)?duplicates?\b", low):
            return self.drop_duplicates()

        if re.search(r"\b(?:keep\s+only|only\s+keep|filter\s+to)\b", low) and sel:
            return self.keep_only_marked(sel)

        if re.search(r"\b(?:remove|delete|drop|exclude|hide)\b", low) and (
            sel and any(w in low for w in ("mark", "select", "these", "this", "point", "bar", "bin", "row", "outlier"))
        ):
            return self.remove_marked(sel)

        # Rename column
        m_ren = re.search(r"\brename\s+(?:column\s+)?[`'\"]?([^'\"`]+?)[`'\"]?\s+to\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_ren:
            return self.rename_column(m_ren.group(1), m_ren.group(2))

        # Drop column
        m_drop_col = re.search(r"\b(?:drop|remove|delete)\s+column\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_drop_col:
            return self.drop_column(m_drop_col.group(1))

        # Drop rows with missing values
        if re.search(r"\b(?:drop|remove|delete)\s+(?:rows?\s+with\s+)?(?:missing|null|na|nan)\b", low):
            col_match = re.search(r"\bin\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
            return self.drop_missing_rows(col_match.group(1) if col_match else None)

        # Cap / clip / winsorize outliers
        if re.search(r"\b(?:cap|clip|winsoriz\w*)\b", low):
            pct_match = re.search(r"(\d{2})(?:th)?\s*(?:%|percentile)", low)
            col_hint = (sel.y_col or sel.x_col) if sel else None
            m_col = re.search(r"(?:cap|clip|winsoriz\w*)\s+(?:outliers?\s+(?:in|of|for)\s+)?[`'\"]?([A-Za-z0-9_ ]+?)[`'\"]?(?:\s+(?:to|at|by|using)|$)", raw, re.IGNORECASE)
            if m_col and _match_column(m_col.group(1), cols):
                col_hint = m_col.group(1)
            if not col_hint:
                num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(self.df[c])]
                col_hint = num_cols[0] if num_cols else None
            if not col_hint:
                return self._receipt("cap_outliers", "Specify which numeric column to cap.", self.df.shape, changed=False, ok=False)
            if pct_match:
                pct = max(0.5, min(0.999, int(pct_match.group(1)) / 100.0))
                return self.cap_outliers(col_hint, sel, method="percentile", percentile=pct)
            return self.cap_outliers(col_hint, sel, method="iqr")

        # Replace old with new
        m_rep = re.search(
            r"\breplace\s+[`'\"]?(.+?)[`'\"]?\s+with\s+[`'\"]?(.+?)[`'\"]?(?:\s+in\s+[`'\"]?([^'\"`]+?)[`'\"]?)?$",
            raw,
            re.IGNORECASE,
        )
        if m_rep:
            return self.replace_value(m_rep.group(1), m_rep.group(2), m_rep.group(3), sel)

        # Set column value
        m_set = re.search(
            r"\bset\s+[`'\"]?([^'\"`]+?)[`'\"]?\s+(?:to|=)\s+[`'\"]?([^'\"`]+?)[`'\"]?(?:\s+for\b.*)?$",
            raw,
            re.IGNORECASE,
        )
        if m_set:
            return self.set_value(m_set.group(1), _parse_scalar(m_set.group(2)), sel)

        # Fill missing / impute
        if re.search(r"\b(?:fill|impute)\b", low):
            strategy = "mean" if "mean" in low or "average" in low else ("mode" if "mode" in low else "median")
            const_match = re.search(r"with\s+(?!the\b|median\b|mean\b|average\b|mode\b)[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
            col_match = re.search(r"(?:in|of|for)\s+[`'\"]?([^'\"`]+?)[`'\"]?(?:\s+with\b|$)", raw, re.IGNORECASE)
            col_arg = col_match.group(1) if col_match and _match_column(col_match.group(1), cols) else None
            if const_match:
                return self.fill_missing("constant", col_arg, _parse_scalar(const_match.group(1)), sel)
            return self.fill_missing(strategy, col_arg, None, sel)

        # Numeric transforms
        m_mul = re.search(r"\bmultiply\s+[`'\"]?([^'\"`]+?)[`'\"]?\s+by\s+(-?\d+(?:\.\d+)?)", raw, re.IGNORECASE)
        if m_mul:
            return self.transform_numeric(m_mul.group(1), "multiply", float(m_mul.group(2)), sel)
        m_add = re.search(r"\badd\s+(-?\d+(?:\.\d+)?)\s+to\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_add:
            return self.transform_numeric(m_add.group(2), "add", float(m_add.group(1)), sel)
        m_sub = re.search(r"\bsubtract\s+(-?\d+(?:\.\d+)?)\s+from\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_sub:
            return self.transform_numeric(m_sub.group(2), "subtract", float(m_sub.group(1)), sel)
        m_log = re.search(r"\blog(?:\s*1p)?[\s-]*(?:transform)?\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_log:
            return self.transform_numeric(m_log.group(1), "log1p", selection=sel)
        m_std = re.search(r"\bstandardiz\w*\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_std:
            return self.transform_numeric(m_std.group(1), "standardize", selection=sel)
        m_norm = re.search(r"\bnormaliz\w*\s+[`'\"]?([^'\"`]+?)[`'\"]?$", raw, re.IGNORECASE)
        if m_norm:
            return self.transform_numeric(m_norm.group(1), "normalize", selection=sel)

        # Inspection / summary fallback
        if any(w in low for w in ("inspect", "summar", "describe", "stat", "how many", "mean", "median", "check", "what is", "show")):
            return self.inspect_selection(sel)

        return self._receipt(
            "help",
            "Try a direct command on the graph/data — e.g.:\n"
            "- **Remove these marked rows** / **Keep only marked**\n"
            "- **Cap outliers to IQR** / **Cap to 95th percentile**\n"
            "- **Set `<col>` to `<value>`** / **Replace `'old'` with `'new'`**\n"
            "- **Fill missing with median** / **Drop duplicates**\n"
            "- **Multiply `<col>` by `1.1`** / **Standardize `<col>`** / **Log transform `<col>`**\n"
            "- **Drop column `<col>`** / **Rename `<old>` to `<new>`** / **Undo**",
            self.df.shape,
            changed=False,
            ok=False,
        )
