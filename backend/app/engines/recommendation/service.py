from __future__ import annotations
from app.knowledge.catalogue import get_algorithms
from app.engines.intent_parser.schemas import IntentModel
from app.engines.quality_fairness.schemas import QualityReportModel
from app.engines.preprocessing.schemas import PreprocessingPlan
from app.engines.recommendation.schemas import Recommendation, RecommendationResult
from app.engines.recommendation.scoring import score_algorithm, supports_problem, PRIORITY_WEIGHTS


class RecommendationService:
    def recommend(
        self,
        intent: IntentModel,
        profile,
        quality_report: QualityReportModel,
        plan: PreprocessingPlan,
        limit: int = 5,
    ) -> RecommendationResult:
        plan_actions = plan.actions()
        weights = PRIORITY_WEIGHTS.get(intent.priority, PRIORITY_WEIGHTS["balanced"])
        scored = []
        for algorithm in get_algorithms():
            if not supports_problem(algorithm, intent.problem_type):
                continue
            score, reasons, penalties = score_algorithm(
                algorithm, intent, profile, quality_report, plan_actions, weights)
            scored.append((score, algorithm, reasons, penalties))

        scored.sort(key=lambda t: t[0], reverse=True)
        recommendations = []
        for score, algorithm, reasons, penalties in scored[:limit]:
            caveats = penalties + list(algorithm.weaknesses[:2])
            required = [h for h in algorithm.preprocessing_hints if h in plan_actions]
            recommendations.append(Recommendation(
                algorithm_id=algorithm.id,
                name=algorithm.name,
                category=algorithm.category,
                match_score=score,
                reasons=reasons,
                caveats=caveats,
                required_preprocessing=required,
            ))
        return RecommendationResult(problem_type=intent.problem_type,
                                    recommendations=recommendations)
