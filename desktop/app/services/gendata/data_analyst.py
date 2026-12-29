"""Data Analysis Engine for GenData Chat.

When the spreadsheet has data loaded, this engine answers natural-language
questions about it — just like Quadratic AI does:

  "what is the max value of passenger count in my data"
  → "The maximum passenger_count is **208**."
  → flags outliers, zeros, distribution issues

Capabilities:
  - Column-specific stats (max, min, mean, median, std, count, unique, mode)
  - Data quality flags (nulls, zeros, outliers, duplicates)
  - Distribution summaries
  - Correlation insights
  - Value counts for categorical columns
  - Row/column counts
  - General dataset overview
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


# ── Analysis Result ──────────────────────────────────────────────────────────

@dataclass
class AnalysisResult:
    """Structured result from a data analysis query."""
    answer: str           # main rich-text answer
    insights: list[str]   # bullet-point insights / flags
    follow_ups: list[str] # suggested follow-up questions
    code: str = ""        # optional pandas code that produced the result


# ── Intent Detection ─────────────────────────────────────────────────────────

class _QueryType:
    MAX = "max"
    MIN = "min"
    MEAN = "mean"
    MEDIAN = "median"
    SUM = "sum"
    COUNT = "count"
    STD = "std"
    UNIQUE = "unique"
    MODE = "mode"
    DESCRIBE = "describe"
    SHAPE = "shape"
    NULLS = "nulls"
    DUPLICATES = "duplicates"
    DTYPES = "dtypes"
    CORRELATION = "correlation"
    VALUE_COUNTS = "value_counts"
    HEAD = "head"
    TAIL = "tail"
    OVERVIEW = "overview"
    OUTLIERS = "outliers"
    DISTRIBUTION = "distribution"
    COLUMN_INFO = "column_info"
    UNKNOWN = "unknown"


_QUERY_PATTERNS: list[tuple[str, list[str]]] = [
    (_QueryType.MAX, [
        r"\bmax\b", r"\bmaximum\b", r"\bhighest\b", r"\blargest\b",
        r"\bbiggest\b", r"\btop\b", r"\bpeak\b",
    ]),
    (_QueryType.MIN, [
        r"\bmin\b", r"\bminimum\b", r"\blowest\b", r"\bsmallest\b",
        r"\bleast\b", r"\bbottom\b",
    ]),
    (_QueryType.MEAN, [
        r"\bmean\b", r"\baverage\b", r"\bavg\b",
    ]),
    (_QueryType.MEDIAN, [
        r"\bmedian\b", r"\bmiddle value\b",
    ]),
    (_QueryType.SUM, [
        r"\bsum\b", r"\btotal\b",
    ]),
    (_QueryType.COUNT, [
        r"\bcount\b", r"\bhow many rows\b", r"\bnumber of rows\b",
        r"\bhow many records\b", r"\brow count\b",
    ]),
    (_QueryType.STD, [
        r"\bstd\b", r"\bstandard deviation\b", r"\bstdev\b", r"\bvariance\b",
    ]),
    (_QueryType.UNIQUE, [
        r"\bunique\b", r"\bdistinct\b", r"\bunique values\b",
    ]),
    (_QueryType.MODE, [
        r"\bmode\b", r"\bmost common\b", r"\bmost frequent\b",
    ]),
    (_QueryType.NULLS, [
        r"\bnull\b", r"\bmissing\b", r"\bnan\b", r"\bempty\b",
        r"\bmissing values\b",
    ]),
    (_QueryType.DUPLICATES, [
        r"\bduplicate\b", r"\bduplicates\b", r"\brepeated\b",
    ]),
    (_QueryType.CORRELATION, [
        r"\bcorrelation\b", r"\bcorrelated\b", r"\brelationship between\b",
    ]),
    (_QueryType.VALUE_COUNTS, [
        r"\bvalue counts\b", r"\bdistribution of\b", r"\bbreakdown\b",
        r"\bcategories\b", r"\bfrequency\b",
    ]),
    (_QueryType.OUTLIERS, [
        r"\boutlier\b", r"\boutliers\b", r"\banomaly\b", r"\banomalies\b",
        r"\babnormal\b",
    ]),
    (_QueryType.DISTRIBUTION, [
        r"\bdistribution\b", r"\bspread\b", r"\bhistogram\b",
        r"\brange\b", r"\bskew\b",
    ]),
    (_QueryType.DESCRIBE, [
        r"\bdescribe\b", r"\bsummary\b", r"\bstatistics\b", r"\bstats\b",
        r"\bsummarize\b", r"\bsummarise\b",
    ]),
    (_QueryType.SHAPE, [
        r"\bshape\b", r"\bdimensions\b", r"\bsize\b",
        r"\bhow big\b",
    ]),
    (_QueryType.DTYPES, [
        r"\bdata types?\b", r"\bdtypes?\b", r"\btypes?\b", r"\bcolumn types?\b",
    ]),
    (_QueryType.HEAD, [
        r"\bhead\b", r"\bfirst\b", r"\btop rows\b", r"\bpreview\b",
        r"\bshow me\b", r"\bsample\b",
    ]),
    (_QueryType.OVERVIEW, [
        r"\boverview\b", r"\btell me about\b", r"\bwhat is this\b",
        r"\bexplain\b", r"\bwhat data\b",
    ]),
]


def _detect_query_type(prompt: str) -> str:
    lower = prompt.lower()
    scores: dict[str, int] = {}
    for qtype, patterns in _QUERY_PATTERNS:
        score = sum(1 for p in patterns if re.search(p, lower))
        if score > 0:
            scores[qtype] = score
    if not scores:
        return _QueryType.UNKNOWN
    return max(scores, key=lambda k: scores[k])


def _find_column(prompt: str, columns: list[str]) -> Optional[str]:
    """Find which column the user is asking about."""
    lower = prompt.lower()

    # Exact match first
    for col in columns:
        if col.lower() in lower:
            return col

    # Fuzzy: try without underscores/spaces
    for col in columns:
        normalized = col.lower().replace("_", " ").replace("-", " ")
        if normalized in lower:
            return col
        # Try each word of the column name
        words = normalized.split()
        if len(words) > 1 and all(w in lower for w in words):
            return col

    return None


def _format_number(val, precision: int = 2) -> str:
    """Format a number nicely."""
    if isinstance(val, (int, np.integer)):
        return f"{val:,}"
    if isinstance(val, (float, np.floating)):
        if abs(val) >= 1000:
            return f"{val:,.{precision}f}"
        return f"{val:.{precision}f}"
    return str(val)


# ── Main Analyzer ────────────────────────────────────────────────────────────

class DataAnalyzer:
    """Analyzes a DataFrame and answers natural-language questions."""

    @staticmethod
    def analyze(prompt: str, df: pd.DataFrame) -> AnalysisResult:
        """Analyze the DataFrame based on the user's question."""
        if df.empty:
            return AnalysisResult(
                answer="There's no data loaded in the spreadsheet yet. Generate a dataset or import a file first.",
                insights=[],
                follow_ups=["Generate a sample dataset for regression",
                            "Import a CSV file"],
            )

        query_type = _detect_query_type(prompt)
        column = _find_column(prompt, list(df.columns))

        dispatch = {
            _QueryType.MAX: DataAnalyzer._analyze_max,
            _QueryType.MIN: DataAnalyzer._analyze_min,
            _QueryType.MEAN: DataAnalyzer._analyze_mean,
            _QueryType.MEDIAN: DataAnalyzer._analyze_median,
            _QueryType.SUM: DataAnalyzer._analyze_sum,
            _QueryType.COUNT: DataAnalyzer._analyze_count,
            _QueryType.STD: DataAnalyzer._analyze_std,
            _QueryType.UNIQUE: DataAnalyzer._analyze_unique,
            _QueryType.MODE: DataAnalyzer._analyze_mode,
            _QueryType.NULLS: DataAnalyzer._analyze_nulls,
            _QueryType.DUPLICATES: DataAnalyzer._analyze_duplicates,
            _QueryType.CORRELATION: DataAnalyzer._analyze_correlation,
            _QueryType.VALUE_COUNTS: DataAnalyzer._analyze_value_counts,
            _QueryType.OUTLIERS: DataAnalyzer._analyze_outliers,
            _QueryType.DISTRIBUTION: DataAnalyzer._analyze_distribution,
            _QueryType.DESCRIBE: DataAnalyzer._analyze_describe,
            _QueryType.SHAPE: DataAnalyzer._analyze_shape,
            _QueryType.DTYPES: DataAnalyzer._analyze_dtypes,
            _QueryType.HEAD: DataAnalyzer._analyze_head,
            _QueryType.OVERVIEW: DataAnalyzer._analyze_overview,
        }

        handler = dispatch.get(query_type)
        if handler:
            return handler(df, column, prompt)

        # Fallback: give an overview
        return DataAnalyzer._analyze_overview(df, column, prompt)

    @staticmethod
    def is_data_question(prompt: str) -> bool:
        """Determine if the prompt is asking about existing data vs generating new data."""
        lower = prompt.lower()

        # Strong generation signals
        gen_keywords = [
            "generate", "create", "make", "build", "synthesize",
            "sample dataset", "dummy data", "fake data",
            "new dataset", "practice data",
        ]
        if any(kw in lower for kw in gen_keywords):
            return False

        # Strong analysis signals
        analysis_keywords = [
            "my data", "this data", "the data", "in my",
            "what is the", "what's the", "how many",
            "show me", "tell me", "find", "calculate",
            "max", "min", "average", "mean", "median",
            "count", "sum", "total", "null", "missing",
            "outlier", "duplicate", "distribution",
            "describe", "summary", "statistics",
            "column", "row", "value",
            "correlation", "which column",
        ]
        if any(kw in lower for kw in analysis_keywords):
            return True

        return False

    # ── Stat Handlers ────────────────────────────────────────────────────

    @staticmethod
    def _analyze_max(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(
                    answer=f"The column '{column}' doesn't contain numeric data, so I can't compute a maximum.",
                    insights=[],
                    follow_ups=[f"Show unique values of {column}",
                                f"What are the data types?"],
                )
            max_val = series.max()
            min_val = series.min()
            mean_val = series.mean()
            count = series.count()

            insights = []
            # Flag: check if max is an outlier
            q75 = series.quantile(0.75)
            iqr = q75 - series.quantile(0.25)
            upper_fence = q75 + 1.5 * iqr
            if max_val > upper_fence:
                n_outliers = int((series > upper_fence).sum())
                insights.append(
                    f"This value is a statistical outlier — it exceeds the upper fence "
                    f"({_format_number(upper_fence)}) by the IQR method. "
                    f"There are {n_outliers} outlier(s) above this threshold."
                )

            # Flag: check for zeros
            n_zeros = int((series == 0).sum())
            if n_zeros > 0:
                insights.append(
                    f"The minimum is {_format_number(min_val)}, and "
                    f"{n_zeros:,} rows have a value of zero or less — "
                    f"these may need filtering depending on your analysis."
                )

            # Flag: large gap between mean and max
            if max_val > mean_val * 3 and mean_val > 0:
                insights.append(
                    f"The max ({_format_number(max_val)}) is significantly "
                    f"higher than the mean ({_format_number(mean_val)}), "
                    f"suggesting possible data-entry errors or extreme outliers."
                )

            code = f"df['{column}'].max()  # → {_format_number(max_val)}"

            follow_ups = [
                f"What is the distribution of {column}?",
                f"Are there outliers in {column}?",
                f"Show me the summary statistics",
            ]

            return AnalysisResult(
                answer=(
                    f"The maximum value of {column} in your data is "
                    f"**{_format_number(max_val)}**."
                ),
                insights=insights,
                follow_ups=follow_ups,
                code=code,
            )
        else:
            # No specific column — find max across all numeric columns
            numeric_cols = df.select_dtypes(include="number").columns
            if len(numeric_cols) == 0:
                return AnalysisResult(
                    answer="No numeric columns found in the data.",
                    insights=[],
                    follow_ups=["What are the data types?",
                                "Show me the columns"],
                )
            results = []
            for col in numeric_cols:
                results.append(f"  • {col}: **{_format_number(df[col].max())}**")

            return AnalysisResult(
                answer="Maximum values across all numeric columns:\n\n" + "\n".join(results),
                insights=[f"Tip: Ask about a specific column for deeper insights, e.g. 'What is the max of {numeric_cols[0]}?'"],
                follow_ups=[f"What is the max of {numeric_cols[0]}?",
                            "Describe the data",
                            "Are there any outliers?"],
            )

    @staticmethod
    def _analyze_min(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(
                    answer=f"The column '{column}' doesn't contain numeric data.",
                    insights=[], follow_ups=[],
                )
            min_val = series.min()
            max_val = series.max()

            insights = []
            q25 = series.quantile(0.25)
            iqr = series.quantile(0.75) - q25
            lower_fence = q25 - 1.5 * iqr
            if min_val < lower_fence:
                n_low = int((series < lower_fence).sum())
                insights.append(
                    f"This value is below the lower fence ({_format_number(lower_fence)}). "
                    f"There are {n_low} low-side outlier(s)."
                )
            n_neg = int((series < 0).sum())
            if n_neg > 0:
                insights.append(f"{n_neg:,} rows have negative values.")

            return AnalysisResult(
                answer=f"The minimum value of {column} is **{_format_number(min_val)}**.",
                insights=insights,
                follow_ups=[f"What is the max of {column}?",
                            f"Are there outliers in {column}?",
                            "Show summary statistics"],
                code=f"df['{column}'].min()  # → {_format_number(min_val)}",
            )
        else:
            numeric_cols = df.select_dtypes(include="number").columns
            results = [f"  • {col}: **{_format_number(df[col].min())}**" for col in numeric_cols]
            return AnalysisResult(
                answer="Minimum values across all numeric columns:\n\n" + "\n".join(results),
                insights=[], follow_ups=["Describe the data"],
            )

    @staticmethod
    def _analyze_mean(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(answer=f"'{column}' is not numeric.", insights=[], follow_ups=[])
            mean_val = series.mean()
            median_val = series.median()

            insights = []
            skew_diff = abs(mean_val - median_val) / (series.std() + 1e-9)
            if skew_diff > 0.5:
                direction = "right (positive skew)" if mean_val > median_val else "left (negative skew)"
                insights.append(
                    f"The mean ({_format_number(mean_val)}) differs noticeably from the "
                    f"median ({_format_number(median_val)}), indicating the distribution "
                    f"is skewed to the {direction}."
                )

            return AnalysisResult(
                answer=f"The mean of {column} is **{_format_number(mean_val)}**.",
                insights=insights,
                follow_ups=[f"What is the median of {column}?",
                            f"What is the standard deviation of {column}?",
                            "Describe the data"],
                code=f"df['{column}'].mean()  # → {_format_number(mean_val)}",
            )
        else:
            numeric_cols = df.select_dtypes(include="number").columns
            results = [f"  • {col}: **{_format_number(df[col].mean())}**" for col in numeric_cols]
            return AnalysisResult(
                answer="Mean values across all numeric columns:\n\n" + "\n".join(results),
                insights=[], follow_ups=["Describe the data"],
            )

    @staticmethod
    def _analyze_median(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(answer=f"'{column}' is not numeric.", insights=[], follow_ups=[])
            median_val = series.median()
            return AnalysisResult(
                answer=f"The median of {column} is **{_format_number(median_val)}**.",
                insights=[],
                follow_ups=[f"What is the mean of {column}?", "Describe the data"],
                code=f"df['{column}'].median()  # → {_format_number(median_val)}",
            )
        else:
            numeric_cols = df.select_dtypes(include="number").columns
            results = [f"  • {col}: **{_format_number(df[col].median())}**" for col in numeric_cols]
            return AnalysisResult(
                answer="Median values:\n\n" + "\n".join(results),
                insights=[], follow_ups=[],
            )

    @staticmethod
    def _analyze_sum(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(answer=f"'{column}' is not numeric.", insights=[], follow_ups=[])
            total = series.sum()
            return AnalysisResult(
                answer=f"The sum of {column} is **{_format_number(total)}**.",
                insights=[f"Computed over {series.count():,} non-null values."],
                follow_ups=[f"What is the average of {column}?"],
                code=f"df['{column}'].sum()  # → {_format_number(total)}",
            )
        else:
            numeric_cols = df.select_dtypes(include="number").columns
            results = [f"  • {col}: **{_format_number(df[col].sum())}**" for col in numeric_cols]
            return AnalysisResult(answer="Sums:\n\n" + "\n".join(results), insights=[], follow_ups=[])

    @staticmethod
    def _analyze_count(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        n_rows, n_cols = df.shape
        if column and column in df.columns:
            non_null = df[column].count()
            n_null = n_rows - non_null
            insights = []
            if n_null > 0:
                pct = n_null / n_rows * 100
                insights.append(f"{n_null:,} values are missing ({pct:.1f}%).")
            return AnalysisResult(
                answer=f"The column {column} has **{non_null:,}** non-null values out of **{n_rows:,}** rows.",
                insights=insights,
                follow_ups=["How many rows total?", "Are there missing values?"],
                code=f"df['{column}'].count()  # → {non_null}",
            )
        return AnalysisResult(
            answer=f"Your dataset has **{n_rows:,} rows** and **{n_cols:,} columns**.",
            insights=[],
            follow_ups=["What are the column names?", "Are there missing values?", "Describe the data"],
            code=f"df.shape  # → ({n_rows}, {n_cols})",
        )

    @staticmethod
    def _analyze_std(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce")
            if series.isna().all():
                return AnalysisResult(answer=f"'{column}' is not numeric.", insights=[], follow_ups=[])
            std_val = series.std()
            mean_val = series.mean()
            cv = std_val / (abs(mean_val) + 1e-9) * 100
            insights = []
            if cv > 100:
                insights.append(f"The coefficient of variation is {cv:.1f}% — very high variability.")
            elif cv > 50:
                insights.append(f"The coefficient of variation is {cv:.1f}% — moderately high variability.")
            return AnalysisResult(
                answer=f"The standard deviation of {column} is **{_format_number(std_val)}**.",
                insights=insights,
                follow_ups=[f"What is the mean of {column}?", "Are there outliers?"],
                code=f"df['{column}'].std()  # → {_format_number(std_val)}",
            )
        else:
            numeric_cols = df.select_dtypes(include="number").columns
            results = [f"  • {col}: **{_format_number(df[col].std())}**" for col in numeric_cols]
            return AnalysisResult(answer="Standard deviations:\n\n" + "\n".join(results), insights=[], follow_ups=[])

    @staticmethod
    def _analyze_unique(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            n_unique = df[column].nunique()
            n_rows = len(df)
            insights = []
            if n_unique == n_rows:
                insights.append("Every value is unique — this column could be an ID or key.")
            elif n_unique <= 10:
                vals = df[column].value_counts().head(10)
                val_str = ", ".join(f"{v} ({c})" for v, c in vals.items())
                insights.append(f"Values: {val_str}")
            return AnalysisResult(
                answer=f"The column {column} has **{n_unique:,}** unique values.",
                insights=insights,
                follow_ups=[f"Show value counts of {column}", "How many rows?"],
                code=f"df['{column}'].nunique()  # → {n_unique}",
            )
        else:
            results = [f"  • {col}: **{df[col].nunique():,}** unique" for col in df.columns]
            return AnalysisResult(
                answer="Unique value counts per column:\n\n" + "\n".join(results),
                insights=[], follow_ups=[],
            )

    @staticmethod
    def _analyze_mode(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            mode_val = df[column].mode()
            if len(mode_val) == 0:
                return AnalysisResult(answer=f"No mode found for {column}.", insights=[], follow_ups=[])
            mode_v = mode_val.iloc[0]
            count = int((df[column] == mode_v).sum())
            pct = count / len(df) * 100
            return AnalysisResult(
                answer=f"The most common value of {column} is **{mode_v}** (appears {count:,} times, {pct:.1f}%).",
                insights=[],
                follow_ups=[f"Show value counts of {column}", f"How many unique values in {column}?"],
                code=f"df['{column}'].mode()[0]  # → {mode_v}",
            )
        return AnalysisResult(answer="Specify a column to find the mode.", insights=[], follow_ups=[])

    @staticmethod
    def _analyze_nulls(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            n_null = int(df[column].isna().sum())
            n_rows = len(df)
            if n_null == 0:
                return AnalysisResult(
                    answer=f"No missing values in {column} — all **{n_rows:,}** rows have data. ✓",
                    insights=[], follow_ups=["Are there duplicates?", "Describe the data"],
                )
            pct = n_null / n_rows * 100
            return AnalysisResult(
                answer=f"The column {column} has **{n_null:,}** missing values ({pct:.1f}% of rows).",
                insights=[
                    f"{'High' if pct > 30 else 'Moderate' if pct > 10 else 'Low'} missingness — "
                    f"consider {'dropping this column' if pct > 50 else 'imputation or filtering'}."
                ],
                follow_ups=["Show all missing value counts", "Describe the data"],
                code=f"df['{column}'].isna().sum()  # → {n_null}",
            )
        else:
            null_counts = df.isna().sum()
            total_nulls = int(null_counts.sum())
            if total_nulls == 0:
                return AnalysisResult(
                    answer=f"No missing values anywhere in the dataset ({len(df):,} rows × {len(df.columns):,} columns). ✓",
                    insights=["Your data is complete — no imputation needed."],
                    follow_ups=["Are there duplicates?", "Describe the data"],
                )
            results = []
            for col in null_counts[null_counts > 0].sort_values(ascending=False).index:
                cnt = int(null_counts[col])
                pct = cnt / len(df) * 100
                results.append(f"  • {col}: **{cnt:,}** missing ({pct:.1f}%)")
            return AnalysisResult(
                answer=f"Found **{total_nulls:,}** missing values across the dataset:\n\n" + "\n".join(results),
                insights=[],
                follow_ups=["Describe the data", "Are there duplicates?"],
                code="df.isna().sum()",
            )

    @staticmethod
    def _analyze_duplicates(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        n_dups = int(df.duplicated().sum())
        n_rows = len(df)
        if n_dups == 0:
            return AnalysisResult(
                answer=f"No duplicate rows found in the dataset ({n_rows:,} rows, all unique). ✓",
                insights=[], follow_ups=["Are there missing values?"],
            )
        pct = n_dups / n_rows * 100
        return AnalysisResult(
            answer=f"Found **{n_dups:,}** duplicate rows ({pct:.1f}% of data).",
            insights=["Consider running `df.drop_duplicates()` to clean the dataset."],
            follow_ups=["Remove duplicates", "How many rows?"],
            code=f"df.duplicated().sum()  # → {n_dups}",
        )

    @staticmethod
    def _analyze_correlation(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        numeric_df = df.select_dtypes(include="number")
        if numeric_df.shape[1] < 2:
            return AnalysisResult(
                answer="Need at least 2 numeric columns to compute correlations.",
                insights=[], follow_ups=[],
            )
        corr = numeric_df.corr()
        # Find top correlations (excluding self-correlations)
        pairs = []
        seen = set()
        for i in range(len(corr)):
            for j in range(i + 1, len(corr)):
                c1, c2 = corr.columns[i], corr.columns[j]
                r = corr.iloc[i, j]
                if abs(r) > 0.3:
                    pairs.append((c1, c2, r))
                    seen.add((c1, c2))
        pairs.sort(key=lambda x: abs(x[2]), reverse=True)

        if not pairs:
            return AnalysisResult(
                answer="No strong correlations found between numeric columns (all |r| < 0.3).",
                insights=["The features appear relatively independent."],
                follow_ups=["Describe the data"],
            )

        results = []
        for c1, c2, r in pairs[:8]:
            strength = "strong" if abs(r) > 0.7 else "moderate"
            direction = "positive" if r > 0 else "negative"
            results.append(f"  • {c1} ↔ {c2}: **r = {r:.3f}** ({strength} {direction})")

        insights = []
        strong = [p for p in pairs if abs(p[2]) > 0.7]
        if strong:
            insights.append(
                f"{len(strong)} pair(s) have strong correlation (|r| > 0.7) — "
                f"watch for multicollinearity if using these as features."
            )

        return AnalysisResult(
            answer="Notable correlations in your data:\n\n" + "\n".join(results),
            insights=insights,
            follow_ups=["Describe the data", "Are there outliers?"],
            code="df.select_dtypes(include='number').corr()",
        )

    @staticmethod
    def _analyze_value_counts(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            vc = df[column].value_counts().head(10)
            total = len(df)
            results = []
            for val, cnt in vc.items():
                pct = cnt / total * 100
                results.append(f"  • {val}: **{cnt:,}** ({pct:.1f}%)")
            n_unique = df[column].nunique()
            extra = ""
            if n_unique > 10:
                extra = f"\n\n(Showing top 10 of {n_unique:,} unique values)"
            return AnalysisResult(
                answer=f"Value distribution for {column}:\n\n" + "\n".join(results) + extra,
                insights=[],
                follow_ups=[f"How many unique values in {column}?", f"What is the mode of {column}?"],
                code=f"df['{column}'].value_counts().head(10)",
            )
        return AnalysisResult(
            answer="Specify a column to see its value counts.",
            insights=[f"Available columns: {', '.join(df.columns[:10])}"],
            follow_ups=[],
        )

    @staticmethod
    def _analyze_outliers(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce").dropna()
            if len(series) == 0:
                return AnalysisResult(answer=f"'{column}' has no numeric data.", insights=[], follow_ups=[])
            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            outliers = series[(series < lower) | (series > upper)]
            n_out = len(outliers)

            if n_out == 0:
                return AnalysisResult(
                    answer=f"No outliers detected in {column} using the IQR method. ✓",
                    insights=[f"All values fall within [{_format_number(lower)}, {_format_number(upper)}]."],
                    follow_ups=[f"What is the distribution of {column}?"],
                )

            pct = n_out / len(series) * 100
            insights = []
            low_out = series[series < lower]
            high_out = series[series > upper]
            if len(low_out) > 0:
                insights.append(f"{len(low_out)} low-side outlier(s) below {_format_number(lower)}")
            if len(high_out) > 0:
                insights.append(f"{len(high_out)} high-side outlier(s) above {_format_number(upper)}")
            insights.append(f"IQR fence: [{_format_number(lower)}, {_format_number(upper)}]")

            return AnalysisResult(
                answer=f"Found **{n_out:,}** outlier(s) in {column} ({pct:.1f}% of data).",
                insights=insights,
                follow_ups=[f"What is the max of {column}?", f"Describe {column}", "Show correlations"],
            )
        else:
            # Check all numeric columns
            numeric_cols = df.select_dtypes(include="number").columns
            results = []
            for col in numeric_cols:
                s = df[col].dropna()
                if len(s) == 0:
                    continue
                q1, q3 = s.quantile(0.25), s.quantile(0.75)
                iqr = q3 - q1
                n_out = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
                if n_out > 0:
                    results.append(f"  • {col}: **{n_out:,}** outlier(s)")
            if not results:
                return AnalysisResult(answer="No outliers detected in any numeric column. ✓", insights=[], follow_ups=[])
            return AnalysisResult(
                answer="Outliers detected (IQR method):\n\n" + "\n".join(results),
                insights=[], follow_ups=["Describe the data"],
            )

    @staticmethod
    def _analyze_distribution(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        if column and column in df.columns:
            series = pd.to_numeric(df[column], errors="coerce").dropna()
            if len(series) == 0:
                return AnalysisResult(answer=f"'{column}' has no numeric data.", insights=[], follow_ups=[])
            stats = {
                "Min": series.min(), "Q1 (25%)": series.quantile(0.25),
                "Median": series.median(), "Mean": series.mean(),
                "Q3 (75%)": series.quantile(0.75), "Max": series.max(),
                "Std Dev": series.std(),
            }
            results = [f"  • {k}: **{_format_number(v)}**" for k, v in stats.items()]
            insights = []
            skewness = series.skew()
            if abs(skewness) > 1:
                direction = "right" if skewness > 0 else "left"
                insights.append(f"The distribution is heavily skewed to the {direction} (skewness = {skewness:.2f}).")
            elif abs(skewness) > 0.5:
                direction = "right" if skewness > 0 else "left"
                insights.append(f"Moderate {direction} skew (skewness = {skewness:.2f}).")
            else:
                insights.append(f"The distribution is approximately symmetric (skewness = {skewness:.2f}).")

            return AnalysisResult(
                answer=f"Distribution of {column}:\n\n" + "\n".join(results),
                insights=insights,
                follow_ups=[f"Are there outliers in {column}?", "Show correlations"],
                code=f"df['{column}'].describe()",
            )
        return DataAnalyzer._analyze_describe(df, column, prompt)

    @staticmethod
    def _analyze_describe(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        n_rows, n_cols = df.shape
        numeric_cols = df.select_dtypes(include="number").columns
        cat_cols = df.select_dtypes(exclude="number").columns

        lines = [
            f"**Dataset:** {n_rows:,} rows × {n_cols:,} columns",
            f"**Numeric columns ({len(numeric_cols)}):** {', '.join(numeric_cols[:8])}{'...' if len(numeric_cols) > 8 else ''}",
        ]
        if len(cat_cols) > 0:
            lines.append(f"**Categorical columns ({len(cat_cols)}):** {', '.join(cat_cols[:8])}")

        lines.append("")

        if len(numeric_cols) > 0:
            lines.append("**Quick Stats (numeric):**")
            for col in numeric_cols[:6]:
                s = df[col]
                lines.append(
                    f"  • {col}: mean={_format_number(s.mean())}, "
                    f"std={_format_number(s.std())}, "
                    f"range=[{_format_number(s.min())} – {_format_number(s.max())}]"
                )

        insights = []
        total_nulls = int(df.isna().sum().sum())
        if total_nulls > 0:
            insights.append(f"{total_nulls:,} total missing values across the dataset.")
        n_dups = int(df.duplicated().sum())
        if n_dups > 0:
            insights.append(f"{n_dups:,} duplicate rows detected.")
        if total_nulls == 0 and n_dups == 0:
            insights.append("Data quality looks good — no missing values or duplicates. ✓")

        return AnalysisResult(
            answer="\n".join(lines),
            insights=insights,
            follow_ups=["Are there outliers?", "Show correlations", "What are the data types?"],
            code="df.describe()",
        )

    @staticmethod
    def _analyze_shape(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        n_rows, n_cols = df.shape
        return AnalysisResult(
            answer=f"Your dataset has **{n_rows:,} rows** and **{n_cols:,} columns**.",
            insights=[f"Columns: {', '.join(df.columns)}"],
            follow_ups=["Describe the data", "Are there missing values?"],
            code=f"df.shape  # → ({n_rows}, {n_cols})",
        )

    @staticmethod
    def _analyze_dtypes(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        results = [f"  • {col}: **{dtype}**" for col, dtype in df.dtypes.items()]
        return AnalysisResult(
            answer="Column data types:\n\n" + "\n".join(results),
            insights=[], follow_ups=["Describe the data", "How many rows?"],
            code="df.dtypes",
        )

    @staticmethod
    def _analyze_head(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        head_str = df.head(5).to_string(index=False)
        return AnalysisResult(
            answer=f"First 5 rows of your data:\n\n```\n{head_str}\n```",
            insights=[f"Dataset has {len(df):,} rows × {len(df.columns):,} columns total."],
            follow_ups=["Describe the data", "Are there missing values?"],
            code="df.head(5)",
        )

    @staticmethod
    def _analyze_overview(df: pd.DataFrame, column: Optional[str], prompt: str) -> AnalysisResult:
        return DataAnalyzer._analyze_describe(df, column, prompt)
