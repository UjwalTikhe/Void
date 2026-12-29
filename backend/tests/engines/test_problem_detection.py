import os
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.engines.target_detection.service import TargetDetectionService
from app.engines.intent_parser.service import IntentParserService
from app.engines.problem_detection.service import ProblemDetectionService
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.engines.quality_fairness.schemas import (
    QualityReportModel, QualityIssue, FairnessFinding,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def service():
    return ProblemDetectionService()


def _report(issues=None, fairness=None, row_count=1000, column_count=10):
    return QualityReportModel(
        dataset_id="d", row_count=row_count, column_count=column_count,
        overall_score=80.0, issues=issues or [], fairness=fairness or [],
    )


def _intent(**kwargs):
    from app.engines.intent_parser.schemas import IntentModel
    base = {"problem_type": "binary_classification", "target_column": "Churn",
            "priority": "balanced"}
    base.update(kwargs)
    return IntentModel(**base)


# ---------- End-to-end on synthetic churn CSV ----------

@pytest.mark.asyncio
async def test_churn_pipeline_problems(service):
    db = AsyncMongoMockClient()["prob_e2e"]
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
    problems = service.detect(quality, profile, intent)
    slugs = {p.problem_type for p in problems}
    assert "class_imbalance" in slugs
    assert "missing_values" in slugs
    assert "duplicates" in slugs
    # sorted by severity first
    ranks = [ {"critical": 3, "warning": 2, "info": 1}[p.severity] for p in problems ]
    assert ranks == sorted(ranks, reverse=True)


# ---------- Unit mappings ----------

def test_missing_issues_aggregate_into_one_problem(service):
    issues = [
        QualityIssue(check="missing_values", severity="warning", title="t",
                     message="Column A missing 10%.", columns=["A"]),
        QualityIssue(check="missing_values", severity="critical", title="t",
                     message="Column B missing 40%.", columns=["B"]),
    ]
    problems = service.detect(_report(issues=issues), None, _intent())
    missing = [p for p in problems if p.problem_type == "missing_values"]
    assert len(missing) == 1
    assert missing[0].severity == "critical"
    assert set(missing[0].evidence_columns) == {"A", "B"}
    assert "2 columns are affected" in missing[0].description


def test_fairness_outcome_becomes_problem(service):
    fairness = [FairnessFinding(attribute="Gender", finding_type="outcome",
                                message="Positive rate differs by 20%.")]
    problems = service.detect(_report(fairness=fairness), None, _intent())
    p = [p for p in problems if p.problem_type == "fairness_outcome_disparity"]
    assert len(p) == 1 and p[0].affects == "fairness"


def test_classification_without_target_flagged(service):
    problems = service.detect(_report(), None, _intent(target_column=None))
    assert any(p.problem_type == "no_target_confirmed" for p in problems)


def test_no_problems_clean_report(service):
    problems = service.detect(_report(), None, _intent())
    assert problems == []
