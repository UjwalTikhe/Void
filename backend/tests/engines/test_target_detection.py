import os
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.engines.target_detection.service import TargetDetectionService
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.profile_repository import (
    ColumnProfile, CategoricalStats, NumericalStats,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def service():
    return TargetDetectionService()


def _col(name, semantic, unique, missing_pct=0.0):
    kwargs = {"unique_count": unique, "missing_percentage": missing_pct}
    if semantic == "categorical":
        kwargs["categorical_stats"] = CategoricalStats(category_count=unique)
    if semantic == "numerical":
        kwargs["numerical_stats"] = NumericalStats(min=0, max=100)
    return ColumnProfile(name=name, dtype="object", inferred_semantic_type=semantic, **kwargs)


async def _detect(db_name: str, csv_name: str):
    db = AsyncMongoMockClient()[db_name]
    csv_path = os.path.join(SYNTHETIC_DIR, csv_name)
    ds = await DatasetRepository(db).create(DatasetModel(
        project_id="p", user_id="u", filename=csv_name, original_filename=csv_name,
        file_size=os.path.getsize(csv_path), file_type="csv", mime_type="text/csv",
        storage_path=csv_path, dataset_hash="h",
    ))
    profile = await ProfilingService(db).profile_dataset(str(ds.id))
    return TargetDetectionService().detect(profile)


# ---------- Synthetic CSVs ----------

@pytest.mark.asyncio
async def test_binary_classification_suggests_churn(service):
    result = await _detect("t_bin", "binary_classification.csv")
    assert result.suggested_target == "Churn"
    assert result.suggested_problem_type == "binary_classification"
    top = result.candidates[0]
    assert top.column == "Churn"
    assert top.score >= 45


@pytest.mark.asyncio
async def test_regression_suggests_price(service):
    result = await _detect("t_reg", "regression.csv")
    assert result.suggested_target is not None
    # housing-price-like dataset: expected outcome column should rank first
    assert "Price" in result.suggested_target or "price" in result.suggested_target.lower()
    assert result.suggested_problem_type == "regression"


# ---------- Hand-built profiles ----------

def test_id_and_text_columns_excluded(service):
    profile = type("P", (), {
        "dataset_id": "d", "row_count": 100,
        "columns": [
            _col("RowID", "id", 100),
            _col("Notes", "text", 80),
            _col("Age", "numerical", 30),
        ],
    })()
    result = service.detect(profile)
    names = [c.column for c in result.candidates]
    assert "RowID" not in names and "Notes" not in names
    assert "Age" in names


def test_binary_beats_multiclass_and_regression(service):
    profile = type("P", (), {
        "dataset_id": "d", "row_count": 500,
        "columns": [
            _col("Segment", "categorical", 4),
            _col("Churn", "categorical", 2),
            _col("Income", "numerical", 200),
        ],
    })()
    result = service.detect(profile)
    assert result.suggested_target == "Churn"
    assert result.suggested_problem_type == "binary_classification"
    assert result.candidates[0].score > result.candidates[-1].score


def test_no_strong_target_returns_none(service):
    profile = type("P", (), {
        "dataset_id": "d", "row_count": 300,
        "columns": [_col("FeatureA", "numerical", 50), _col("FeatureB", "categorical", 5)],
    })()
    result = service.detect(profile)
    # numeric 'FeatureA' scores 20+0, below threshold -> no suggestion
    assert result.suggested_target is None
    assert result.candidates  # but candidates still listed


def test_missing_heavily_penalized(service):
    # Both columns carry an equally strong name signal, so only the missing
    # penalty differentiates them.
    profile = type("P", (), {
        "dataset_id": "d", "row_count": 200,
        "columns": [
            _col("Outcome", "categorical", 2, missing_pct=10.0),
            _col("Churn", "categorical", 2, missing_pct=0.0),
        ],
    })()
    result = service.detect(profile)
    by_name = {c.column: c for c in result.candidates}
    assert by_name["Churn"].score > by_name["Outcome"].score
