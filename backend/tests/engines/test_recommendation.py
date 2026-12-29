import os
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.engines.target_detection.service import TargetDetectionService
from app.engines.intent_parser.service import IntentParserService
from app.engines.problem_detection.service import ProblemDetectionService
from app.engines.preprocessing.service import PreprocessingService
from app.engines.recommendation.service import RecommendationService
from app.engines.intent_parser.schemas import IntentModel
from app.engines.preprocessing.schemas import PreprocessingPlan, PreprocessingStep
from app.engines.quality_fairness.schemas import QualityReportModel
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.profile_repository import DatasetProfileModel, ColumnProfile
from app.knowledge.catalogue import get_algorithms

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")

CATALOGUE = {a.id: a for a in get_algorithms()}


@pytest.fixture
def service():
    return RecommendationService()


def _quality():
    return QualityReportModel(dataset_id="d", row_count=50, column_count=2,
                              overall_score=90.0, issues=[], fairness=[])


def _profile(row_count=50):
    return DatasetProfileModel(
        dataset_id="d", row_count=row_count, column_count=2,
        columns=[ColumnProfile(name="Age", dtype="float64", inferred_semantic_type="numerical"),
                 ColumnProfile(name="City", dtype="object", inferred_semantic_type="categorical")])


def _plan(*actions):
    return PreprocessingPlan(steps=[
        PreprocessingStep(order=i + 1, action=a, title=a.title(), columns=[],
                          params={}, rationale="r", addresses="x")
        for i, a in enumerate(actions)])


async def _churn_inputs(db_name="rec_e2e"):
    db = AsyncMongoMockClient()[db_name]
    csv_path = os.path.join(SYNTHETIC_DIR, "binary_classification.csv")
    ds = await DatasetRepository(db).create(DatasetModel(
        project_id="p", user_id="u", filename="binary_classification.csv",
        original_filename="binary_classification.csv", file_size=os.path.getsize(csv_path),
        file_type="csv", mime_type="text/csv", storage_path=csv_path, dataset_hash="h",
    ))
    profile = await ProfilingService(db).profile_dataset(str(ds.id))
    target = TargetDetectionService().detect(profile)
    quality = await QualityFairnessService(db).analyze(str(ds.id), target.suggested_target)
    intent = IntentParserService().parse("Predict telecom customer churn.", target.suggested_target,
                                         target.suggested_problem_type)
    problems = ProblemDetectionService().detect(quality, profile, intent)
    plan = PreprocessingService().recommend(profile, problems, intent)
    return profile, quality, intent, plan


# ---------- End-to-end on synthetic churn CSV ----------

@pytest.mark.asyncio
async def test_churn_recommendations(service):
    profile, quality, intent, plan = await _churn_inputs()
    result = service.recommend(intent, profile, quality, plan)

    assert result.problem_type == "binary_classification"
    assert len(result.recommendations) == 5
    scores = [r.match_score for r in result.recommendations]
    assert scores == sorted(scores, reverse=True)
    actions = plan.actions()
    for rec in result.recommendations:
        assert "binary_classification" in CATALOGUE[rec.algorithm_id].task_types
        assert rec.reasons
        assert set(rec.required_preprocessing) <= actions


# ---------- Task-type gating ----------

def test_regression_only_returns_regression_models(service):
    intent = IntentModel(problem_type="regression", target_column="Price", priority="balanced")
    result = service.recommend(intent, _profile(5000), _quality(), _plan("scaling"))
    assert result.recommendations
    assert all(r.category == "regression" for r in result.recommendations)


def test_clustering_only_returns_clustering_models(service):
    intent = IntentModel(problem_type="clustering", target_column=None, priority="balanced")
    result = service.recommend(intent, _profile(5000), _quality(), _plan("scaling"))
    assert result.recommendations
    assert all(r.category == "clustering" for r in result.recommendations)


def test_time_series_matches_forecasting_algorithms(service):
    intent = IntentModel(problem_type="time_series", target_column=None, priority="balanced")
    result = service.recommend(intent, _profile(5000), _quality(), _plan())
    assert any(r.algorithm_id == "arima" for r in result.recommendations)


# ---------- Priority shaping ----------

def test_interpretability_priority_favors_explainable_models(service):
    intent = IntentModel(problem_type="binary_classification", target_column="Churn",
                         priority="interpretability")
    result = service.recommend(intent, _profile(5000), _quality(), _plan("scaling", "encoding"))
    top = CATALOGUE[result.recommendations[0].algorithm_id]
    assert top.interpretability >= 3


def test_accuracy_priority_prefers_capacity_over_explainability(service):
    intent = IntentModel(problem_type="binary_classification", target_column="Churn",
                         priority="accuracy")
    result = service.recommend(intent, _profile(5000), _quality(), _plan("scaling", "encoding"))
    top = CATALOGUE[result.recommendations[0].algorithm_id]
    assert top.interpretability <= 3


# ---------- Penalties and preprocessing intersection ----------

def test_small_data_penalty_appears_in_caveats(service):
    intent = IntentModel(problem_type="binary_classification", target_column="Churn",
                         priority="balanced")
    result = service.recommend(intent, _profile(row_count=50), _quality(), _plan("scaling"))
    assert any("Needs at least" in c for r in result.recommendations for c in r.caveats)


def test_missing_scaling_penalized(service):
    intent = IntentModel(problem_type="binary_classification", target_column="Churn",
                         priority="balanced")
    result = service.recommend(intent, _profile(5000), _quality(), _plan())
    lr = next(r for r in result.recommendations if r.algorithm_id == "logistic_regression")
    assert any("scaling" in c for c in lr.caveats)


def test_required_preprocessing_is_plan_intersection(service):
    intent = IntentModel(problem_type="binary_classification", target_column="Churn",
                         priority="balanced")
    result = service.recommend(intent, _profile(5000), _quality(), _plan("scaling"))
    for rec in result.recommendations:
        hints = set(CATALOGUE[rec.algorithm_id].preprocessing_hints)
        assert set(rec.required_preprocessing) == hints & {"scaling"}
