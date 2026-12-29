from __future__ import annotations
from app.engines.intent_parser.schemas import IntentModel
from app.engines.quality_fairness.schemas import QualityReportModel
from app.engines.preprocessing.schemas import PreprocessingPlan
from app.engines.recommendation.service import RecommendationService
from app.engines.sensitivity.schemas import SensitivityResult, ScenarioResult

SCENARIO_PRIORITIES = {
    "interpretability_first": "interpretability",
    "accuracy_first": "accuracy",
    "speed_first": "speed",
    "robustness_first": "robustness",
}


def classify_stability(top_ids: list[str], names: dict[str, str]) -> tuple[str, str]:
    distinct = list(dict.fromkeys(top_ids))
    if len(distinct) == 1:
        name = names.get(distinct[0], distinct[0])
        return ("stable",
                f"{name} stays the top recommendation under every priority, "
                "so the choice is robust to how you weigh the trade-offs.")
    if len(distinct) == 2:
        return ("moderate",
                f"The top choice alternates between {names.get(distinct[0], distinct[0])} "
                f"and {names.get(distinct[1], distinct[1])} depending on priority. "
                "Both are defensible; pick based on what matters most to you.")
    return ("volatile",
            "Different priorities surface entirely different top models. "
            "Treat the recommendation as a shortlist to compare, not a single answer.")


class SensitivityService:
    def __init__(self, recommendation_service: RecommendationService | None = None):
        self.rec_service = recommendation_service or RecommendationService()

    def analyze(
        self,
        intent: IntentModel,
        profile,
        quality_report: QualityReportModel,
        plan: PreprocessingPlan,
        baseline_top_id: str,
        baseline_top_name: str,
    ) -> SensitivityResult:
        scenarios: list[ScenarioResult] = []
        names: dict[str, str] = {baseline_top_id: baseline_top_name}
        for scenario, priority in SCENARIO_PRIORITIES.items():
            shifted = intent.model_copy(update={"priority": priority})
            result = self.rec_service.recommend(shifted, profile, quality_report, plan, limit=1)
            if not result.recommendations:
                continue
            top = result.recommendations[0]
            names[top.algorithm_id] = top.name
            scenarios.append(ScenarioResult(scenario=scenario, priority=priority, top=top))

        stability, message = classify_stability(
            [s.top.algorithm_id for s in scenarios], names)
        return SensitivityResult(
            baseline_top_id=baseline_top_id,
            baseline_top_name=baseline_top_name,
            scenarios=scenarios,
            stability=stability,
            message=message,
        )
