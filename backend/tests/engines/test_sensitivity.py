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
from app.engines.sensitivity.service import SensitivityService, classify_stability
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
    return SensitivityService()


async def _churn_full_chain(db_name="sens_e2e"):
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
    recs = RecommendationService().recommend(intent, profile, quality, plan)
    return profile, quality, intent, plan, recs


# ---------- End-to-end on synthetic churn CSV ----------

@pytest.mark.asyncio
async def test_churn_sensitivity(service):
    profile, quality, intent, plan, recs = await _churn_full_chain()
    baseline = recs.recommendations[0]
    result = service.analyze(intent, profile, quality, plan,
                             baseline.algorithm_id, baseline.name)

    assert result.baseline_top_id == baseline.algorithm_id
    assert len(result.scenarios) == 4
    assert {s.scenario for s in result.scenarios} == {
        "interpretability_first", "accuracy_first", "speed_first", "robustness_first"}
    for s in result.scenarios:
        assert s.top.match_score > 0
    assert result.stability in {"stable", "moderate", "volatile"}
    assert result.message


@pytest.mark.asyncio
async def test_interpretability_scenario_picks_explainable_model(service):
    profile, quality, intent, plan, recs = await _churn_full_chain()
    baseline = recs.recommendations[0]
    result = service.analyze(intent, profile, quality, plan,
                             baseline.algorithm_id, baseline.name)
    scenario = next(s for s in result.scenarios if s.scenario == "interpretability_first")
    assert CATALOGUE[scenario.top.algorithm_id].interpretability >= 3


# ---------- Stability classification (pure) ----------

def test_stable_when_all_scenarios_agree():
    stability, message = classify_stability(["a", "a", "a", "a"], {"a": "Model A"})
    assert stability == "stable"
    assert "Model A" in message


def test_moderate_with_two_alternatives():
    stability, _ = classify_stability(["a", "b", "a", "b"], {"a": "A", "b": "B"})
    assert stability == "moderate"


def test_volatile_with_three_or_more():
    stability, message = classify_stability(["a", "b", "c"], {"a": "A", "b": "B", "c": "C"})
    assert stability == "volatile"
    assert "shortlist" in message


# ---------- Clustering path ----------

def test_clustering_scenarios_produce_tops(service):
    intent = IntentModel(problem_type="clustering", target_column=None, priority="balanced")
    profile = DatasetProfileModel(dataset_id="d", row_count=10, column_count=1,
                                  columns=[ColumnProfile(name="x", dtype="int64",
                                                         inferred_semantic_type="numerical")])
    quality = QualityReportModel(dataset_id="d", row_count=10, column_count=1,
                                 overall_score=90.0, issues=[], fairness=[])
    plan = PreprocessingPlan(steps=[
        PreprocessingStep(order=1, action="scaling", title="Scale", columns=["x"],
                          params={}, rationale="r", addresses="x")])
    result = service.analyze(intent, profile, quality, plan, "kmeans", "K-Means")
    assert result.scenarios
    assert result.stability in {"stable", "moderate", "volatile"}
