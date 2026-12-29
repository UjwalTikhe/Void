from __future__ import annotations
import re
import pandas as pd
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository, DatasetProfileModel
from app.engines.dataio import load_dataframe
from app.engines.quality_fairness.schemas import (
    QualityIssue,
    FairnessFinding,
    QualityReportModel,
)

SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"

DEDUCTIONS = {SEVERITY_CRITICAL: 15, SEVERITY_WARNING: 7, SEVERITY_INFO: 2}

# Column-name fragments that indicate potentially sensitive attributes.
SENSITIVE_LEXICON = [
    "gender", "sex", "race", "ethnic", "religion", "religious",
    "marital", "nationality", "citizen", "citizenship", "disability",
    "pregnancy", "pregnant", "veteran", "transgender", "sexual",
    "zip", "postcode", "postal",
]

_NUMERIC_STRING_RE = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")


class QualityFairnessService:
    ENGINE_VERSION = "1.0.0"

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.dataset_repo = DatasetRepository(db)
        self.profile_repo = ProfileRepository(db)

    async def analyze(
        self, dataset_id: str, target_column: str | None = None
    ) -> QualityReportModel:
        dataset = await self.dataset_repo.get(dataset_id)
        if not dataset:
            raise ValueError(f"Dataset {dataset_id} not found")
        profile = await self.profile_repo.find_by_dataset(dataset_id)
        if not profile:
            raise ValueError("Dataset must be profiled before quality analysis")
        df = load_dataframe(dataset.storage_path, dataset.file_type, dataset.selected_sheet)
        return self.build_report(dataset_id, profile, df, target_column)

    def build_report(
        self,
        dataset_id: str,
        profile: DatasetProfileModel,
        df: pd.DataFrame,
        target_column: str | None = None,
    ) -> QualityReportModel:
        issues: list[QualityIssue] = []
        issues.extend(self._check_missing(profile))
        issues.extend(self._check_duplicates(profile))
        issues.extend(self._check_outliers(profile))
        issues.extend(self._check_constant_columns(profile))
        issues.extend(self._check_leakage(profile, target_column))
        issues.extend(self._check_cardinality(profile))
        issues.extend(self._check_class_imbalance(profile, df, target_column))
        issues.extend(self._check_skewness(profile))
        issues.extend(self._check_multicollinearity(profile))
        issues.extend(self._check_data_volume(profile))
        issues.extend(self._check_numeric_as_text(profile))

        sensitive = self._detect_sensitive_attributes(profile, target_column)
        fairness = self._fairness_findings(df, sensitive, target_column)

        score = self._compute_score(issues, fairness)
        return QualityReportModel(
            dataset_id=dataset_id,
            row_count=profile.row_count,
            column_count=profile.column_count,
            overall_score=score,
            issues=issues,
            fairness=fairness,
            sensitive_attributes=sensitive,
            engine_version=self.ENGINE_VERSION,
        )

    # ---------- Data quality checks ----------

    def _check_missing(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            if col.missing_percentage > 30:
                issues.append(QualityIssue(
                    check="missing_values", severity=SEVERITY_CRITICAL,
                    title=f"'{col.name}' is mostly missing",
                    message=f"{col.missing_percentage:.1f}% of values in '{col.name}' are missing "
                            f"({col.missing_count} of {profile.row_count} rows). Consider dropping the column or investigating collection.",
                    columns=[col.name],
                    evidence={"missing_count": col.missing_count, "missing_percentage": col.missing_percentage},
                ))
            elif col.missing_percentage > 3:
                issues.append(QualityIssue(
                    check="missing_values", severity=SEVERITY_WARNING,
                    title=f"'{col.name}' has substantial missing values",
                    message=f"{col.missing_percentage:.1f}% of values in '{col.name}' are missing "
                            f"({col.missing_count} rows). Imputation is recommended before modeling.",
                    columns=[col.name],
                    evidence={"missing_count": col.missing_count, "missing_percentage": col.missing_percentage},
                ))
        if profile.missing_cells_percentage > 10:
            issues.append(QualityIssue(
                check="missing_values", severity=SEVERITY_WARNING,
                title="High overall missingness",
                message=f"{profile.missing_cells_percentage:.1f}% of all cells are empty "
                        f"({profile.missing_cells_total} cells). A coherent imputation strategy is required.",
                evidence={"missing_cells_total": profile.missing_cells_total,
                          "missing_cells_percentage": profile.missing_cells_percentage},
            ))
        return issues

    def _check_duplicates(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        if profile.duplicate_rows == 0:
            return []
        if profile.duplicate_percentage > 20:
            sev = SEVERITY_CRITICAL
            title = "Heavy duplicate rows"
        elif profile.duplicate_percentage > 5:
            sev = SEVERITY_WARNING
            title = "Duplicate rows detected"
        else:
            sev = SEVERITY_INFO
            title = "Some duplicate rows detected"
        return [QualityIssue(
            check="duplicates", severity=sev, title=title,
            message=f"{profile.duplicate_rows} rows ({profile.duplicate_percentage:.1f}%) are exact duplicates. "
                    "Duplicates can skew statistics and should usually be removed.",
            evidence={"duplicate_rows": profile.duplicate_rows,
                      "duplicate_percentage": profile.duplicate_percentage},
        )]

    def _check_outliers(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            stats = col.numerical_stats
            if not stats or stats.outlier_count == 0:
                continue
            pct = (stats.outlier_count / profile.row_count) * 100 if profile.row_count else 0
            if pct > 5:
                issues.append(QualityIssue(
                    check="outliers", severity=SEVERITY_WARNING,
                    title=f"'{col.name}' contains many outliers",
                    message=f"{stats.outlier_count} values ({pct:.1f}%) fall outside the interquartile range. "
                            "Outlier-robust models or treatment are advised.",
                    columns=[col.name],
                    evidence={"outlier_count": stats.outlier_count, "outlier_percentage": pct},
                ))
        return issues

    def _check_constant_columns(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            if col.unique_count <= 1:
                issues.append(QualityIssue(
                    check="constant_column", severity=SEVERITY_CRITICAL,
                    title=f"'{col.name}' is constant",
                    message=f"'{col.name}' has a single unique value and carries no signal. It should be dropped.",
                    columns=[col.name],
                    evidence={"unique_count": col.unique_count},
                ))
        return issues

    def _check_leakage(self, profile: DatasetProfileModel, target_column: str | None) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            if col.name == target_column:
                continue
            near_unique = profile.row_count > 0 and col.unique_count >= 0.9 * profile.row_count
            if col.inferred_semantic_type == "id" or (near_unique and col.unique_count > 50):
                issues.append(QualityIssue(
                    check="leakage", severity=SEVERITY_WARNING,
                    title=f"'{col.name}' looks like an identifier",
                    message=f"'{col.name}' has {col.unique_count} unique values, close to one per row. "
                            "Identifiers carry leakage risk and should be excluded from features.",
                    columns=[col.name],
                    evidence={"unique_count": col.unique_count},
                ))
        return issues

    def _check_cardinality(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            if col.inferred_semantic_type == "categorical" and col.categorical_stats:
                cc = col.categorical_stats.category_count
                if cc > 50:
                    issues.append(QualityIssue(
                        check="high_cardinality", severity=SEVERITY_WARNING,
                        title=f"'{col.name}' has high cardinality",
                        message=f"'{col.name}' has {cc} distinct categories. One-hot encoding would add many "
                                "dimensions; consider frequency/target encoding or grouping rare levels.",
                        columns=[col.name],
                        evidence={"category_count": cc},
                    ))
        return issues

    def _check_class_imbalance(
        self, profile: DatasetProfileModel, df: pd.DataFrame, target_column: str | None
    ) -> list[QualityIssue]:
        if not target_column or target_column not in df.columns:
            return []
        col = next((c for c in profile.columns if c.name == target_column), None)
        if not col or col.inferred_semantic_type not in ("boolean", "categorical"):
            return []
        counts = df[target_column].dropna().value_counts()
        total = int(counts.sum())
        if total == 0 or len(counts) < 2:
            return []
        minority = int(counts.min())
        ratio = minority / total
        if ratio < 0.05:
            sev = SEVERITY_CRITICAL
            title = "Severe class imbalance in target"
        elif ratio < 0.2:
            sev = SEVERITY_WARNING
            title = "Class imbalance in target"
        else:
            return []
        return [QualityIssue(
            check="class_imbalance", severity=sev, title=title,
            message=f"The least common class of '{col.name}' is only {ratio * 100:.1f}% of labeled rows "
                    f"({len(counts)} classes). Use class weights, resampling, or "
                    "adjusted decision thresholds so the minority class is not ignored.",
            columns=[col.name],
            evidence={"minority_ratio": ratio, "class_count": len(counts)},
        )]

    def _check_skewness(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            stats = col.numerical_stats
            if stats and stats.skewness is not None and abs(stats.skewness) > 2:
                issues.append(QualityIssue(
                    check="skewness", severity=SEVERITY_INFO,
                    title=f"'{col.name}' is strongly skewed",
                    message=f"'{col.name}' has skewness {stats.skewness:.2f}. A log or power transform can help "
                            "scale-sensitive models.",
                    columns=[col.name],
                    evidence={"skewness": stats.skewness},
                ))
        return issues

    def _check_multicollinearity(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        corr = profile.correlation_matrix
        if not corr:
            return []
        pairs = []
        seen = set()
        for a, row in corr.items():
            for b, val in row.items():
                if a == b or (b, a) in seen:
                    continue
                seen.add((a, b))
                if abs(val) >= 0.9:
                    pairs.append((a, b, round(val, 3)))
        if not pairs:
            return []
        cols = sorted({c for pair in pairs for c in pair[:2]})
        return [QualityIssue(
            check="multicollinearity", severity=SEVERITY_WARNING,
            title="Highly correlated feature pairs",
            message=f"{len(pairs)} feature pair(s) have |correlation| >= 0.9 (e.g. "
                    f"{', '.join(f'{a}-{b} ({v})' for a, b, v in pairs[:3])}). Correlated features inflate variance "
                    "in linear models; consider dropping or combining them.",
            columns=cols,
            evidence={"pairs": pairs},
        )]

    def _check_data_volume(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        if profile.row_count < 100:
            issues.append(QualityIssue(
                check="data_volume", severity=SEVERITY_CRITICAL,
                title="Very small dataset",
                message=f"Only {profile.row_count} rows are available. Complex models will overfit; prefer simple, "
                        "highly regularized algorithms.",
                evidence={"row_count": profile.row_count},
            ))
        elif profile.row_count < 500:
            issues.append(QualityIssue(
                check="data_volume", severity=SEVERITY_WARNING,
                title="Small dataset",
                message=f"{profile.row_count} rows is a modest sample. Keep models simple and validate carefully.",
                evidence={"row_count": profile.row_count},
            ))
        if profile.row_count > 0 and profile.column_count / profile.row_count > 0.1:
            issues.append(QualityIssue(
                check="data_volume", severity=SEVERITY_INFO,
                title="Many features relative to rows",
                message=f"{profile.column_count} columns for {profile.row_count} rows is feature-rich relative to "
                        "sample size. Dimensionality reduction or feature selection may help.",
                evidence={"column_count": profile.column_count, "row_count": profile.row_count},
            ))
        return issues

    def _check_numeric_as_text(self, profile: DatasetProfileModel) -> list[QualityIssue]:
        issues = []
        for col in profile.columns:
            if col.inferred_semantic_type != "categorical" or not col.sample_values:
                continue
            samples = [str(v) for v in col.sample_values if v is not None]
            if samples and all(_NUMERIC_STRING_RE.match(v.strip()) for v in samples):
                issues.append(QualityIssue(
                    check="numeric_as_text", severity=SEVERITY_INFO,
                    title=f"'{col.name}' stores numbers as text",
                    message=f"Sample values of '{col.name}' look numeric but the column is stored as text. "
                            "Converting to a numeric type will make it usable as a feature.",
                    columns=[col.name],
                ))
        return issues

    # ---------- Fairness ----------

    def _detect_sensitive_attributes(
        self, profile: DatasetProfileModel, target_column: str | None
    ) -> list[str]:
        sensitive = []
        for col in profile.columns:
            if col.name == target_column:
                continue
            name = col.name.lower()
            if any(token in name for token in SENSITIVE_LEXICON):
                sensitive.append(col.name)
        return sensitive

    def _fairness_findings(
        self, df: pd.DataFrame, sensitive: list[str], target_column: str | None
    ) -> list[FairnessFinding]:
        findings = []
        for attr in sensitive:
            if attr not in df.columns:
                continue
            series = df[attr]
            non_null = series.dropna()
            if non_null.empty:
                continue
            # Representation check
            value_counts = non_null.value_counts(normalize=True)
            if not value_counts.empty:
                smallest_share = float(value_counts.min())
                if smallest_share < 0.05:
                    findings.append(FairnessFinding(
                        attribute=attr, finding_type="representation",
                        message=f"The smallest group of '{attr}' is only {smallest_share * 100:.1f}% of rows, "
                                "so any per-group analysis will be unreliable.",
                        metric={"smallest_group_share": smallest_share,
                                "group_count": int(non_null.nunique())},
                    ))
            # Outcome check
            if target_column and target_column in df.columns:
                target = df[target_column]
                if target.nunique(dropna=True) == 2:
                    positive = self._positive_label(target)
                    tmp = pd.DataFrame({"g": non_null, "t": target[non_null.index]}).dropna()
                    if not tmp.empty:
                        rates = tmp.groupby("g")["t"].apply(lambda s: (s == positive).mean())
                        if len(rates) >= 2:
                            dpd = float(rates.max() - rates.min())
                            if dpd > 0.1:
                                findings.append(FairnessFinding(
                                    attribute=attr, finding_type="outcome",
                                    message=f"The positive rate of '{target_column}' differs by {dpd * 100:.1f} "
                                            f"percentage points across '{attr}' groups. Review whether the target "
                                            "definition or sampling introduces disparate outcomes.",
                                    metric={"demographic_parity_difference": round(dpd, 4),
                                            "rates": {str(k): round(float(v), 4) for k, v in rates.items()}},
                                ))
                # Missingness of target within groups
                miss = df[[attr, target_column]].isna()
                if miss[target_column].any():
                    tgt_miss_by_group = miss.groupby(miss[attr])[target_column].mean()
                    if len(tgt_miss_by_group) >= 2:
                        spread = float(tgt_miss_by_group.max() - tgt_miss_by_group.min())
                        if spread > 0.1:
                            findings.append(FairnessFinding(
                                attribute=attr, finding_type="missingness",
                                message=f"Missing rate of '{target_column}' varies by up to "
                                        f"{spread * 100:.1f} percentage points across '{attr}' groups, which can "
                                        "bias group-level conclusions.",
                                metric={"missing_rate_spread": round(spread, 4)},
                            ))
        return findings

    @staticmethod
    def _positive_label(series: pd.Series):
        vals = list(series.dropna().unique())
        for preferred in (1, "1", "yes", "Yes", "true", "True", "Y", "y"):
            if preferred in vals:
                return preferred
        return vals[-1]

    # ---------- Scoring ----------

    def _compute_score(self, issues: list[QualityIssue], fairness: list[FairnessFinding]) -> float:
        score = 100.0
        for issue in issues:
            score -= DEDUCTIONS.get(issue.severity, 0)
        # Fairness outcome findings are treated as warnings for scoring.
        for finding in fairness:
            if finding.finding_type in ("outcome", "missingness"):
                score -= DEDUCTIONS[SEVERITY_WARNING]
            else:
                score -= DEDUCTIONS[SEVERITY_INFO]
        return max(0.0, round(score, 1))
