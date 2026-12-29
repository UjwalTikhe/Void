from __future__ import annotations
from app.knowledge.catalogue import AlgorithmEntry
from app.engines.intent_parser.schemas import IntentModel
from app.engines.quality_fairness.schemas import QualityReportModel
from app.engines.preprocessing.schemas import PreprocessingPlan

PRIORITY_WEIGHTS: dict[str, dict[str, float]] = {
    "balanced": {"accuracy": 0.25, "interpretability": 0.25, "speed": 0.25, "robustness": 0.25},
    "interpretability": {"accuracy": 0.15, "interpretability": 0.45, "speed": 0.10, "robustness": 0.30},
    "accuracy": {"accuracy": 0.50, "interpretability": 0.10, "speed": 0.15, "robustness": 0.25},
    "speed": {"accuracy": 0.20, "interpretability": 0.10, "speed": 0.50, "robustness": 0.20},
    "robustness": {"accuracy": 0.20, "interpretability": 0.10, "speed": 0.15, "robustness": 0.55},
}

SPEED_SCORES = {"fast": 90.0, "medium": 60.0, "slow": 30.0}
ENSEMBLE_BONUS = 8.0
CAPABLE_BONUS = 4.0
ENSEMBLES = {"random_forest_classifier", "random_forest_regressor",
             "gradient_boosting_classifier", "gradient_boosting_regressor"}
CAPABLE = {"svm_classifier", "mlp_classifier"}


def supports_problem(algorithm: AlgorithmEntry, problem_type: str) -> bool:
    if problem_type == "time_series":
        return any(t.startswith("time_series") for t in algorithm.task_types)
    return problem_type in algorithm.task_types


def _components(algorithm: AlgorithmEntry) -> dict[str, float]:
    accuracy = 40.0 + (5 - algorithm.interpretability) * 12.0
    if algorithm.id in ENSEMBLES:
        accuracy += ENSEMBLE_BONUS
    elif algorithm.id in CAPABLE:
        accuracy += CAPABLE_BONUS
    robustness = 40.0
    if algorithm.robust_to_outliers:
        robustness += 15.0
    if algorithm.robust_to_imbalance:
        robustness += 15.0
    if algorithm.handles_multicollinearity:
        robustness += 15.0
    return {
        "interpretability": algorithm.interpretability * 20.0,
        "speed": SPEED_SCORES.get(algorithm.training_speed, 60.0),
        "accuracy": min(accuracy, 100.0),
        "robustness": robustness,
    }


def score_algorithm(
    algorithm: AlgorithmEntry,
    intent: IntentModel,
    profile,
    quality_report: QualityReportModel,
    plan_actions: set[str],
    weights: dict[str, float] | None = None,
) -> tuple[float, list[str], list[str]]:
    weights = weights or PRIORITY_WEIGHTS.get(intent.priority, PRIORITY_WEIGHTS["balanced"])
    components = _components(algorithm)
    score = sum(components[k] * w for k, w in weights.items())

    reasons: list[str] = []
    penalties: list[str] = []

    top_dim = max(weights, key=lambda k: components[k] * weights[k])
    reasons.append(_dimension_reason(algorithm, top_dim, components[top_dim]))

    if profile is not None:
        row_count = profile.row_count
        if row_count < algorithm.min_rows_recommended:
            score -= 15.0
            penalties.append(
                f"Needs at least ~{algorithm.min_rows_recommended} rows; this dataset has {row_count}.")
        elif row_count >= algorithm.min_rows_recommended * 10:
            score += 5.0
            reasons.append(f"Dataset size ({row_count} rows) is more than sufficient.")

        cat_cols = sum(1 for c in profile.columns if c.inferred_semantic_type == "categorical")
        if cat_cols:
            if algorithm.handles_categorical == "native":
                score += 5.0
                reasons.append("Handles categorical features natively.")
            elif algorithm.handles_categorical == "no":
                score -= 10.0
                penalties.append(f"Cannot use the {cat_cols} categorical columns directly; encoding is mandatory.")
            else:
                score -= 3.0
                penalties.append("Requires categorical columns to be encoded first.")

    if quality_report is not None:
        issue_slugs = {i.check for i in quality_report.issues}
        if "class_imbalance" in issue_slugs and not algorithm.robust_to_imbalance:
            score -= 10.0
            penalties.append("Sensitive to the class imbalance detected in the target.")
        if "outliers" in issue_slugs and not algorithm.robust_to_outliers:
            score -= 8.0
            penalties.append("Sensitive to the outliers detected in the data.")
        if "multicollinearity" in issue_slugs and not algorithm.handles_multicollinearity:
            score -= 8.0
            penalties.append("Struggles with the correlated feature pairs detected.")

    if algorithm.needs_feature_scaling and "scaling" not in plan_actions:
        score -= 5.0
        penalties.append("Needs feature scaling, which is not in the current preprocessing plan.")

    return round(max(0.0, min(100.0, score)), 1), reasons, penalties


def _dimension_reason(algorithm: AlgorithmEntry, dimension: str, value: float) -> str:
    if dimension == "interpretability":
        return f"Highly interpretable (score {algorithm.interpretability}/5): {algorithm.strengths[0]}."
    if dimension == "speed":
        return f"{algorithm.training_speed.capitalize()} to train, suiting fast iteration."
    if dimension == "robustness":
        return "Robust to messy data (outliers, imbalance or correlated features)."
    return f"Strong predictive capacity: {algorithm.strengths[0]}."
