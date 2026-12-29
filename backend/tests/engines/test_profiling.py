import os
import pandas as pd
import numpy as np
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def service():
    return ProfilingService(AsyncMongoMockClient()["profiling_test"])


@pytest.fixture
def synthetic_data_dir():
    return SYNTHETIC_DIR


# ---------- Semantic type inference ----------

def test_infer_boolean_from_yes_no(service):
    s = pd.Series(["Yes", "No", "Yes", "No"], dtype="string")
    assert service._infer_semantic_type(s, "Churn") == "boolean"


def test_infer_boolean_from_01(service):
    s = pd.Series([0, 1, 1, 0, 1])
    assert service._infer_semantic_type(s, "flag") == "boolean"


def test_infer_id_from_column_name(service):
    s = pd.Series([101, 102, 103, 104])
    assert service._infer_semantic_type(s, "user_id") == "id"


def test_infer_numerical(service):
    s = pd.Series([10.5, 20.0, 30.2, 15.1])
    assert service._infer_semantic_type(s, "Age") == "numerical"


def test_infer_datetime(service):
    s = pd.Series(["2020-01-01", "2020-01-02", "2020-01-03"], dtype="string")
    assert service._infer_semantic_type(s, "DateString") == "datetime"


def test_infer_categorical(service):
    s = pd.Series(["A", "B", "A", "C", "B", "A"], dtype="string")
    assert service._infer_semantic_type(s, "Category") == "categorical"


def test_infer_text_for_long_strings(service):
    s = pd.Series(
        [f"This is distinct free text value number {i} that clearly exceeds fifty characters in total length." for i in range(5)],
        dtype="string",
    )
    assert service._infer_semantic_type(s, "Notes") == "text"


# ---------- Numerical profiling ----------

def test_profile_numerical_stats(service):
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    stats = service._profile_numerical(s)
    assert stats.min == 1.0
    assert stats.max == 10.0
    assert stats.mean == pytest.approx(5.5)
    assert stats.median == pytest.approx(5.5)
    assert stats.q25 == pytest.approx(3.25)
    assert stats.q50 == pytest.approx(5.5)
    assert stats.q75 == pytest.approx(7.75)
    assert stats.std > 0
    assert stats.zero_count == 0
    assert stats.negative_count == 0


def test_outlier_detection_iqr(service):
    s = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 100])
    assert service._detect_outliers_iqr(s) == 1


def test_profile_numerical_all_null(service):
    stats = service._profile_numerical(pd.Series([np.nan, np.nan]))
    assert stats.min is None
    assert stats.max is None


# ---------- Categorical profiling ----------

def test_profile_categorical_top_categories(service):
    s = pd.Series(["A", "A", "A", "B", "B", "C"], dtype="string")
    stats = service._profile_categorical(s)
    assert stats.category_count == 3
    top = stats.top_categories
    assert top[0]["value"] == "A"
    assert top[0]["count"] == 3
    assert top[0]["percentage"] == pytest.approx(50.0)
    assert not stats.is_high_cardinality


def test_profile_categorical_high_cardinality(service):
    s = pd.Series([f"CAT_{i}" for i in range(150)], dtype="string")
    stats = service._profile_categorical(s)
    assert stats.is_high_cardinality
    assert len(stats.top_categories) == 10


# ---------- Correlation matrix ----------

def test_correlation_matrix_shape_and_nan_cleanup(service):
    df = pd.DataFrame({
        "a": [1.0, 2.0, 3.0, 4.0, 5.0],
        "b": [2.0, 4.0, 6.0, 8.0, 10.0],
        "constant": [7.0, 7.0, 7.0, 7.0, 7.0],
    })
    corr = service._compute_correlation_matrix(df, ["a", "b", "constant"])
    assert set(corr.keys()) == {"a", "b", "constant"}
    assert corr["a"]["a"] == pytest.approx(1.0)
    assert corr["a"]["b"] == pytest.approx(1.0)
    # constant column has zero variance -> NaN corr cleaned to 0.0
    assert corr["a"]["constant"] == 0.0


# ---------- Datetime profiling ----------

def test_profile_datetime(service):
    s = pd.Series(["2020-01-01", "2020-01-15", "2020-02-01"], dtype="string")
    stats = service._profile_datetime(s)
    assert stats.min_date.startswith("2020-01-01")
    assert stats.max_date.startswith("2020-02-01")
    assert stats.date_range_days == 31


# ---------- End-to-end profiling on real synthetic CSVs ----------

async def _profile_csv(service_db, csv_name):
    csv_path = os.path.join(SYNTHETIC_DIR, csv_name)
    ds_repo = DatasetRepository(service_db)
    ds = await ds_repo.create(DatasetModel(
        project_id="proj-1",
        user_id="user-1",
        filename=csv_name,
        original_filename=csv_name,
        file_size=os.path.getsize(csv_path),
        file_type="csv",
        mime_type="text/csv",
        storage_path=csv_path,
        dataset_hash="test-hash",
    ))
    service = ProfilingService(service_db)
    profile = await service.profile_dataset(str(ds.id))
    return profile, await ds_repo.get(str(ds.id))


@pytest.mark.asyncio
async def test_profile_binary_classification(synthetic_data_dir):
    db = AsyncMongoMockClient()["profile_binary"]
    profile, dataset = await _profile_csv(db, "binary_classification.csv")

    assert profile.row_count == 1030
    assert profile.column_count == 10
    assert profile.numerical_count == 4
    assert profile.categorical_count == 5
    assert profile.boolean_count == 1
    assert profile.duplicate_rows == 30

    cols = {c.name: c for c in profile.columns}
    assert cols["Churn"].inferred_semantic_type == "boolean"
    assert cols["CustomerID"].inferred_semantic_type == "categorical"
    assert cols["CustomerID"].categorical_stats.is_high_cardinality
    assert cols["Age"].inferred_semantic_type == "numerical"
    assert cols["Age"].numerical_stats.min >= 18
    assert cols["Age"].numerical_stats.max <= 80
    assert cols["Age"].missing_count == 50
    assert cols["TotalCharges"].missing_count == 50

    assert profile.correlation_matrix is not None
    assert "Age" in profile.correlation_matrix
    assert profile.correlation_matrix["Age"]["Age"] == pytest.approx(1.0)

    # Dataset metadata updated by the engine
    assert dataset.upload_status == "profiled"
    assert dataset.row_count == 1030
    assert dataset.column_count == 10


@pytest.mark.asyncio
async def test_profile_regression(synthetic_data_dir):
    db = AsyncMongoMockClient()["profile_regression"]
    profile, _ = await _profile_csv(db, "regression.csv")

    assert profile.row_count == 500
    assert profile.column_count == 11

    cols = {c.name: c for c in profile.columns}
    assert cols["Bathrooms"].missing_count == 15
    assert cols["LotSize"].missing_count == 15
    assert cols["HasPool"].inferred_semantic_type == "boolean"
    assert cols["HouseID"].inferred_semantic_type == "categorical"


@pytest.mark.asyncio
async def test_profile_missing_heavy(synthetic_data_dir):
    db = AsyncMongoMockClient()["profile_missing"]
    profile, _ = await _profile_csv(db, "missing_heavy.csv")

    assert profile.row_count == 200
    for col in profile.columns:
        assert col.missing_count > 0
    assert profile.missing_cells_total == 838


@pytest.mark.asyncio
async def test_profile_mixed_types(synthetic_data_dir):
    db = AsyncMongoMockClient()["profile_mixed"]
    profile, _ = await _profile_csv(db, "mixed_types.csv")

    assert profile.row_count == 300
    assert profile.column_count == 8

    cols = {c.name: c for c in profile.columns}
    assert cols["IntegerCol"].inferred_semantic_type == "numerical"
    assert cols["FloatCol"].inferred_semantic_type == "numerical"
    assert cols["BooleanCol"].inferred_semantic_type == "boolean"
    assert cols["DateString"].inferred_semantic_type == "datetime"
    assert cols["DateString"].datetime_stats.date_range_days > 250
    assert cols["StringCat"].inferred_semantic_type == "categorical"
