import os
import pandas as pd
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.engines.target_detection.service import TargetDetectionService
from app.engines.intent_parser.service import IntentParserService
from app.engines.problem_detection.service import ProblemDetectionService
from app.engines.preprocessing.service import PreprocessingService
from app.engines.preprocessing_preview.service import PreprocessingPreviewService
from app.engines.intent_parser.schemas import IntentModel
from app.engines.problem_detection.schemas import ProblemStatement
from app.engines.dataio import load_dataframe
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.profile_repository import (
    DatasetProfileModel, ColumnProfile, NumericalStats, CategoricalStats,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def service():
    return PreprocessingService()


@pytest.fixture
def preview_service():
    return PreprocessingPreviewService()


async def _churn_chain(db_name="prep_e2e"):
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
    return profile, df_of(csv_path), plan


def df_of(csv_path):
    return load_dataframe(csv_path, "csv")


# ---------- End-to-end plan on synthetic churn CSV ----------

@pytest.mark.asyncio
async def test_churn_plan_structure(service):
    profile, _, plan = await _churn_chain()
    actions = [s.action for s in plan.steps]
    orders = [s.order for s in plan.steps]

    assert orders == sorted(orders)
    assert orders[0] == 1
    # duplicates handled first, leakage drops before imputation, scaling last-ish
    assert actions[0] == "deduplication"
    assert "drop_column" in actions
    assert "imputation" in actions
    assert "encoding" in actions
    assert "scaling" in actions
    assert "imbalance_handling" in actions

    actions_set = plan.actions()
    assert "deduplication" in actions_set
    assert "imputation" in actions_set


@pytest.mark.asyncio
async def test_churn_plan_drops_identifier(service):
    _, _, plan = await _churn_chain()
    drop = next(s for s in plan.steps if s.action == "drop_column")
    assert "CustomerID" in drop.columns


@pytest.mark.asyncio
async def test_churn_plan_imputes_missing_columns(service):
    profile, _, plan = await _churn_chain()
    imputed = {c for s in plan.steps if s.action == "imputation" for c in s.columns}
    assert "Age" in imputed or "TotalCharges" in imputed


# ---------- Unit: imputation strategy selection ----------

def _profile_with(columns):
    return DatasetProfileModel(dataset_id="d", row_count=100, column_count=len(columns),
                               columns=columns)


def test_skewed_numeric_gets_median(service):
    profile = _profile_with([
        ColumnProfile(name="Income", dtype="float64", inferred_semantic_type="numerical",
                      numerical_stats=NumericalStats(skewness=2.5)),
    ])
    steps = service._imputation_steps(profile, ["Income"])
    assert steps[0][3]["strategy"] == "median"


def test_symmetric_numeric_gets_mean(service):
    profile = _profile_with([
        ColumnProfile(name="Age", dtype="float64", inferred_semantic_type="numerical",
                      numerical_stats=NumericalStats(skewness=0.3)),
    ])
    steps = service._imputation_steps(profile, ["Age"])
    assert steps[0][3]["strategy"] == "mean"


def test_categorical_gets_mode(service):
    profile = _profile_with([
        ColumnProfile(name="City", dtype="object", inferred_semantic_type="categorical",
                      categorical_stats=CategoricalStats(category_count=5)),
    ])
    steps = service._imputation_steps(profile, ["City"])
    assert steps[0][3]["strategy"] == "mode"


# ---------- Unit: encoding split ----------

def test_encoding_split_by_cardinality(service):
    profile = _profile_with([
        ColumnProfile(name="Zip", dtype="object", inferred_semantic_type="categorical",
                      categorical_stats=CategoricalStats(category_count=200,
                                                         is_high_cardinality=True)),
        ColumnProfile(name="Gender", dtype="object", inferred_semantic_type="categorical",
                      categorical_stats=CategoricalStats(category_count=2)),
    ])
    by_type = {"high_cardinality": ProblemStatement(
        problem_type="high_cardinality", title="t", description="d",
        severity="warning", evidence_columns=["Zip"], affects="preprocessing")}
    intent = IntentModel(problem_type="binary_classification", target_column="y",
                         priority="balanced")
    steps = service._encoding_steps(profile, by_type, intent)
    high = next(s for s in steps if s[3].get("method") == "frequency")
    low = next(s for s in steps if s[3].get("method") == "one_hot")
    assert high[2] == ["Zip"]
    assert low[2] == ["Gender"]


def test_no_encoding_without_categoricals(service):
    profile = _profile_with([
        ColumnProfile(name="Age", dtype="float64", inferred_semantic_type="numerical"),
    ])
    intent = IntentModel(problem_type="regression", target_column="y", priority="balanced")
    assert service._encoding_steps(profile, {}, intent) == []


# ---------- Preprocessing preview ----------

@pytest.mark.asyncio
async def test_preview_applies_plan(preview_service):
    _, df, plan = await _churn_chain()
    result = preview_service.apply(df, plan)

    assert result.rows_before == 1030
    assert result.rows_after <= 200  # preview works on a bounded sample
    assert result.columns_before == 10
    assert result.columns_after > 0
    assert len(result.sample_before) <= 8
    assert len(result.sample_after) <= 8
    assert result.steps_applied
    assert "CustomerID" in result.dropped_columns
    # imputation ran: no NaN left in the after-sample values
    for row in result.sample_after:
        assert all(v is not None for v in row.values())


@pytest.mark.asyncio
async def test_preview_expands_one_hot_columns(preview_service):
    _, df, plan = await _churn_chain()
    result = preview_service.apply(df, plan)
    # one-hot encoding adds indicator columns beyond the original 10
    assert result.columns_after > result.columns_before
    assert result.added_columns


def test_preview_clean_json_records(preview_service):
    df = pd.DataFrame({"a": [1.0, None, 3.0], "b": ["x", "y", None]})
    from app.engines.preprocessing.schemas import PreprocessingPlan, PreprocessingStep
    plan = PreprocessingPlan(steps=[
        PreprocessingStep(order=1, action="imputation", title="Impute",
                          columns=["a"], params={"strategy": "mean"},
                          rationale="r", addresses="missing_values"),
    ])
    result = preview_service.apply(df, plan)
    assert len(result.sample_after) == 3
    for row in result.sample_after:
        assert row["a"] is not None
    # untouched NaN in column b survives as JSON null, not NaN
    assert result.sample_after[2]["b"] is None


def test_preview_samples_round_long_floats(preview_service):
    from app.engines.preprocessing.schemas import PreprocessingPlan
    df = pd.DataFrame({"a": [0.123456789, 2.0], "b": ["x", "y"]})
    result = preview_service.apply(df, PreprocessingPlan(steps=[]))

    assert result.sample_before[0]["a"] == 0.1235
    assert result.sample_after[0]["a"] == 0.1235
    # integers and strings keep their exact display form
    assert result.sample_after[1]["a"] == 2.0
    assert result.sample_after[0]["b"] == "x"
