import os
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.analysis.service import DecisionAnalysisService
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.analysis_repository import AnalysisRepository

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


async def _make_dataset(db, csv_name="binary_classification.csv"):
    csv_path = os.path.join(SYNTHETIC_DIR, csv_name)
    return await DatasetRepository(db).create(DatasetModel(
        project_id="p", user_id="u", filename=csv_name,
        original_filename=csv_name, file_size=os.path.getsize(csv_path),
        file_type="csv", mime_type="text/csv", storage_path=csv_path, dataset_hash="h",
    ))


@pytest.mark.asyncio
async def test_pipeline_completes_all_sections():
    db = AsyncMongoMockClient()["pipeline_e2e"]
    ds = await _make_dataset(db)

    result = await DecisionAnalysisService(db).run(
        str(ds.id), "p", "u", requirement="Predict telecom customer churn.")

    assert result.status == "completed"
    assert result.error is None
    assert result.target_column == "Churn"
    assert result.problem_type == "binary_classification"
    assert result.intent is not None
    assert result.quality is not None
    assert result.quality["overall_score"] > 0
    assert result.target_candidates
    assert result.suggested_target == "Churn"
    assert result.problems
    assert result.preprocessing_plan is not None
    assert result.preprocessing_plan.steps
    assert result.preprocessing_preview is not None
    assert result.preprocessing_preview.sample_after
    assert len(result.recommendations) == 5
    assert result.sensitivity is not None
    assert result.sensitivity.stability in {"stable", "moderate", "volatile"}
    assert result.engine_version == "1.0.0"

    # dataset marked as analyzed
    ds_after = await DatasetRepository(db).get(str(ds.id))
    assert ds_after.upload_status == "analyzed"


@pytest.mark.asyncio
async def test_pipeline_rerun_upserts_single_record():
    db = AsyncMongoMockClient()["pipeline_rerun"]
    ds = await _make_dataset(db)
    service = DecisionAnalysisService(db)

    first = await service.run(str(ds.id), "p", "u")
    second = await service.run(str(ds.id), "p", "u", target_column="Churn")

    assert str(first.id) == str(second.id)
    repo = AnalysisRepository(db)
    assert await repo.count({"dataset_id": str(ds.id)}) == 1
    assert second.status == "completed"


@pytest.mark.asyncio
async def test_pipeline_target_override():
    db = AsyncMongoMockClient()["pipeline_override"]
    ds = await _make_dataset(db, "regression.csv")

    result = await DecisionAnalysisService(db).run(str(ds.id), "p", "u")

    assert result.status == "completed"
    assert result.suggested_target == "Price"
    assert result.problem_type == "regression"
    assert all(r.category == "regression" for r in result.recommendations)


@pytest.mark.asyncio
async def test_pipeline_missing_dataset_raises():
    db = AsyncMongoMockClient()["pipeline_missing"]
    from app.core.exceptions import NotFoundError
    with pytest.raises(NotFoundError):
        await DecisionAnalysisService(db).run("0" * 24, "p", "u")
