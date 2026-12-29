from __future__ import annotations
from app.db.repositories.profile_repository import DatasetProfileModel
from app.engines.target_detection.schemas import TargetCandidate, TargetDetectionResult

# Strong name signals that a column is the outcome of interest.
STRONG_NAME_SIGNALS = {
    "target", "label", "churn", "outcome", "class", "prediction",
    "attrition", "default", "fraud", "convert", "subscribed", "response",
}

# Softer signals worth a smaller bonus.
SOFT_NAME_SIGNALS = {
    "price", "cost", "amount", "revenue", "sales", "income", "value",
    "score", "rating", "quantity", "profit", "loss", "yield", "rate",
}

STRONG_NAME_BONUS = 40.0
SOFT_NAME_BONUS = 30.0

SUGGEST_THRESHOLD = 45.0


class TargetDetectionService:
    def detect(self, profile: DatasetProfileModel) -> TargetDetectionResult:
        candidates: list[TargetCandidate] = []
        row_count = profile.row_count

        for col in profile.columns:
            score, reasons, problem_type = self._score_column(col, row_count)
            if score is None:
                continue
            candidates.append(TargetCandidate(
                column=col.name, problem_type=problem_type, score=round(score, 1), reasons=reasons
            ))

        candidates.sort(key=lambda c: c.score, reverse=True)
        suggested = candidates[0] if candidates and candidates[0].score >= SUGGEST_THRESHOLD else None
        return TargetDetectionResult(
            dataset_id=profile.dataset_id,
            candidates=candidates,
            suggested_target=suggested.column if suggested else None,
            suggested_problem_type=suggested.problem_type if suggested else None,
        )

    def _score_column(self, col, row_count: float):
        """Return (score, reasons, problem_type) or (None, ...) for unusable columns."""
        reasons = []
        semantic = col.inferred_semantic_type
        unique = col.unique_count
        name = col.name.lower()

        # Hard exclusions
        if semantic in ("id", "text", "datetime"):
            return None, [], None
        # Near-unique categorical-like columns behave as identifiers; a continuous
        # numeric target is legitimately near-unique, so skip this rule for numerical.
        if semantic != "numerical" and row_count and unique >= 0.95 * row_count and unique > 50:
            return None, [], None
        if col.missing_percentage > 30:
            return None, [], None  # mostly missing -> unreliable target

        if semantic == "boolean":
            base, problem_type = 40.0, "binary_classification"
            reasons.append("binary outcome (two classes)")
        elif semantic == "categorical":
            if unique < 2:
                return None, [], None
            if unique == 2:
                base, problem_type = 40.0, "binary_classification"
                reasons.append("two distinct classes")
            elif unique <= 10:
                base, problem_type = 25.0, "multiclass_classification"
                reasons.append(f"{unique} classes (multiclass)")
            else:
                base, problem_type = 5.0, "multiclass_classification"
                reasons.append(f"{unique} classes is high for a multiclass target")
        elif semantic == "numerical":
            problem_type = "regression"
            if unique > 10:
                base = 20.0
                reasons.append("continuous numeric values (regression)")
            else:
                base = 12.0
                reasons.append(f"only {unique} distinct values for a numeric column")
        else:
            return None, [], None

        score = base

        # Name heuristics are the strongest signal that a column is the outcome.
        tokens = set(t for t in name.replace("_", " ").split() if t)
        if tokens & STRONG_NAME_SIGNALS or name in STRONG_NAME_SIGNALS:
            score += STRONG_NAME_BONUS
            reasons.append("name strongly suggests an outcome column")
        elif tokens & SOFT_NAME_SIGNALS:
            score += SOFT_NAME_BONUS
            reasons.append("name suggests a measurable outcome")

        # Cardinality fit for classification
        if problem_type in ("binary_classification", "multiclass_classification") and 2 <= unique <= 10:
            score += 5
            reasons.append("class count is well suited for classification")

        # Data quality drag
        if col.missing_percentage > 5:
            score -= 10
            reasons.append(f"elevated missingness ({col.missing_percentage:.1f}%) lowers confidence")

        return score, reasons, problem_type
