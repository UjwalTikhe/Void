"""Compiles dataset profiling results into OKF (Open Knowledge Fabric) dossiers.

Each dataset produces Markdown dossiers plus structured metadata: data quality,
problem type, preprocessing notes, model notes and pitfalls. The assistant
answers questions by reading these dossiers instead of inventing numbers.
"""

from __future__ import annotations

import html
import math
import os
import re
from pathlib import Path
from typing import Any, Optional


class OKFDatasetCompiler:
    """Compiles a dataset profile into organized, relational OKF knowledge dossiers."""

    def __init__(self, storage_dir: Optional[Path | str] = None, base_dir: Optional[Path | str] = None) -> None:
        effective_dir = base_dir or storage_dir
        if effective_dir:
            self.storage_dir = Path(effective_dir)
        else:
            self.storage_dir = Path.home() / ".datamentor" / "okf"

    def compile_bundle(self, project_id: str, dataset: dict[str, Any]) -> dict[str, Any]:
        """Convenience method accepting project_id first."""
        return self.compile_all(dataset, project_id)

    def compile_all(self, dataset: dict[str, Any], project_id: str = "default") -> dict[str, Any]:
        """Compile and persist all 6 OKF knowledge dossiers for a given dataset."""
        project_dir = self.storage_dir / str(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)

        overview_md = self._generate_overview(dataset)
        quality_md = self._generate_quality_dossier(dataset)
        target_md = self._generate_target_blueprint(dataset)
        preprocessing_md = self._generate_preprocessing_playbook(dataset)
        ml_playbook_md = self._generate_ml_methodology(dataset)
        exceptions_md = self._generate_pitfalls_and_exceptions(dataset)

        files = {
            "01_dataset_overview.md": overview_md,
            "02_data_quality_and_anomalies.md": quality_md,
            "03_target_and_task_blueprint.md": target_md,
            "04_preprocessing_and_pipeline.md": preprocessing_md,
            "05_ml_methodology_playbook.md": ml_playbook_md,
            "06_pitfalls_exceptions_and_rules.md": exceptions_md,
        }

        file_paths = {}
        for filename, content in files.items():
            path = project_dir / filename
            try:
                path.write_text(content, encoding="utf-8")
                file_paths[filename] = str(path)
            except OSError:
                pass

        target_info = self._detect_target(dataset)
        problem_type = self._detect_problem_type(dataset, target_info.get("name"))

        return {
            "project_id": project_id,
            "output_dir": str(project_dir),
            "okf_directory": str(project_dir),
            "dossiers": list(files.keys()),
            "files": files,
            "file_paths": file_paths,
            "detected_target": target_info,
            "detected_problem_type": problem_type,
            "compiled_at": dataset.get("profiled_at", ""),
        }

    # ------------------------------------------------------------------
    # Dossier Generators
    # ------------------------------------------------------------------

    def _generate_overview(self, dataset: dict[str, Any]) -> str:
        filename = dataset.get("filename", "Dataset")
        rows = int(dataset.get("row_count", 0))
        cols = int(dataset.get("column_count", 0))
        missing_pct = float(dataset.get("missing_percentage", 0.0))
        duplicate_pct = float(dataset.get("duplicate_percentage", 0.0))
        size_bytes = dataset.get("file_size_bytes", 0)
        columns = dataset.get("columns", [])

        numeric_cols = [c for c in columns if c.get("inferred_type") == "numerical"]
        cat_cols = [c for c in columns if c.get("inferred_type") == "categorical"]
        date_cols = [c for c in columns if c.get("inferred_type") == "datetime"]
        text_cols = [c for c in columns if c.get("inferred_type") == "text"]

        size_mb = size_bytes / (1024 * 1024) if size_bytes else 0

        lines = [
            f"# [OKF DOSSIER 01] DATASET OVERVIEW & SCHEMA SPECIFICATION",
            f"**File**: `{filename}` | **Format**: Tabular Structure | **Disk Footprint**: {size_mb:.2f} MB",
            f"**Dimensions**: {rows:,} rows × {cols:,} columns",
            "",
            "## 1. Executive Summary",
            f"This dataset contains {rows:,} sample records across {cols} attributes. "
            f"Of the total cells, {missing_pct:.2f}% are missing and duplicate rows account for {duplicate_pct:.2f}%.",
            "",
            "## 2. Feature Type Breakdown",
            f"- **Numerical Features ({len(numeric_cols)})**: {', '.join([c.get('name', '') for c in numeric_cols]) or 'None'}",
            f"- **Categorical Features ({len(cat_cols)})**: {', '.join([c.get('name', '') for c in cat_cols]) or 'None'}",
            f"- **Datetime Features ({len(date_cols)})**: {', '.join([c.get('name', '') for c in date_cols]) or 'None'}",
            f"- **Free Text Features ({len(text_cols)})**: {', '.join([c.get('name', '') for c in text_cols]) or 'None'}",
            "",
            "## 3. Data Dictionary Preview",
            "| Column Name | Inferred Type | Missing % | Unique Count | Sample Values |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]

        for col in columns[:30]:
            name = col.get("name", "")
            itype = col.get("inferred_type", "unknown")
            mpct = f"{float(col.get('missing_percentage', 0)):.1f}%"
            ucnt = f"{int(col.get('unique_count', 0)):,}"
            samples = ", ".join(str(v) for v in col.get("sample_values", [])[:3])
            lines.append(f"| `{name}` | {itype} | {mpct} | {ucnt} | {samples} |")

        if len(columns) > 30:
            lines.append(f"*(...and {len(columns) - 30} additional columns catalogued)*")

        return "\n".join(lines)

    def _generate_quality_dossier(self, dataset: dict[str, Any]) -> str:
        columns = dataset.get("columns", [])
        rows = int(dataset.get("row_count", 0))
        missing_pct = float(dataset.get("missing_percentage", 0.0))
        duplicate_pct = float(dataset.get("duplicate_percentage", 0.0))

        high_missing = [c for c in columns if float(c.get("missing_percentage", 0)) >= 20.0]
        mod_missing = [c for c in columns if 0.0 < float(c.get("missing_percentage", 0)) < 20.0]
        high_cardinality = [
            c for c in columns
            if c.get("inferred_type") == "categorical" and int(c.get("unique_count", 0)) > 25
        ]
        constant_cols = [c for c in columns if int(c.get("unique_count", 0)) <= 1 and rows > 1]
        id_like_cols = [
            c for c in columns
            if re.search(r"\b(id|uuid|pk|guid|index|row_id|cust_id)\b", c.get("name", "").lower())
            or (c.get("inferred_type") == "numerical" and int(c.get("unique_count", 0)) == rows and rows > 10)
        ]

        # Calculate a deterministic health score
        health_penalty = (missing_pct * 1.5) + (duplicate_pct * 2.0) + (len(constant_cols) * 5) + (len(high_missing) * 4)
        health_score = max(10, min(100, int(100 - health_penalty)))
        health_verdict = "EXCELLENT" if health_score >= 85 else ("GOOD" if health_score >= 70 else ("FAIR" if health_score >= 50 else "CRITICAL ATTENTION NEEDED"))

        lines = [
            f"# [OKF DOSSIER 02] DATA QUALITY & INTEGRITY AUDIT",
            f"**Data Health Rating**: {health_score}/100 · **Verdict**: {health_verdict}",
            "",
            "## 1. Missingness Profile",
            f"- **Overall Missing Rate**: {missing_pct:.2f}%",
        ]

        if high_missing:
            lines.append("###  Critical Missingness (>20% data lost):")
            for c in high_missing:
                lines.append(f"- Column `{c.get('name')}`: {float(c.get('missing_percentage', 0)):.1f}% missing. *Action: Assess feature importance; drop if non-essential or create explicit missingness indicator.*")
        else:
            lines.append("-  No columns suffer from severe missingness (>20%).")

        if mod_missing:
            lines.append("### ℹ Moderate Missingness (0% - 20%):")
            for c in mod_missing:
                lines.append(f"- Column `{c.get('name')}`: {float(c.get('missing_percentage', 0)):.1f}% missing. *Action: Impute via median (numeric) or mode/constant (categorical).*")

        lines.extend([
            "",
            "## 2. Cardinality & Variance Anomalies",
        ])

        if high_cardinality:
            lines.append("###  High Cardinality Categoricals (>25 distinct levels):")
            for c in high_cardinality:
                lines.append(f"- Column `{c.get('name')}`: {c.get('unique_count')} unique categories. *Warning: One-hot encoding here will induce severe sparsity / curse of dimensionality. Use Target Encoding or frequency binning.*")
        else:
            lines.append("-  Categorical variables have reasonable cardinality for standard encoding.")

        if constant_cols:
            lines.append("###  Zero-Variance / Constant Columns:")
            for c in constant_cols:
                lines.append(f"- Column `{c.get('name')}`: contains <= 1 unique value across all rows. *Mandatory Action: Drop this column immediately as it provides zero predictive variance.*")
        else:
            lines.append("-  No zero-variance / dead columns detected.")

        if id_like_cols:
            lines.append("###  Identifiers & Leakage Hazards:")
            for c in id_like_cols:
                lines.append(f"- Column `{c.get('name')}`: Appears to be an arbitrary ID or index. *Caution: Do NOT train machine learning models on raw record identifiers.*")

        return "\n".join(lines)

    def _generate_target_blueprint(self, dataset: dict[str, Any]) -> str:
        target_info = self._detect_target(dataset)
        target_name = target_info.get("name")
        problem_type = self._detect_problem_type(dataset, target_name)
        target_col = target_info.get("column", {})

        lines = [
            f"# [OKF DOSSIER 03] TARGET SELECTION & TASK BLUEPRINT",
            f"**Candidate Target Feature**: `{target_name or 'Not explicitly identified'}`",
            f"**Formulated ML Problem Type**: `{problem_type.replace('_', ' ').upper()}`",
            f"**Selection Confidence**: {target_info.get('confidence', 0):.0%}",
            "",
            "## 1. Target Attribute Analysis",
        ]

        if target_col:
            itype = target_col.get("inferred_type", "unknown")
            ucnt = target_col.get("unique_count", 0)
            lines.append(f"- **Data Type**: {itype}")
            lines.append(f"- **Unique Classes/Values**: {ucnt}")

            if itype == "categorical" or ucnt <= 10:
                top_cats = target_col.get("top_categories", [])
                if top_cats:
                    lines.append("- **Class Distribution**:")
                    total = sum(item.get("count", 0) for item in top_cats) or 1
                    for item in top_cats:
                        cnt = item.get("count", 0)
                        pct = (cnt / total) * 100
                        lines.append(f"  - `{item.get('value')}`: {cnt:,} records ({pct:.1f}%)")

                    # Check imbalance
                    counts = [item.get("count", 0) for item in top_cats]
                    if len(counts) >= 2 and max(counts) / max(1, min(counts)) > 2.5:
                        minority_pct = (min(counts) / total) * 100
                        lines.append(f"\n **Class Imbalance Detected**: The minority class represents only {minority_pct:.1f}% of data. "
                                     "Accuracy is a deceptive metric here. Enforce Stratified K-Fold and optimize PR-AUC or F1-Score.")
            elif itype == "numerical":
                cmin = target_col.get("min", "—")
                cmax = target_col.get("max", "—")
                cmean = target_col.get("mean", "—")
                cmed = target_col.get("median", "—")
                lines.append(f"- **Summary Statistics**: Min={cmin}, Median={cmed}, Mean={cmean}, Max={cmax}")
        else:
            lines.append("No single column stands out as an obvious target. The dataset can be utilized for Unsupervised Exploratory Data Analysis, Clustering, or dimensionality reduction.")

        lines.extend([
            "",
            "## 2. Recommended Evaluation Metrics",
        ])

        if "classification" in problem_type:
            lines.extend([
                "- **Primary Metric**: **F1-Score (Macro/Weighted)** or **PR-AUC (Precision-Recall Area Under Curve)**.",
                "- **Secondary Metric**: **ROC-AUC** (measures class discrimination across all thresholds).",
                "- **Contradiction Alert**: Avoid standard Accuracy if class distribution is skewed (>65:35 ratio).",
            ])
        else:
            lines.extend([
                "- **Primary Metric**: **RMSE (Root Mean Squared Error)** — punishes large outlier mistakes severely.",
                "- **Secondary Metric**: **MAE (Mean Absolute Error)** — resilient to extreme target anomalies; represents actual average error in target units.",
                "- **Explanatory Metric**: **R² (Coefficient of Determination)** — reveals percentage of target variance explained by predictors.",
            ])

        return "\n".join(lines)

    def _generate_preprocessing_playbook(self, dataset: dict[str, Any]) -> str:
        columns = dataset.get("columns", [])
        numeric_cols = [c for c in columns if c.get("inferred_type") == "numerical"]
        cat_cols = [c for c in columns if c.get("inferred_type") == "categorical"]
        date_cols = [c for c in columns if c.get("inferred_type") == "datetime"]

        lines = [
            f"# [OKF DOSSIER 04] DATA PREPROCESSING & PIPELINE PLAYBOOK",
            "**Standard**: Production-ready, leak-free Scikit-Learn ColumnTransformer architecture.",
            "",
            "## 1. Missing Value Imputation Strategy",
        ]

        num_missing = [c for c in numeric_cols if float(c.get("missing_percentage", 0)) > 0]
        cat_missing = [c for c in cat_cols if float(c.get("missing_percentage", 0)) > 0]

        if num_missing:
            lines.append("### Numerical Features Imputation:")
            for c in num_missing:
                mean_val = c.get("mean", 0)
                med_val = c.get("median", 0)
                is_skewed = abs(mean_val - med_val) > 0.25 * max(1.0, abs(float(med_val or 1.0)))
                strategy = "Median (`SimpleImputer(strategy='median')`)" if is_skewed else "Mean (`SimpleImputer(strategy='mean')`)"
                lines.append(f"- Feature `{c.get('name')}`: Missing {c.get('missing_percentage')}% -> Use {strategy}.")
        else:
            lines.append("-  No numerical missing value imputation needed.")

        if cat_missing:
            lines.append("### Categorical Features Imputation:")
            for c in cat_missing:
                lines.append(f"- Feature `{c.get('name')}`: Missing {c.get('missing_percentage')}% -> Use Constant Fill (`SimpleImputer(strategy='constant', fill_value='missing')`) or Mode.")
        else:
            lines.append("-  No categorical missing value imputation needed.")

        lines.extend([
            "",
            "## 2. Categorical Encoding Matrix",
        ])

        low_card = [c for c in cat_cols if int(c.get("unique_count", 0)) <= 10]
        high_card = [c for c in cat_cols if int(c.get("unique_count", 0)) > 10]

        if low_card:
            low_names = ", ".join(f"`{c.get('name')}`" for c in low_card)
            lines.append(f"- **One-Hot Encoding (`handle_unknown='ignore'`)**: Applied to low-cardinality features: {low_names}.")
        if high_card:
            high_names = ", ".join(f"`{c.get('name')}`" for c in high_card)
            lines.append(f"- **Target / Frequency / Ordinal Encoding**: Applied to high-cardinality features to avoid dimensionality explosion: {high_names}.")

        lines.extend([
            "",
            "## 3. Scaling & Transformation Rules",
            "- **StandardScaler / RobustScaler**: Required ONLY for distance-based and gradient-based models (Logistic Regression, Ridge, Lasso, SVM, KNN, Neural Networks).",
            "- **Tree-Based Models Exception**: Random Forest, XGBoost, and LightGBM DO NOT require feature scaling. They split based on ranking order.",
        ])

        return "\n".join(lines)

    def _generate_ml_methodology(self, dataset: dict[str, Any]) -> str:
        rows = int(dataset.get("row_count", 0))
        cols = int(dataset.get("column_count", 0))
        target_info = self._detect_target(dataset)
        problem_type = self._detect_problem_type(dataset, target_info.get("name"))
        is_classification = "classification" in problem_type

        lines = [
            f"# [OKF DOSSIER 05] MACHINE LEARNING METHODOLOGY & ALGORITHM SELECTION",
            f"**Target Task**: {problem_type.replace('_', ' ').title()} on {rows:,} rows × {cols} features",
            "",
            "## 1. Ranked Algorithm Recommendations",
            "",
        ]

        if is_classification:
            lines.extend([
                "### Primary choice: Random Forest Classifier",
                "- **Why it's recommended**: Robust against overfitting, handles non-linear interactions natively, requires zero feature scaling, and works out of the box with mixed data types.",
                "- **Expected Speed**: Fast parallel training (`n_jobs=-1`).",
                "- **Key Hyperparameters**: `n_estimators=100`, `max_depth=12`, `min_samples_split=5`, `class_weight='balanced'`.",
                "",
                "### Higher-accuracy option: XGBoost / LightGBM",
                "- **Why it's recommended**: State-of-the-art accuracy on tabular benchmarks. Optimizes gradients directly and handles missing values natively.",
                "- **Trade-off**: Requires careful learning rate tuning to avoid overfitting.",
                "",
                "### Interpretable baseline: Logistic Regression",
                "- **Why it's recommended**: Always train a linear baseline first. If Logistic Regression scores 88% and Random Forest scores 89%, deploy Logistic Regression for maximum interpretability and microsecond inference.",
                "- **Prerequisite**: Requires One-Hot Encoding and `StandardScaler`.",
            ])
        else:
            lines.extend([
                "### Primary choice: Random Forest Regressor",
                "- **Why it's recommended**: Captures non-linear relationships without needing polynomial expansions, resilient to extreme feature outliers.",
                "- **Key Hyperparameters**: `n_estimators=100`, `max_depth=15`, `min_samples_leaf=2`.",
                "",
                "### Higher-accuracy option: Gradient Boosting / XGBoost Regressor",
                "- **Why it's recommended**: Sequential tree boosting minimizes residual loss functions directly, often yielding the lowest RMSE.",
                "",
                "### Baseline: Ridge Regression (L2)",
                "- **Why it's recommended**: Provides closed-form, transparent linear regression while preventing collinear feature weight explosion.",
                "- **Prerequisite**: Requires imputation and feature scaling (`StandardScaler`).",
            ])

        lines.extend([
            "",
            "## 2. Algorithm Comparison Matrix",
            "| Algorithm | Accuracy Potential | Interpretability | Training Speed | Needs Scaling? | Handles Nulls? |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ])

        if is_classification:
            lines.extend([
                "| **Logistic Regression** | Moderate | High | Ultra-Fast | Yes (Mandatory) | No |",
                "| **Decision Tree** | Moderate | High | Fast | No | No |",
                "| **Random Forest** | High | Medium | Fast | No | No |",
                "| **XGBoost / LightGBM** | Very High | Low | Moderate | No | Yes |",
                "| **SVM (RBF Kernel)** | High | Blackbox | Slow | Yes (Mandatory) | No |",
            ])
        else:
            lines.extend([
                "| **Linear / Ridge** | Moderate | High | Ultra-Fast | Yes (Mandatory) | No |",
                "| **Random Forest** | High | Medium | Fast | No | No |",
                "| **Gradient Boosting** | Very High | Low | Moderate | No | Yes |",
                "| **KNN Regressor** | Moderate | Low | Slow on big data | Yes (Mandatory) | No |",
            ])

        return "\n".join(lines)

    def _generate_pitfalls_and_exceptions(self, dataset: dict[str, Any]) -> str:
        columns = dataset.get("columns", [])
        missing_pct = float(dataset.get("missing_percentage", 0.0))
        rows = int(dataset.get("row_count", 0))
        target_info = self._detect_target(dataset)
        target_col = target_info.get("column", {})

        exceptions = []

        # Exception 1: Class Imbalance Accuracy Trap
        top_cats = target_col.get("top_categories", [])
        if top_cats and len(top_cats) >= 2:
            counts = [item.get("count", 0) for item in top_cats]
            total = sum(counts) or 1
            if max(counts) / max(1, min(counts)) > 2.5:
                minority_pct = (min(counts) / total) * 100
                exceptions.append({
                    "title": "THE ACCURACY PARADOX (CLASS IMBALANCE TRAP)",
                    "rule": "General Rule: Evaluate classification models using standard Accuracy.",
                    "exception": f"ACTIVE EXCEPTION TRIGGERED: The minority class in `{target_info.get('name')}` is only {minority_pct:.1f}%. "
                                 f"A naive classifier that always predicts the majority class would achieve {100 - minority_pct:.1f}% accuracy while providing zero predictive utility. "
                                 f"MANDATORY OVERRIDE: Reject Accuracy. Use Precision-Recall AUC (PR-AUC) or F1-Macro as your evaluation criterion.",
                    "severity": "CRITICAL",
                })

        # Exception 2: Tree Scaling Invariance
        exceptions.append({
            "title": "TREE ALGORITHM FEATURE SCALING INVARIANCE",
            "rule": "General Rule: Always scale numeric features with StandardScaler before modeling.",
            "exception": "ACTIVE EXCEPTION: Decision Trees, Random Forests, XGBoost, and LightGBM are invariant to monotonic scaling! "
                         "Applying StandardScaler to features before passing them to a tree model consumes memory and destroys the human readability of threshold split points without improving model accuracy.",
            "severity": "BEST PRACTICE",
        })

        # Exception 3: Data Leakage via Early Preprocessing
        exceptions.append({
            "title": "DATA LEAKAGE IN PREPROCESSING PIPELINES",
            "rule": "General Rule: Impute missing values and compute standard scalers on your whole dataframe.",
            "exception": "ACTIVE EXCEPTION: Fitting an imputer or scaler on the complete dataset before train-test split leaks distribution statistics (mean, variance) from the validation/test set into training. "
                         "MANDATORY OVERRIDE: Always split data first! Fit transformers strictly on the train fold, then transform the test fold.",
            "severity": "CRITICAL",
        })

        # Exception 4: Skewed Outlier Imputation Trap
        skewed_cols = []
        for c in columns:
            if c.get("inferred_type") == "numerical" and float(c.get("missing_percentage", 0)) > 0:
                mean_val = c.get("mean", 0)
                med_val = c.get("median", 0)
                if abs(mean_val - med_val) > 0.3 * max(1.0, abs(float(med_val or 1.0))):
                    skewed_cols.append(c.get("name"))

        if skewed_cols:
            skewed_names = ", ".join(f"`{n}`" for n in skewed_cols)
            exceptions.append({
                "title": "MEAN IMPUTATION DISTORTION ON SKEWED DATA",
                "rule": "General Rule: Fill missing numbers with column mean.",
                "exception": f"ACTIVE EXCEPTION TRIGGERED: Features {skewed_names} exhibit significant skewness and outliers. "
                             f"Mean imputation will pull imputed values into non-representative territory. "
                             f"MANDATORY OVERRIDE: Use median imputation (`SimpleImputer(strategy='median')`) or an indicator flag.",
                "severity": "WARNING",
            })

        lines = [
            f"# [OKF DOSSIER 06] PITFALLS, EXCEPTIONS & METHODOLOGICAL CONTRAINDICATIONS",
            "**Purpose**: Cross-cutting exception rules that prevent naive RAG omission and machine learning blunders.",
            "",
        ]

        for idx, exc in enumerate(exceptions, 1):
            lines.extend([
                f"## Exception {idx} [{exc['severity']}]: {exc['title']}",
                f"- **STANDARD RULE**: {exc['rule']}",
                f"- ** MANDATORY OVERRIDE**: {exc['exception']}",
                "",
            ])

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Heuristic Detection Helpers
    # ------------------------------------------------------------------

    def _detect_target(self, dataset: dict[str, Any]) -> dict[str, Any]:
        columns = dataset.get("columns", [])
        if not columns:
            return {"name": None, "confidence": 0.0, "column": {}}

        # Target keyword patterns ranked by strength
        primary_patterns = [
            r"\b(target|label|churn|churned|class|outcome|status|default|fraud|survived|converted|purchased)\b",
            r"\b(price|salary|revenue|cost|sales|total_amount|charges|expenses)\b",
            r"\b(diagnosis|disease|condition|category|sentiment)\b",
        ]
        negative_patterns = [
            r"\b(id|uuid|pk|guid|index|row_id|customer_id|user_id|order_id|date|timestamp|time|year|created_at)\b",
        ]

        best_score = -1.0
        best_col = None

        for col in columns:
            name = col.get("name", "").lower()
            score = 0.0

            # Penalize IDs
            if any(re.search(pat, name) for pat in negative_patterns):
                score -= 10.0

            # Match positive target patterns
            for weight, pat in enumerate(reversed(primary_patterns), 1):
                if re.search(pat, name):
                    score += weight * 4.0

            # Last column heuristic (common convention in ML datasets)
            if col == columns[-1]:
                score += 2.5

            # Binary or small categorical targets are very common
            ucnt = int(col.get("unique_count") or col.get("distinct_count", 0))
            if ucnt == 2:
                score += 3.0
            elif 3 <= ucnt <= 10:
                score += 1.5

            if score > best_score:
                best_score = score
                best_col = col

        if best_col and best_score > 0:
            confidence = min(0.95, max(0.40, 0.40 + (best_score * 0.05)))
            return {"name": best_col.get("name"), "confidence": confidence, "column": best_col}

        # Fallback to last column if non-id
        last = columns[-1]
        return {"name": last.get("name"), "confidence": 0.35, "column": last}

    def _detect_problem_type(self, dataset: dict[str, Any], target_name: Optional[str]) -> str:
        columns = dataset.get("columns", [])
        if not target_name:
            return "clustering_or_eda"

        target_col = next((c for c in columns if c.get("name") == target_name), None)
        if not target_col:
            return "tabular_analysis"

        itype = (target_col.get("inferred_type") or target_col.get("type", "")).lower()
        ucnt = int(target_col.get("unique_count") or target_col.get("distinct_count", 0))

        if itype in ("categorical", "category", "string", "object") or ucnt == 2:
            return "binary_classification" if ucnt == 2 else "multiclass_classification"
        elif itype in ("numerical", "numeric", "float", "integer", "int"):
            if ucnt <= 5 and int(dataset.get("row_count", 0)) > 20:
                return "multiclass_classification"
            return "continuous_regression"

        return "classification_or_regression"


# Alias for convenience
OKFCompiler = OKFDatasetCompiler
