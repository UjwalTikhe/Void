"""Stage 5 - re-rank: order retrieved knowledge against the actual dataset."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.text import STOPWORDS, keywords, normalise
from app.rag.schemas import RAGChunk

# Adjustments live in the same 0..1 space as the normalised hybrid score, and
# are capped so a dataset hint can promote a chunk but never bury a direct hit.
MAX_ADJUSTMENT = 0.6
PROBLEM_BOOST = 0.2
RECOMMENDED_BOOST = 0.18
ISSUE_BOOST = 0.12
ISSUE_BOOST_CAP = 0.36
TARGET_BOOST = 0.05
# An exception the user's own data triggers is the reason OKF exists, so it
# outranks a passage that merely resembles the question.
ACTIVE_EXCEPTION_BOOST = 0.4
MISMATCH_PENALTY = 0.35
QUERY_BOOST = 0.05
# A passage named after the thing being asked about beats a long generic
# section that happens to repeat the query words.
NAME_BOOST = 0.3
# Six slots filled by three algorithms twice over answers less than six topics.
DUPLICATE_TOPIC_PENALTY = 0.15

_ISSUE_WORDS = (
    "missing", "skew", "outlier", "duplicate", "cardinality", "imbalan",
    "leak", "constant", "collinear", "correlat", "zero", "sparse",
)


@dataclass(frozen=True)
class DatasetSignals:
    """What the profile and the analysis actually observed about this dataset."""

    problem_type: str = ""
    target_name: str = ""
    target_kind: str = ""
    row_count: int = 0
    column_count: int = 0
    feature_count: int = 0
    missing_percentage: float = 0.0
    max_column_missing_percentage: float = 0.0
    duplicate_percentage: float = 0.0
    has_high_skewness: bool = False
    max_abs_skewness: float | None = None
    has_high_cardinality: bool = False
    max_category_count: int = 0
    has_class_imbalance: bool = False
    has_outliers: bool = False
    max_outlier_percentage: float | None = None
    has_multicollinearity: bool = False
    max_abs_correlation: float | None = None
    has_datetime: bool = False
    has_text: bool = False
    sensitive_attributes: tuple[str, ...] = ()
    issue_terms: tuple[str, ...] = ()
    recommended: tuple[str, ...] = ()
    known: bool = False

    @classmethod
    def from_sources(cls, profile: Any = None, analysis: Any = None) -> DatasetSignals:
        """Read the stored profile and analysis without assuming either exists."""
        if profile is None and analysis is None:
            return cls()

        target = ""
        problem = ""
        issues: list[str] = []
        recommended: list[str] = []
        sensitive: list[str] = []
        if analysis is not None and getattr(analysis, "status", "") == "completed":
            target = getattr(analysis, "target_column", None) or getattr(analysis, "suggested_target", "") or ""
            problem = getattr(analysis, "problem_type", None) or getattr(analysis, "suggested_problem_type", "") or ""
            for item in getattr(analysis, "problems", []) or []:
                issues.append(str(getattr(item, "title", "")))
            for rec in getattr(analysis, "recommendations", []) or []:
                recommended.append(str(getattr(rec, "name", "")))
            quality = getattr(analysis, "quality", None) or {}
            if isinstance(quality, dict):
                sensitive = [str(a) for a in (quality.get("sensitive_attributes") or [])]

        row_count = int(getattr(profile, "row_count", 0) or 0)
        column_count = int(getattr(profile, "column_count", 0) or 0)
        columns = list(getattr(profile, "columns", []) or []) if profile is not None else []
        target_kind = ""
        skew = False
        max_abs_skew: float | None = None
        cardinality = False
        max_cat_count = 0
        max_col_miss = 0.0
        max_outlier_pct: float | None = None
        issue_norm = normalise(" ".join(issues))
        imbalance = "imbalan" in issue_norm
        has_outliers = "outlier" in issue_norm
        has_multicollinearity = "collinear" in issue_norm or "multicollinear" in issue_norm

        for column in columns:
            col_miss = float(getattr(column, "missing_percentage", 0.0) or 0.0)
            if col_miss > max_col_miss:
                max_col_miss = col_miss
            stats = getattr(column, "numerical_stats", None)
            if stats is not None:
                raw_skew = getattr(stats, "skewness", None)
                if raw_skew is not None:
                    abs_skew = abs(float(raw_skew))
                    max_abs_skew = abs_skew if max_abs_skew is None else max(max_abs_skew, abs_skew)
                    if abs_skew > 1.5:
                        skew = True
                if row_count > 0:
                    outlier_count = int(getattr(stats, "outlier_count", 0) or 0)
                    out_pct = (outlier_count / row_count) * 100.0
                    max_outlier_pct = out_pct if max_outlier_pct is None else max(max_outlier_pct, out_pct)
                    if out_pct >= 5.0:
                        has_outliers = True
            categorical = getattr(column, "categorical_stats", None)
            if categorical is not None:
                cat_count = int(getattr(categorical, "category_count", 0) or getattr(column, "unique_count", 0) or 0)
                if cat_count > max_cat_count:
                    max_cat_count = cat_count
                if getattr(categorical, "is_high_cardinality", False):
                    cardinality = True
            if target and getattr(column, "name", "") == target:
                target_kind = getattr(column, "inferred_semantic_type", "") or ""
                if categorical is not None:
                    top = getattr(categorical, "top_categories", []) or []
                    if len(top) >= 2 and float(top[0].get("percentage", 0.0)) > 90.0:
                        imbalance = True

        max_abs_corr: float | None = None
        corr_matrix = getattr(profile, "correlation_matrix", None) if profile is not None else None
        if isinstance(corr_matrix, dict) and corr_matrix:
            for c1, row in corr_matrix.items():
                if not isinstance(row, dict):
                    continue
                for c2, val in row.items():
                    if c1 == c2 or val is None:
                        continue
                    try:
                        abs_r = abs(float(val))
                    except (TypeError, ValueError):
                        continue
                    max_abs_corr = abs_r if max_abs_corr is None else max(max_abs_corr, abs_r)
            if max_abs_corr is not None and max_abs_corr >= 0.90:
                has_multicollinearity = True

        terms = tuple(
            word for word in issue_norm.split()
            if any(word.startswith(issue) for issue in _ISSUE_WORDS)
        )
        feature_count = max(0, column_count - (1 if target else 0))

        return cls(
            problem_type=problem,
            target_name=target,
            target_kind=target_kind,
            row_count=row_count,
            column_count=column_count,
            feature_count=feature_count,
            missing_percentage=float(getattr(profile, "missing_cells_percentage", 0.0) or 0.0),
            max_column_missing_percentage=max_col_miss,
            duplicate_percentage=float(getattr(profile, "duplicate_percentage", 0.0) or 0.0),
            has_high_skewness=skew,
            max_abs_skewness=max_abs_skew,
            has_high_cardinality=cardinality,
            max_category_count=max_cat_count,
            has_class_imbalance=imbalance,
            has_outliers=has_outliers,
            max_outlier_percentage=max_outlier_pct,
            has_multicollinearity=has_multicollinearity,
            max_abs_correlation=max_abs_corr,
            has_datetime=bool(getattr(profile, "datetime_count", 0)),
            has_text=bool(getattr(profile, "text_count", 0)),
            sensitive_attributes=tuple(sensitive),
            issue_terms=tuple(dict.fromkeys(terms)),
            recommended=tuple(name for name in recommended if name),
            known=profile is not None or bool(problem or target),
        )

    def okf_context(self, *, preserve_unknown: bool = False) -> dict[str, Any]:
        """The shape the OKF exception evaluator reads.

        When ``preserve_unknown=True``, unmeasured signals remain ``None`` for
        three-valued applicability evaluation; default ``False`` preserves
        legacy numeric/boolean defaults expected by existing callers.
        """
        if not preserve_unknown:
            ctx: dict[str, Any] = {
                "missing_percentage": self.missing_percentage,
                "max_column_missing_percentage": self.max_column_missing_percentage,
                "duplicate_percentage": self.duplicate_percentage,
                "row_count": self.row_count,
                "column_count": self.column_count,
                "feature_count": self.feature_count,
                "has_high_skewness": self.has_high_skewness,
                "max_abs_skewness": self.max_abs_skewness,
                "has_high_cardinality": self.has_high_cardinality,
                "max_category_count": self.max_category_count,
                "has_class_imbalance": self.has_class_imbalance,
                "has_outliers": self.has_outliers,
                "max_outlier_percentage": self.max_outlier_percentage,
                "has_multicollinearity": self.has_multicollinearity,
                "max_abs_correlation": self.max_abs_correlation,
                "has_datetime": self.has_datetime,
                "has_text": self.has_text,
                "problem_type": self.problem_type,
                "target_name": self.target_name,
                "recommended": list(self.recommended),
            }
            if self.sensitive_attributes:
                ctx["has_sensitive_attributes"] = True
                ctx["sensitive_attributes"] = list(self.sensitive_attributes)
            return ctx

        ctx = {
            "missing_percentage": self.missing_percentage if self.known else None,
            "max_column_missing_percentage": self.max_column_missing_percentage if self.known else None,
            "duplicate_percentage": self.duplicate_percentage if self.known else None,
            "row_count": self.row_count if self.known else None,
            "column_count": self.column_count if self.known else None,
            "feature_count": self.feature_count if self.known else None,
            "has_high_skewness": self.has_high_skewness if (self.known and self.max_abs_skewness is not None) else None,
            "max_abs_skewness": self.max_abs_skewness,
            "has_high_cardinality": self.has_high_cardinality if self.known else None,
            "max_category_count": self.max_category_count if self.known else None,
            "has_class_imbalance": self.has_class_imbalance if self.known else None,
            "has_outliers": self.has_outliers if (self.has_outliers or (self.known and self.max_outlier_percentage is not None)) else None,
            "max_outlier_percentage": self.max_outlier_percentage,
            "has_multicollinearity": (
                self.has_multicollinearity
                if (self.has_multicollinearity or (self.known and self.max_abs_correlation is not None))
                else None
            ),
            "max_abs_correlation": self.max_abs_correlation,
            "has_datetime": self.has_datetime if self.known else None,
            "has_text": self.has_text if self.known else None,
            "problem_type": self.problem_type or None,
            "target_name": self.target_name or None,
            "recommended": list(self.recommended),
        }
        if self.sensitive_attributes:
            ctx["has_sensitive_attributes"] = True
            ctx["sensitive_attributes"] = list(self.sensitive_attributes)
        return ctx


@dataclass
class _Adjustment:
    total: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def add(self, amount: float, reason: str) -> None:
        self.total += amount
        self.reasons.append(reason)


def _mismatches(text: str, signals: DatasetSignals) -> list[tuple[str, str]]:
    """Knowledge about data this dataset does not contain."""
    penalties: list[tuple[str, str]] = []
    if not signals.has_datetime and any(
        term in text for term in ("time series", "forecast", "arima", "prophet", "seasonal")
    ):
        penalties.append(("no datetime column in this dataset", "time-series guidance"))
    if not signals.has_text and any(
        term in text for term in ("natural language", "tokeniz", "text classif", "word embedding")
    ):
        penalties.append(("no text column in this dataset", "text-modelling guidance"))
    if 0 < signals.row_count < 1000 and any(
        term in text for term in ("deep learning", "neural network", "tensorflow", "pytorch")
    ):
        penalties.append((f"only {signals.row_count} rows", "deep-learning guidance"))
    if not signals.has_class_imbalance and any(
        term in text for term in ("smote", "oversampl", "class imbalance", "imbalanced")
    ):
        penalties.append(("no class imbalance observed", "imbalance guidance"))
    return penalties


def rerank(chunks: list[RAGChunk], signals: DatasetSignals, query: str = "") -> list[RAGChunk]:
    """Promote knowledge that fits this dataset, demote knowledge that cannot.

    Purely arithmetic: no model call, so the ordering is reproducible and can be
    explained back to the user through ``metadata['rerank_reasons']``.
    """
    if not chunks:
        return []

    top = max(chunk.score for chunk in chunks) or 1.0
    problem = normalise(signals.problem_type)
    query_terms = {word for word in normalise(query).split() if word not in STOPWORDS}
    ranked: list[tuple[float, str, RAGChunk]] = []
    seen_topics: dict[str, int] = {}

    for chunk in chunks:
        text = normalise(chunk.content)
        name_terms = set(keywords(" ".join(
            str(chunk.metadata.get(key, "")) for key in ("name", "title", "heading")
        )))
        adjustment = _Adjustment()

        topic = normalise(str(
            chunk.metadata.get("name")
            or chunk.metadata.get("title")
            or chunk.metadata.get("section")
            or ""
        ))
        if topic:
            repeats = seen_topics.get(topic, 0)
            if repeats:
                adjustment.add(
                    -DUPLICATE_TOPIC_PENALTY * repeats,
                    "another passage already covers this topic",
                )
            seen_topics[topic] = repeats + 1

        # Every word of the name must be asked about. Sharing one word is not
        # enough: "missing value imputation" is not an answer to "what is a p-value".
        if name_terms and name_terms <= query_terms:
            adjustment.add(NAME_BOOST, "is named after what the question asks about")

        if problem and problem in text:
            adjustment.add(PROBLEM_BOOST, f"matches the detected problem type ({signals.problem_type})")

        for name in signals.recommended:
            if normalise(name) in text:
                adjustment.add(RECOMMENDED_BOOST, f"covers the recommended approach {name}")
                break

        issue_boost = 0.0
        for term in signals.issue_terms:
            if term in text and issue_boost < ISSUE_BOOST_CAP:
                issue_boost += ISSUE_BOOST
                adjustment.add(ISSUE_BOOST, f"addresses an observed data problem ({term})")

        if signals.target_kind and signals.target_kind in text:
            adjustment.add(TARGET_BOOST, f"concerns {signals.target_kind} targets")

        if chunk.metadata.get("active_violations"):
            adjustment.add(ACTIVE_EXCEPTION_BOOST, "an exception is triggered by this dataset")

        for reason, label in _mismatches(text, signals):
            adjustment.add(-MISMATCH_PENALTY, f"{label} does not apply: {reason}")

        if query_terms and query_terms.intersection(text.split()):
            adjustment.add(QUERY_BOOST, "shares wording with the question")

        adjustment.total = max(-MAX_ADJUSTMENT, min(MAX_ADJUSTMENT, adjustment.total))
        final = (chunk.score / top) + adjustment.total

        updated = chunk.model_copy()
        updated.metadata = {
            **chunk.metadata,
            "rerank_score": final,
            "rerank_reasons": adjustment.reasons,
        }
        ranked.append((final, chunk.id, updated))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [chunk for _, _, chunk in ranked]