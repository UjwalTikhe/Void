from __future__ import annotations
from app.db.repositories.profile_repository import DatasetProfileModel
from app.engines.intent_parser.schemas import IntentModel
from app.engines.problem_detection.schemas import ProblemStatement
from app.engines.preprocessing.schemas import PreprocessingStep, PreprocessingPlan

PROBLEM_SLUGS = {
    "duplicates", "constant_columns", "leakage", "missing_values",
    "numeric_as_text", "high_cardinality", "skewness", "outliers",
    "multicollinearity", "class_imbalance", "data_volume",
    "fairness_outcome_disparity", "fairness_group_representation",
}


class PreprocessingService:
    def recommend(
        self,
        profile: DatasetProfileModel,
        problems: list[ProblemStatement],
        intent: IntentModel,
    ) -> PreprocessingPlan:
        by_type: dict[str, ProblemStatement] = {p.problem_type: p for p in problems}
        steps: list[PreprocessingStep] = []
        order = 0

        def add(action, title, columns, params, rationale, addresses):
            nonlocal order
            order += 1
            steps.append(PreprocessingStep(
                order=order, action=action, title=title, columns=columns,
                params=params, rationale=rationale, addresses=addresses,
            ))

        # 1. Remove duplicates first so later statistics are not inflated.
        if "duplicates" in by_type:
            add("deduplication", "Remove duplicate rows", [],
                {},
                by_type["duplicates"].description, "duplicates")

        # 2. Drop identifiers, leakage-prone and constant columns.
        drop_cols = []
        for slug in ("leakage", "constant_columns"):
            if slug in by_type:
                drop_cols.extend(by_type[slug].evidence_columns)
        if drop_cols:
            drop_cols = sorted(set(drop_cols))
            add("drop_column", "Drop identifier / constant columns", drop_cols,
                {"keep": False},
                "Identifier and constant columns carry no generalizable signal and risk "
                "leakage or inflate dimensionality without adding information.", "leakage")

        # 3. Convert numeric-as-text columns.
        if "numeric_as_text" in by_type:
            add("type_conversion", "Convert numeric text to numbers",
                by_type["numeric_as_text"].evidence_columns,
                {"target_dtype": "float64"},
                by_type["numeric_as_text"].description, "numeric_as_text")

        # 4. Impute missing values with a per-column strategy.
        if "missing_values" in by_type:
            for col in self._imputation_steps(profile, by_type["missing_values"].evidence_columns):
                add(*col)

        # 5. Encode categoricals.
        encoded = self._encoding_steps(profile, by_type, intent)
        for step in encoded:
            add(*step)

        # 6. Stabilize skewed distributions.
        if "skewness" in by_type:
            add("skew_transform", "Apply a skew-reducing transform",
                by_type["skewness"].evidence_columns,
                {"method": "signed_log1p"},
                "A signed log transform (sign(x) * log1p(|x|)) reduces the influence of "
                "long tails for scale-sensitive models.", "skewness")

        # 7. Treat outliers.
        if "outliers" in by_type:
            add("outlier_treatment", "Clip extreme outliers",
                by_type["outliers"].evidence_columns,
                {"method": "iqr_clip"},
                "Clipping values to the 1.5x interquartile range fences limits the influence "
                "of extreme values while preserving the bulk of the data.", "outliers")

        # 8. Scale features when the task involves distance- or gradient-based models.
        num_cols = [c.name for c in profile.columns
                    if c.inferred_semantic_type == "numerical"]
        scale_sensitive = intent.problem_type in (
            "binary_classification", "multiclass_classification", "regression", "clustering")
        if scale_sensitive and num_cols:
            method = "robust" if "outliers" in by_type else "standard"
            add("scaling", f"Scale numerical features ({method} scaler)", num_cols,
                {"method": method},
                "Scaling puts numerical features on a comparable range, which distance- and "
                "gradient-based models (logistic regression, SVM, k-NN, k-Means, PCA, neural "
                "networks) require to perform well.", "data_volume")

        # 9. Expand datetime columns into usable features.
        dt_cols = [c.name for c in profile.columns
                   if c.inferred_semantic_type == "datetime"
                   and c.name not in drop_cols]
        if dt_cols and intent.problem_type != "time_series":
            add("datetime_features", "Extract date parts from datetime columns", dt_cols,
                {"parts": ["year", "month", "day", "dayofweek"]},
                "Tree and linear models cannot use raw timestamps directly; year, month, day "
                "and weekday often carry the usable signal.", "data_volume")

        # 10. Address class imbalance.
        if "class_imbalance" in by_type:
            add("imbalance_handling", "Counter class imbalance", [],
                {"strategies": ["class_weight", "resampling", "threshold_tuning"]},
                by_type["class_imbalance"].description, "class_imbalance")

        # 11. Fairness handling note.
        fairness_cols = []
        for slug in ("fairness_outcome_disparity", "fairness_group_representation"):
            if slug in by_type:
                fairness_cols.extend(by_type[slug].evidence_columns)
        if fairness_cols:
            add("fairness_review", "Review sensitive attributes", sorted(set(fairness_cols)),
                {"options": ["exclude_from_features", "keep_and_monitor"]},
                "Sensitive attributes were detected. Decide whether to exclude them from "
                "features or keep them and monitor outcomes across groups.", "fairness")

        return PreprocessingPlan(steps=steps)

    def _imputation_steps(self, profile, columns):
        steps = []
        cols = {c.name: c for c in profile.columns}
        for name in columns:
            col = cols.get(name)
            if col is None:
                continue
            if col.inferred_semantic_type == "numerical":
                skew = col.numerical_stats.skewness if col.numerical_stats else None
                strategy = "median" if (skew is not None and abs(skew) > 1) else "mean"
                rationale = (f"'{name}' is numeric; {strategy} imputation preserves the "
                             "distribution better than a constant." if strategy == "median"
                             else f"'{name}' is numeric and roughly symmetric; mean imputation is stable.")
                steps.append(("imputation", f"Impute '{name}' ({strategy})", [name],
                              {"strategy": strategy}, rationale, "missing_values"))
            else:
                steps.append(("imputation", f"Impute '{name}' (mode/'Unknown')", [name],
                              {"strategy": "mode", "fallback": "Unknown"},
                              f"'{name}' is categorical; filling with the most common value or an "
                              "'Unknown' level keeps the column usable.", "missing_values"))
        return steps

    def _encoding_steps(self, profile, by_type, intent):
        steps = []
        cols = {c.name: c for c in profile.columns}
        low_card, high_card = [], []
        for c in profile.columns:
            if c.inferred_semantic_type == "categorical" and c.categorical_stats:
                if c.categorical_stats.category_count > 50:
                    high_card.append(c.name)
                else:
                    low_card.append(c.name)
        if "high_cardinality" in by_type:
            high_card = by_type["high_cardinality"].evidence_columns
            steps.append(("encoding", "Frequency-encode high-cardinality columns", high_card,
                          {"method": "frequency"},
                          "Replacing rare category levels with their observed frequency avoids "
                          "adding hundreds of one-hot columns.", "high_cardinality"))
            low_card = [c for c in low_card if c not in set(high_card)]
        if low_card:
            steps.append(("encoding", "One-hot encode low-cardinality columns", low_card,
                          {"method": "one_hot"},
                          "One-hot encoding represents each category level as its own binary "
                          "feature, which linear and distance-based models require.", "high_cardinality"))
        return steps
