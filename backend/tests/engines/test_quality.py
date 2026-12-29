import os
import pandas as pd
import pytest
from mongomock_motor import AsyncMongoMockClient

from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.profile_repository import DatasetProfileModel, ColumnProfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def service():
    return QualityFairnessService(AsyncMongoMockClient()["quality_test"])


async def _profile_and_report(db_name: str, csv_name: str, target_column: str | None = None):
    db = AsyncMongoMockClient()[db_name]
    csv_path = os.path.join(SYNTHETIC_DIR, csv_name)
    ds_repo = DatasetRepository(db)
    ds = await ds_repo.create(DatasetModel(
        project_id="proj-1", user_id="user-1", filename=csv_name,
        original_filename=csv_name, file_size=os.path.getsize(csv_path),
        file_type="csv", mime_type="text/csv", storage_path=csv_path,
        dataset_hash="h",
    ))
    await ProfilingService(db).profile_dataset(str(ds.id))
    report = await QualityFairnessService(db).analyze(str(ds.id), target_column)
    return report


def _issues(report, check):
    return [i for i in report.issues if i.check == check]


# ---------- Report on real synthetic CSV ----------

@pytest.mark.asyncio
async def test_binary_classification_quality(service):
    report = await _profile_and_report("q_bin", "binary_classification.csv", target_column="Churn")
    assert report.row_count == 1030
    assert report.column_count == 10
    assert 0 <= report.overall_score <= 100

    missing = _issues(report, "missing_values")
    assert any("Age" in i.columns for i in missing)
    assert any("TotalCharges" in i.columns for i in missing)

    dups = _issues(report, "duplicates")
    assert dups and dups[0].evidence["duplicate_rows"] == 30

    imbalance = _issues(report, "class_imbalance")
    assert imbalance, "Churn target should be flagged as imbalanced"


@pytest.mark.asyncio
async def test_missing_heavy_flags_critical(service):
    report = await _profile_and_report("q_missing", "missing_heavy.csv")
    assert any(i.severity == "critical" for i in _issues(report, "missing_values"))
    assert report.overall_score < 80


@pytest.mark.asyncio
async def test_leakage_detects_high_cardinality_id(service):
    report = await _profile_and_report("q_hc", "high_cardinality.csv")
    leakage = _issues(report, "leakage")
    assert leakage


# ---------- Individual checks against hand-built profiles ----------

def _minimal_profile(columns, row_count=100, duplicate_rows=0, missing_cells_total=0,
                     missing_cells_percentage=0.0, duplicate_percentage=0.0,
                     correlation_matrix=None, column_count=None):
    return DatasetProfileModel(
        dataset_id="ds-1", row_count=row_count,
        column_count=column_count or len(columns), columns=columns,
        duplicate_rows=duplicate_rows, duplicate_percentage=duplicate_percentage,
        missing_cells_total=missing_cells_total,
        missing_cells_percentage=missing_cells_percentage,
        correlation_matrix=correlation_matrix,
    )


def _num_col(name, unique=100, missing=0, skew=0.0, outliers=0):
    return ColumnProfile(
        name=name, dtype="float64", inferred_semantic_type="numerical",
        unique_count=unique, missing_count=missing,
        missing_percentage=missing,
        numerical_stats={"min": 0, "max": 10, "skewness": skew, "outlier_count": outliers},
    )


def test_constant_column_critical(service):
    from app.db.repositories.profile_repository import NumericalStats
    col = ColumnProfile(name="c", dtype="int64", inferred_semantic_type="numerical",
                        unique_count=1, numerical_stats=NumericalStats())
    profile = _minimal_profile([col])
    issues = service._check_constant_columns(profile)
    assert len(issues) == 1 and issues[0].severity == "critical"


def test_multicollinearity_pairs(service):
    corr = {"a": {"a": 1.0, "b": 0.95}, "b": {"a": 0.95, "b": 1.0}}
    profile = _minimal_profile([_num_col("a"), _num_col("b")], correlation_matrix=corr)
    issues = service._check_multicollinearity(profile)
    assert len(issues) == 1
    assert issues[0].evidence["pairs"] == [("a", "b", 0.95)]


def test_small_dataset_volume(service):
    profile = _minimal_profile([_num_col("a")], row_count=50)
    issues = service._check_data_volume(profile)
    checks = [i for i in issues if i.title.startswith("Very small")]
    assert checks and checks[0].severity == "critical"


def test_numeric_as_text_detected(service):
    col = ColumnProfile(name="code", dtype="object", inferred_semantic_type="categorical",
                        unique_count=5, sample_values=["101", "102", "103", "104", "105"],
                        categorical_stats={"category_count": 5})
    issues = service._check_numeric_as_text(_minimal_profile([col]))
    assert len(issues) == 1 and issues[0].columns == ["code"]


def test_sensitive_attribute_detection(service):
    from app.db.repositories.profile_repository import CategoricalStats
    gender = ColumnProfile(name="Gender", dtype="object", inferred_semantic_type="categorical",
                           unique_count=2, categorical_stats=CategoricalStats())
    age = _num_col("Age")
    profile = _minimal_profile([gender, age])
    sensitive = service._detect_sensitive_attributes(profile, target_column=None)
    assert sensitive == ["Gender"]


def test_fairness_outcome_finding(service):
    df = pd.DataFrame({
        "Gender": ["M", "M", "M", "F", "F", "F", "M", "F", "M", "F"],
        "Churn": [1, 1, 1, 0, 0, 0, 1, 0, 1, 0],
    })
    findings = service._fairness_findings(df, ["Gender"], "Churn")
    outcome = [f for f in findings if f.finding_type == "outcome"]
    assert len(outcome) == 1
    assert outcome[0].metric["demographic_parity_difference"] == pytest.approx(1.0)


def test_score_computation(service):
    from app.engines.quality_fairness.schemas import QualityIssue, FairnessFinding
    issues = [
        QualityIssue(check="a", severity="critical", title="t", message="m"),
        QualityIssue(check="b", severity="warning", title="t", message="m"),
        QualityIssue(check="c", severity="info", title="t", message="m"),
    ]
    fairness = [FairnessFinding(attribute="g", finding_type="outcome", message="m")]
    # 100 - 15 - 7 - 2 - 7(fairness warning) = 69
    assert service._compute_score(issues, fairness) == 69.0
    assert service._compute_score([], []) == 100.0
