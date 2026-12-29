"""Generate and fingerprint the frozen Dev (2) and Test (6) datasets for the Pilot Study.

All datasets are 100% locally reproducible with zero external network access:
  - Real datasets: sklearn.datasets (BSD-3-Clause)
  - Controlled synthetic datasets: NumPy PCG64 with fixed documented seeds

Usage:
    cd Project/backend
    .\\.venv\\Scripts\\python.exe ..\\study\\scripts\\generate_study_datasets.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn import datasets as skl_datasets

STUDY_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = STUDY_ROOT / "data"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_dev_missing_imbalance() -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(10001)
    n = 500
    age = rng.integers(18, 70, n)
    income = rng.lognormal(mean=10.5, sigma=1.1, size=n)
    miss_idx = rng.choice(n, size=int(0.25 * n), replace=False)
    income = income.astype(float)
    income[miss_idx] = np.nan
    dates = pd.date_range("2024-01-01", periods=n, freq="D").astype(str)
    y = np.zeros(n, dtype=int)
    y[rng.choice(n, size=25, replace=False)] = 1  # 5% positive
    df = pd.DataFrame({
        "event_date": dates,
        "age": age,
        "income": np.round(income, 2),
        "region": rng.choice(["North", "South", "East", "West"], n),
        "target": y,
    })
    return df, {
        "split": "dev",
        "source": "synthetic",
        "seed": 10001,
        "license": "CC0-1.0 (generated for study)",
        "target_column": "target",
        "problem_type": "binary_classification",
        "known_conditions": ["missing_gt_20pct", "class_imbalance_5pct", "skewness", "datetime_ordering"],
        "derived_majority_baseline_accuracy": 0.95,
    }


def make_dev_regression_skew() -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(10002)
    n_base = 276
    x1 = rng.normal(50, 10, n_base)
    x2 = x1 * 1.02 + rng.normal(0, 0.5, n_base)  # r > 0.99
    target = np.exp(0.06 * x1 + rng.normal(0, 0.5, n_base))  # strongly skewed
    base = pd.DataFrame({"x1": np.round(x1, 3), "x2": np.round(x2, 3), "target": np.round(target, 3)})
    dup = base.iloc[:24].copy()  # 24 / 300 = 8% duplicates
    df = pd.concat([base, dup], ignore_index=True)
    return df, {
        "split": "dev",
        "source": "synthetic",
        "seed": 10002,
        "license": "CC0-1.0 (generated for study)",
        "target_column": "target",
        "problem_type": "regression",
        "known_conditions": ["skewed_target", "multicollinearity", "duplicates_8pct"],
    }


def make_test_skl_breast_cancer() -> tuple[pd.DataFrame, dict]:
    bunch = skl_datasets.load_breast_cancer(as_frame=True)
    df = bunch.frame.copy()
    return df, {
        "split": "test",
        "source": "sklearn.datasets.load_breast_cancer",
        "license": "BSD-3-Clause",
        "target_column": "target",
        "problem_type": "binary_classification",
        "known_conditions": ["multicollinearity", "scale_heterogeneity"],
        "non_applicable_conditions": ["missing_gt_20pct", "class_imbalance_severe", "datetime_ordering", "high_cardinality", "duplicates_gt_5pct"],
    }


def make_test_skl_diabetes() -> tuple[pd.DataFrame, dict]:
    bunch = skl_datasets.load_diabetes(as_frame=True)
    df = bunch.frame.copy()
    return df, {
        "split": "test",
        "source": "sklearn.datasets.load_diabetes",
        "license": "BSD-3-Clause",
        "target_column": "target",
        "problem_type": "regression",
        "known_conditions": ["continuous_regression"],
        "non_applicable_conditions": ["missing_gt_20pct", "class_imbalance_severe", "datetime_ordering", "high_cardinality", "duplicates_gt_5pct"],
    }


def make_test_skl_wine() -> tuple[pd.DataFrame, dict]:
    bunch = skl_datasets.load_wine(as_frame=True)
    df = bunch.frame.copy()
    return df, {
        "split": "test",
        "source": "sklearn.datasets.load_wine",
        "license": "BSD-3-Clause",
        "target_column": "target",
        "problem_type": "multiclass_classification",
        "known_conditions": ["small_n_lt_200", "scale_heterogeneity"],
        "non_applicable_conditions": ["missing_gt_20pct", "datetime_ordering", "high_cardinality", "duplicates_gt_5pct"],
    }


def make_test_synth_imbalance_leakage() -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(202601)
    n = 1000
    y = np.zeros(n, dtype=int)
    pos_idx = rng.choice(n, size=20, replace=False)  # exactly 2.0% positive
    y[pos_idx] = 1
    amount = rng.lognormal(mean=4.0, sigma=1.2, size=n)
    amount[pos_idx] *= 2.2
    tenure = rng.integers(1, 120, n)
    # Confirmed post-outcome leakage column recorded after label resolution
    final_resolution = np.where(y == 1, "fraud_confirmed", "cleared")
    df = pd.DataFrame({
        "transaction_amount": np.round(amount, 2),
        "account_tenure_months": tenure,
        "merchant_cat": rng.choice(["grocery", "travel", "electronics", "utility"], n),
        "final_resolution": final_resolution,
        "is_fraud": y,
    })
    return df, {
        "split": "test",
        "source": "synthetic",
        "seed": 202601,
        "license": "CC0-1.0 (generated for study)",
        "target_column": "is_fraud",
        "problem_type": "binary_classification",
        "known_conditions": ["class_imbalance_2pct", "confirmed_post_outcome_leakage:final_resolution", "skewness"],
        "non_applicable_conditions": ["missing_gt_20pct", "datetime_ordering", "high_cardinality", "duplicates_gt_5pct", "small_n_lt_200"],
        "derived_majority_baseline_accuracy": 0.98,
        "positive_count": 20,
        "negative_count": 980,
    }


def make_test_synth_temporal_missing_dup() -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(202602)
    n_base = 368
    dates = pd.date_range("2023-01-01", periods=n_base, freq="D").astype(str)
    annual_income = rng.normal(60000, 18000, n_base).astype(float)
    miss_idx = rng.choice(n_base, size=int(0.26 * n_base), replace=False)
    annual_income[miss_idx] = np.nan
    score = rng.normal(650, 70, n_base)
    churn = (score < 600).astype(int)
    base = pd.DataFrame({
        "order_date": dates,
        "annual_income": np.round(annual_income, 2),
        "credit_score": np.round(score, 1),
        "segment": rng.choice(["basic", "plus", "pro"], n_base),
        "churn": churn,
    })
    dups = base.iloc[:32].copy()  # 32 / 400 = 8.0% duplicates
    df = pd.concat([base, dups], ignore_index=True)
    return df, {
        "split": "test",
        "source": "synthetic",
        "seed": 202602,
        "license": "CC0-1.0 (generated for study)",
        "target_column": "churn",
        "problem_type": "binary_classification",
        "known_conditions": ["datetime_ordering", "missing_gt_20pct", "duplicates_gt_5pct"],
        "non_applicable_conditions": ["high_cardinality", "small_n_lt_200"],
    }


def make_test_synth_skew_hc_outliers() -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(202603)
    n = 600
    sqft = rng.normal(1800, 400, n)
    area_sqm = sqft * 0.0929 + rng.normal(0, 1.5, n)  # r > 0.99 collinear pair
    price = np.exp(7.5 + 0.002 * sqft + rng.normal(0, 0.45, n))
    outlier_idx = rng.choice(n, size=36, replace=False)  # 6% extreme outliers
    price[outlier_idx] *= 5.0
    zips = [f"ZIP_{i:03d}" for i in range(80)]  # 80 unique > 50 threshold
    df = pd.DataFrame({
        "sqft": np.round(sqft, 1),
        "area_sqm": np.round(area_sqm, 2),
        "zip_code": rng.choice(zips, n),
        "bedrooms": rng.integers(1, 6, n),
        "price": np.round(price, 2),
    })
    return df, {
        "split": "test",
        "source": "synthetic",
        "seed": 202603,
        "license": "CC0-1.0 (generated for study)",
        "target_column": "price",
        "problem_type": "regression",
        "known_conditions": ["skewness", "outliers_gt_5pct", "high_cardinality_80", "multicollinearity"],
        "non_applicable_conditions": ["missing_gt_20pct", "datetime_ordering", "duplicates_gt_5pct", "small_n_lt_200", "class_imbalance_severe"],
    }


def main() -> None:
    builders = {
        "dev_synth_missing_imbalance": make_dev_missing_imbalance,
        "dev_synth_regression_skew": make_dev_regression_skew,
        "test_skl_breast_cancer": make_test_skl_breast_cancer,
        "test_skl_diabetes": make_test_skl_diabetes,
        "test_skl_wine": make_test_skl_wine,
        "test_synth_imbalance_leakage": make_test_synth_imbalance_leakage,
        "test_synth_temporal_missing_dup": make_test_synth_temporal_missing_dup,
        "test_synth_skew_hc_outliers": make_test_synth_skew_hc_outliers,
    }
    manifest: dict[str, dict] = {}
    for name, fn in builders.items():
        df, meta = fn()
        split_dir = DATA_DIR / meta["split"]
        split_dir.mkdir(parents=True, exist_ok=True)
        path = split_dir / f"{name}.csv"
        df.to_csv(path, index=False)
        meta["dataset_id"] = name
        meta["path"] = str(path.relative_to(STUDY_ROOT))
        meta["rows"] = int(len(df))
        meta["columns"] = int(len(df.columns))
        meta["column_names"] = list(df.columns)
        meta["missing_cells_pct"] = round(float(df.isna().sum().sum() / (len(df) * len(df.columns)) * 100), 2)
        meta["duplicate_pct"] = round(float(df.duplicated().sum() / len(df) * 100), 2)
        meta["sha256"] = sha256_file(path)
        manifest[name] = meta

    manifest_path = DATA_DIR / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {len(manifest)} datasets and manifest to {manifest_path}")


if __name__ == "__main__":
    main()
