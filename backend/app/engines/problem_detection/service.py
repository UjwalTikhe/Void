from __future__ import annotations
from app.db.repositories.profile_repository import DatasetProfileModel
from app.engines.quality_fairness.schemas import QualityReportModel
from app.engines.intent_parser.schemas import IntentModel
from app.engines.problem_detection.schemas import ProblemStatement

SEVERITY_RANK = {"critical": 3, "warning": 2, "info": 1}

# Maps a quality check slug to (problem slug, affects-stage, human template context).
CHECK_META = {
    "missing_values": ("missing_values", "preprocessing", "Missing values"),
    "duplicates": ("duplicates", "preprocessing", "Duplicate rows"),
    "outliers": ("outliers", "modeling", "Outliers"),
    "constant_column": ("constant_columns", "preprocessing", "Constant columns"),
    "leakage": ("leakage", "modeling", "Identifier / leakage columns"),
    "high_cardinality": ("high_cardinality", "preprocessing", "High-cardinality categories"),
    "class_imbalance": ("class_imbalance", "modeling", "Class imbalance"),
    "skewness": ("skewness", "preprocessing", "Skewed distributions"),
    "multicollinearity": ("multicollinearity", "modeling", "Multicollinearity"),
    "data_volume": ("data_volume", "modeling", "Dataset size"),
    "numeric_as_text": ("numeric_as_text", "preprocessing", "Numeric values stored as text"),
}

AFFECTS_TEXT = {
    "preprocessing": "preprocessing",
    "modeling": "model choice",
    "fairness": "fairness review",
    "evaluation": "evaluation",
    "all": "the whole pipeline",
}


class ProblemDetectionService:
    def detect(
        self,
        quality_report: QualityReportModel,
        profile: DatasetProfileModel,
        intent: IntentModel,
    ) -> list[ProblemStatement]:
        problems: list[ProblemStatement] = []
        problems.extend(self._from_quality_issues(quality_report))
        problems.extend(self._from_fairness(quality_report))
        problems.extend(self._from_intent(intent, quality_report))
        # Highest severity first, then name for stable ordering.
        problems.sort(key=lambda p: (-SEVERITY_RANK.get(p.severity, 0), p.problem_type))
        return problems

    def _from_quality_issues(self, report: QualityReportModel) -> list[ProblemStatement]:
        grouped: dict[str, list] = {}
        for issue in report.issues:
            grouped.setdefault(issue.check, []).append(issue)

        problems = []
        for check, issues in grouped.items():
            slug, affects, title = CHECK_META.get(check, (check, "all", check.replace("_", " ").title()))
            worst = max(issues, key=lambda i: SEVERITY_RANK.get(i.severity, 0))
            columns = sorted({c for i in issues for c in i.columns})
            if len(issues) == 1:
                description = issues[0].message
            else:
                description = (
                    f"{len(issues)} columns are affected by this issue. "
                    f"Most severe: {worst.message}"
                )
            problems.append(ProblemStatement(
                problem_type=slug,
                title=title,
                description=description,
                severity=worst.severity,
                evidence_columns=columns,
                affects=affects,
            ))
        return problems

    def _from_fairness(self, report: QualityReportModel) -> list[ProblemStatement]:
        problems = []
        outcome = [f for f in report.fairness if f.finding_type == "outcome"]
        if outcome:
            problems.append(ProblemStatement(
                problem_type="fairness_outcome_disparity",
                title="Outcome disparity across sensitive groups",
                description=" ".join(f.message for f in outcome),
                severity="warning",
                evidence_columns=[f.attribute for f in outcome],
                affects="fairness",
            ))
        representation = [f for f in report.fairness if f.finding_type == "representation"]
        if representation:
            problems.append(ProblemStatement(
                problem_type="fairness_group_representation",
                title="Small sensitive groups in the data",
                description=" ".join(f.message for f in representation),
                severity="info",
                evidence_columns=[f.attribute for f in representation],
                affects="fairness",
            ))
        return problems

    def _from_intent(self, intent: IntentModel, report: QualityReportModel) -> list[ProblemStatement]:
        problems = []
        if intent.priority == "interpretability" and report.row_count > 5000:
            problems.append(ProblemStatement(
                problem_type="interpretability_at_scale",
                title="Interpretability priority on a large dataset",
                description="You asked for an interpretable model on a large dataset. Highly "
                            "interpretable algorithms (linear models, single trees) may underfit at "
                            "this scale; a shallow ensemble or regularized linear model may be the "
                            "best compromise.",
                severity="info",
                affects="modeling",
            ))
        if intent.problem_type in ("binary_classification", "multiclass_classification") \
                and not intent.target_column:
            problems.append(ProblemStatement(
                problem_type="no_target_confirmed",
                title="No confirmed target column",
                description="A classification intent was expressed but no target column could be "
                            "confirmed from the data. The pipeline used the best automatic candidate; "
                            "verify it on the Target step.",
                severity="warning",
                affects="modeling",
            ))
        return problems
