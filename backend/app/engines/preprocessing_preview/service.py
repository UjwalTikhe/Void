from __future__ import annotations
import numpy as np
import pandas as pd

from app.engines.preprocessing.schemas import PreprocessingPlan
from app.engines.preprocessing_preview.schemas import PreviewResult

MAX_WORK_ROWS = 200
SAMPLE_ROWS = 8
DISPLAY_DECIMALS = 4


def _display_value(value):
    # Sample rows are shown to the user, so long float tails (0.123456789012)
    # are rounded; integers, strings and nulls pass through untouched.
    if value is None or isinstance(value, (bool, np.bool_)):
        return value
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return None if np.isnan(number) else round(number, DISPLAY_DECIMALS)
    return value


def _clean_records(df: pd.DataFrame) -> list[dict]:
    cleaned = df.astype(object).where(pd.notnull(df), None)
    records = []
    for row in cleaned.to_dict(orient="records"):
        records.append({str(k): _display_value(v) for k, v in row.items()})
    return records


class PreprocessingPreviewService:
    def apply(self, df: pd.DataFrame, plan: PreprocessingPlan) -> PreviewResult:
        work = df.head(MAX_WORK_ROWS).copy()
        result = PreviewResult(
            rows_before=len(df),
            columns_before=df.shape[1],
            sample_before=_clean_records(df.head(SAMPLE_ROWS)),
        )

        for step in plan.steps:
            work, applied = self._apply_step(work, step.action, step.columns, step.params)
            if applied:
                result.steps_applied.append(step.title)

        result.rows_after = int(len(work))
        result.columns_after = int(work.shape[1])
        result.sample_after = _clean_records(work.head(SAMPLE_ROWS))
        result.dropped_columns = [c for c in df.columns if c not in work.columns]
        before_set = set(df.columns)
        result.added_columns = [c for c in work.columns if c not in before_set]
        return result

    def _apply_step(self, df: pd.DataFrame, action: str, columns: list[str], params: dict) -> tuple[pd.DataFrame, bool]:
        cols = [c for c in columns if c in df.columns]
        if action == "deduplication":
            return df.drop_duplicates(), True
        if action == "drop_column":
            return df.drop(columns=cols), bool(cols)
        if action == "type_conversion":
            for c in cols:
                df[c] = pd.to_numeric(df[c], errors="coerce")
            return df, bool(cols)
        if action == "imputation":
            return self._impute(df, cols, params), bool(cols)
        if action == "encoding":
            return self._encode(df, cols, params), bool(cols)
        if action == "skew_transform":
            for c in cols:
                df[c] = np.sign(df[c]) * np.log1p(np.abs(df[c]))
            return df, bool(cols)
        if action == "outlier_treatment":
            return self._clip_outliers(df, cols), bool(cols)
        if action == "scaling":
            return self._scale(df, cols, params.get("strategy", "standard")), bool(cols)
        if action == "datetime_features":
            return self._datetime_features(df, cols), bool(cols)
        return df, False

    def _impute(self, df: pd.DataFrame, cols: list[str], params: dict) -> pd.DataFrame:
        if params.get("strategy") == "median":
            for c in cols:
                df[c] = df[c].fillna(df[c].median())
        elif params.get("strategy") == "mean":
            for c in cols:
                df[c] = df[c].fillna(df[c].mean())
        elif params.get("strategy") == "mode":
            for c in cols:
                mode = df[c].mode(dropna=True)
                if not mode.empty:
                    df[c] = df[c].fillna(mode.iloc[0])
        else:
            for c in cols:
                df[c] = df[c].fillna(params.get("value", "Unknown"))
        return df

    def _encode(self, df: pd.DataFrame, cols: list[str], params: dict) -> pd.DataFrame:
        if params.get("method") == "frequency":
            for c in cols:
                freq = df[c].value_counts(normalize=True)
                df[c] = df[c].map(freq).astype(float)
            return df
        df = pd.get_dummies(df, columns=cols, dummy_na=False)
        df.columns = [str(c) for c in df.columns]
        return df

    def _clip_outliers(self, df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
        for c in cols:
            q1, q3 = df[c].quantile(0.25), df[c].quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                df[c] = df[c].clip(q1 - 1.5 * iqr, q3 + 1.5 * iqr)
        return df

    def _scale(self, df: pd.DataFrame, cols: list[str], strategy: str) -> pd.DataFrame:
        for c in cols:
            if strategy == "robust":
                center, spread = df[c].median(), df[c].quantile(0.75) - df[c].quantile(0.25)
            else:
                center, spread = df[c].mean(), df[c].std()
            if spread and not pd.isna(spread) and spread > 0:
                df[c] = (df[c] - center) / spread
        return df

    def _datetime_features(self, df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
        for c in cols:
            parsed = pd.to_datetime(df[c], errors="coerce")
            df[f"{c}_year"] = parsed.dt.year
            df[f"{c}_month"] = parsed.dt.month
            df[f"{c}_day"] = parsed.dt.day
            df[f"{c}_dayofweek"] = parsed.dt.dayofweek
            df = df.drop(columns=[c])
        return df
