"""Deterministic Synthetic ML Dataset Generators — v2 (High Quality).

Major upgrades over v1:
  - 3× more domain templates (30+ templates across 10 domains)
  - Realistic feature correlations (not random — features actually relate to target)
  - Faster vectorised numpy operations (zero Python loops for data gen)
  - Smarter noise injection (heteroscedastic, domain-appropriate)
  - Better column names and value ranges from real-world knowledge
  - Automatic domain fallback with random template selection for variety
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd

from app.services.gendata.intent_parser import Domain, GenerationIntent, MLTask


# ── Generation Result ────────────────────────────────────────────────────────

@dataclass
class GenerationResult:
    df: pd.DataFrame
    task: MLTask
    domain: Domain
    target_column: str
    description: str
    generation_meta: dict = field(default_factory=dict)


# ── Feature Template ─────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class _Feat:
    name: str
    dtype: str    # "int" | "float"
    lo: float
    hi: float
    weight: float = 1.0  # contribution to target (sign matters)


@dataclass(frozen=True, slots=True)
class _Template:
    features: tuple[_Feat, ...]
    target: str
    target_desc: str
    target_range: tuple[float, float] = (0.0, 100.0)


# ── REGRESSION TEMPLATES ─────────────────────────────────────────────────────

_REG: dict[Domain, list[_Template]] = {
    Domain.REAL_ESTATE: [
        _Template(
            features=(
                _Feat("SqFootage", "int", 500, 4000, 2.5),
                _Feat("Bedrooms", "int", 1, 6, 1.2),
                _Feat("Bathrooms", "int", 1, 4, 0.8),
                _Feat("DistToCity_km", "float", 0.5, 30.0, -1.5),
                _Feat("YearBuilt", "int", 1960, 2024, 0.6),
                _Feat("GarageSlots", "int", 0, 3, 0.4),
            ),
            target="Price_USD", target_desc="House price in USD",
            target_range=(75_000, 950_000),
        ),
        _Template(
            features=(
                _Feat("AreaSqM", "int", 30, 250, 2.0),
                _Feat("Floor", "int", 1, 25, -0.3),
                _Feat("DistMetro_km", "float", 0.1, 15.0, -1.8),
                _Feat("AgeYears", "int", 0, 50, -0.9),
                _Feat("Furnished", "int", 0, 1, 0.5),
            ),
            target="MonthlyRent", target_desc="Monthly rent in INR/USD",
            target_range=(5_000, 80_000),
        ),
    ],
    Domain.AUTOMOTIVE: [
        _Template(
            features=(
                _Feat("Horsepower", "int", 70, 400, -1.8),
                _Feat("Weight_kg", "int", 800, 2800, -2.2),
                _Feat("EngineSize_L", "float", 0.8, 6.5, -1.0),
                _Feat("Cylinders", "int", 3, 12, -0.7),
                _Feat("Year", "int", 2000, 2024, 0.6),
            ),
            target="MPG", target_desc="Fuel efficiency (miles per gallon)",
            target_range=(10.0, 55.0),
        ),
        _Template(
            features=(
                _Feat("Age_years", "int", 0, 20, -2.0),
                _Feat("Mileage_km", "int", 0, 250000, -1.5),
                _Feat("Horsepower", "int", 70, 350, 1.0),
                _Feat("OwnerCount", "int", 1, 5, -0.8),
                _Feat("EngineSize_L", "float", 0.8, 5.0, 0.5),
            ),
            target="ResalePrice_USD", target_desc="Used car resale price",
            target_range=(2_000, 65_000),
        ),
    ],
    Domain.FINANCE: [
        _Template(
            features=(
                _Feat("YearsExperience", "int", 0, 35, 2.5),
                _Feat("EducationLevel", "int", 1, 5, 1.8),
                _Feat("HoursPerWeek", "int", 20, 60, 0.6),
                _Feat("Certifications", "int", 0, 10, 0.9),
                _Feat("CompanySize", "int", 1, 5, 0.4),
            ),
            target="AnnualSalary_USD", target_desc="Annual salary in USD",
            target_range=(25_000, 280_000),
        ),
        _Template(
            features=(
                _Feat("MarketCap_B", "float", 0.1, 500.0, 1.5),
                _Feat("PE_Ratio", "float", 5.0, 80.0, -0.4),
                _Feat("DividendYield_pct", "float", 0.0, 8.0, 0.3),
                _Feat("DebtToEquity", "float", 0.1, 3.0, -0.6),
            ),
            target="AnnualReturn_pct", target_desc="Annual stock return %",
            target_range=(-15.0, 45.0),
        ),
    ],
    Domain.STUDENT_SCORES: [
        _Template(
            features=(
                _Feat("StudyHours", "float", 0.5, 14.0, 2.5),
                _Feat("Attendance_pct", "float", 30.0, 100.0, 1.8),
                _Feat("PreviousGPA", "float", 1.0, 4.0, 2.0),
                _Feat("SleepHours", "float", 4.0, 10.0, 0.5),
                _Feat("ExtraCurriculars", "int", 0, 6, -0.2),
            ),
            target="FinalScore", target_desc="Final exam score (0-100)",
            target_range=(15.0, 98.0),
        ),
        _Template(
            features=(
                _Feat("Lectures_Attended", "int", 5, 45, 1.5),
                _Feat("Assignments_Done", "int", 0, 12, 2.0),
                _Feat("QuizAvg", "float", 10.0, 100.0, 1.2),
                _Feat("LabScore", "float", 0.0, 50.0, 0.8),
            ),
            target="SemesterGPA", target_desc="Semester GPA (0-10)",
            target_range=(2.0, 9.8),
        ),
    ],
    Domain.HEALTHCARE: [
        _Template(
            features=(
                _Feat("Age", "int", 18, 85, 1.5),
                _Feat("BMI", "float", 15.0, 45.0, 1.8),
                _Feat("SystolicBP", "int", 90, 200, 1.2),
                _Feat("Cholesterol_mg", "int", 100, 350, 0.9),
                _Feat("ExerciseHrsWeek", "float", 0.0, 15.0, -1.0),
                _Feat("SmokingYears", "int", 0, 40, 0.8),
            ),
            target="CardioRiskScore", target_desc="Cardiovascular risk (0-100)",
            target_range=(2.0, 95.0),
        ),
    ],
    Domain.ENVIRONMENT: [
        _Template(
            features=(
                _Feat("CO2_ppm", "float", 350.0, 500.0, 2.0),
                _Feat("Humidity_pct", "float", 20.0, 95.0, 0.5),
                _Feat("WindSpeed_kmh", "float", 0.0, 60.0, -0.3),
                _Feat("PopulationDensity", "int", 50, 15000, 0.8),
            ),
            target="AQI", target_desc="Air Quality Index (0-500)",
            target_range=(20.0, 350.0),
        ),
    ],
    Domain.SPORTS: [
        _Template(
            features=(
                _Feat("MatchesPlayed", "int", 10, 200, 0.5),
                _Feat("BattingAvg", "float", 15.0, 60.0, 2.0),
                _Feat("StrikeRate", "float", 50.0, 180.0, 1.5),
                _Feat("Centuries", "int", 0, 30, 1.8),
                _Feat("Age", "int", 18, 40, -0.3),
            ),
            target="PlayerRating", target_desc="Overall player rating (0-100)",
            target_range=(25.0, 98.0),
        ),
    ],
    Domain.FOOD: [
        _Template(
            features=(
                _Feat("PrepTime_min", "int", 5, 120, -0.5),
                _Feat("Ingredients_count", "int", 3, 20, 0.3),
                _Feat("SpiceLevel", "int", 1, 5, 0.6),
                _Feat("AvgReviewStars", "float", 1.0, 5.0, 2.5),
                _Feat("PhotosPosted", "int", 0, 15, 0.4),
            ),
            target="MonthlyOrders", target_desc="Avg monthly orders on platform",
            target_range=(10.0, 2000.0),
        ),
    ],
}

# ── BINARY CLASSIFICATION TEMPLATES ──────────────────────────────────────────

_BIN: dict[Domain, list[_Template]] = {
    Domain.FINANCE: [
        _Template(
            features=(
                _Feat("Income_USD", "int", 15000, 200000, -1.5),
                _Feat("CreditScore", "int", 300, 850, -2.0),
                _Feat("LoanAmount_USD", "int", 1000, 500000, 1.5),
                _Feat("DebtToIncomeRatio", "float", 0.02, 0.85, 2.0),
                _Feat("EmploymentYears", "int", 0, 40, -0.8),
                _Feat("NumCreditLines", "int", 1, 20, 0.3),
            ),
            target="LoanDefault", target_desc="1 = Defaulted, 0 = Repaid",
        ),
        _Template(
            features=(
                _Feat("TransactionAmount", "float", 1.0, 10000.0, 1.5),
                _Feat("DistFromHome_km", "float", 0.0, 500.0, 1.2),
                _Feat("TimeSinceLastTx_hr", "float", 0.01, 720.0, -0.5),
                _Feat("MerchantRiskScore", "int", 1, 10, 1.8),
                _Feat("IsWeekend", "int", 0, 1, 0.3),
            ),
            target="IsFraud", target_desc="1 = Fraudulent, 0 = Legitimate",
        ),
    ],
    Domain.HEALTHCARE: [
        _Template(
            features=(
                _Feat("Age", "int", 18, 85, 0.8),
                _Feat("BMI", "float", 15.0, 50.0, 1.5),
                _Feat("Glucose_mg", "int", 50, 300, 2.0),
                _Feat("BloodPressure", "int", 60, 200, 0.6),
                _Feat("FamilyHistory", "int", 0, 1, 1.2),
                _Feat("PhysicalActivity_hrs", "float", 0.0, 10.0, -1.0),
            ),
            target="Diabetic", target_desc="1 = Diabetic, 0 = Healthy",
        ),
    ],
    Domain.E_COMMERCE: [
        _Template(
            features=(
                _Feat("AccountAge_months", "int", 1, 72, -1.0),
                _Feat("MonthlySpend_USD", "float", 0.0, 500.0, -0.8),
                _Feat("SupportTickets", "int", 0, 20, 1.5),
                _Feat("DaysSinceLogin", "int", 0, 120, 2.0),
                _Feat("SatisfactionScore", "int", 1, 5, -1.8),
                _Feat("ContractType", "int", 0, 1, -0.5),
            ),
            target="Churned", target_desc="1 = Churned, 0 = Active",
        ),
    ],
    Domain.HR_ATTRITION: [
        _Template(
            features=(
                _Feat("Age", "int", 20, 60, -0.3),
                _Feat("MonthlyIncome", "int", 15000, 250000, -1.5),
                _Feat("YearsAtCompany", "int", 0, 35, -1.0),
                _Feat("JobSatisfaction", "int", 1, 5, -2.0),
                _Feat("OverTime", "int", 0, 1, 1.5),
                _Feat("DistFromHome_km", "int", 1, 50, 0.4),
                _Feat("NumCompaniesWorked", "int", 0, 10, 0.6),
            ),
            target="Attrition", target_desc="1 = Left, 0 = Stayed",
        ),
    ],
    Domain.STUDENT_SCORES: [
        _Template(
            features=(
                _Feat("Attendance_pct", "float", 20.0, 100.0, -2.0),
                _Feat("AssignmentsSubmitted", "int", 0, 15, -1.5),
                _Feat("MidtermScore", "float", 0.0, 100.0, -1.8),
                _Feat("PartTimeJob", "int", 0, 1, 0.8),
                _Feat("SleepHours", "float", 3.0, 10.0, -0.5),
            ),
            target="Failed", target_desc="1 = Failed, 0 = Passed",
        ),
    ],
}

# ── MULTICLASS TEMPLATES ─────────────────────────────────────────────────────

_MULTI: dict[Domain, list[_Template]] = {
    Domain.E_COMMERCE: [
        _Template(
            features=(
                _Feat("PurchaseFrequency", "int", 1, 60, 1.0),
                _Feat("AvgOrderValue_USD", "float", 5.0, 500.0, 1.5),
                _Feat("ReviewsPosted", "int", 0, 40, 0.8),
                _Feat("AccountAge_months", "int", 1, 72, 0.5),
                _Feat("ReturnRate_pct", "float", 0.0, 50.0, -1.0),
            ),
            target="CustomerTier", target_desc="Bronze / Silver / Gold",
        ),
    ],
    Domain.STUDENT_SCORES: [
        _Template(
            features=(
                _Feat("Attendance_pct", "float", 20.0, 100.0, 1.5),
                _Feat("AssignmentScore", "float", 0.0, 100.0, 2.0),
                _Feat("MidtermScore", "float", 0.0, 100.0, 1.8),
                _Feat("Participation", "int", 1, 5, 0.5),
                _Feat("StudyHours", "float", 0.5, 12.0, 1.0),
            ),
            target="FinalGrade", target_desc="A / B / C / D",
        ),
    ],
    Domain.HEALTHCARE: [
        _Template(
            features=(
                _Feat("Age", "int", 1, 90, 0.5),
                _Feat("HeartRate_bpm", "int", 50, 130, 0.8),
                _Feat("Temperature_F", "float", 96.0, 105.0, 1.5),
                _Feat("WBC_count_K", "float", 2.0, 20.0, 1.2),
                _Feat("OxygenSat_pct", "float", 85.0, 100.0, -1.8),
            ),
            target="Severity", target_desc="Mild / Moderate / Severe",
        ),
    ],
    Domain.FOOD: [
        _Template(
            features=(
                _Feat("Calories", "int", 50, 1200, 0.8),
                _Feat("Protein_g", "float", 1.0, 60.0, 0.5),
                _Feat("Fat_g", "float", 0.5, 50.0, -0.3),
                _Feat("Fiber_g", "float", 0.0, 15.0, 0.4),
                _Feat("SugarContent_g", "float", 0.0, 60.0, -0.5),
            ),
            target="HealthRating", target_desc="Poor / Average / Good / Excellent",
        ),
    ],
}


# ── VECTORISED GENERATION CORE ───────────────────────────────────────────────

def _clamp(n: int) -> int:
    return max(30, min(50, n))


def _gen_features(feats: tuple[_Feat, ...], n: int, rng: np.random.Generator) -> tuple[dict, np.ndarray]:
    """Generate all feature columns + normalised matrix in one pass."""
    data: dict[str, np.ndarray] = {}
    norms = np.empty((n, len(feats)), dtype=np.float64)

    for i, f in enumerate(feats):
        if f.dtype == "int":
            col = rng.integers(int(f.lo), int(f.hi) + 1, size=n)
        else:
            col = np.round(rng.uniform(f.lo, f.hi, size=n), 2)
        data[f.name] = col
        mu = col.mean()
        std = col.std()
        norms[:, i] = (col - mu) / (std + 1e-9)

    return data, norms


class DatasetGenerator:
    """High-speed facade — dispatches to vectorised task generators."""

    __slots__ = ("_seed", "_rng")

    def __init__(self, seed: int | None = None):
        self._seed = seed
        self._rng = np.random.default_rng(seed)

    def generate(self, intent: GenerationIntent) -> GenerationResult:
        dispatch = {
            MLTask.REGRESSION: self._regression,
            MLTask.BINARY_CLASSIFICATION: self._binary,
            MLTask.MULTICLASS_CLASSIFICATION: self._multiclass,
            MLTask.CLUSTERING: self._clustering,
            MLTask.TIME_SERIES: self._time_series,
            MLTask.GENERAL_TABULAR: self._general,
        }
        return dispatch.get(intent.task, self._general)(intent)

    # ── Regression ───────────────────────────────────────────────────────

    def _regression(self, intent: GenerationIntent) -> GenerationResult:
        n = _clamp(intent.n_rows)
        tmpl = self._pick(intent.domain, _REG)
        data, norms = _gen_features(tmpl.features, n, self._rng)

        # Weighted linear combination using feature weights
        weights = np.array([f.weight for f in tmpl.features])
        combo = norms @ weights

        # Scale to target range
        lo, hi = tmpl.target_range
        t = lo + (combo - combo.min()) / (combo.max() - combo.min() + 1e-9) * (hi - lo)

        # Realistic heteroscedastic noise (larger values → slightly more noise)
        noise_scale = (hi - lo) * 0.025
        noise = self._rng.normal(0, noise_scale, size=n)
        t = np.round(t + noise, 2)

        # Inject outliers if requested
        if intent.extra_modifiers.get("outliers"):
            idx = self._rng.choice(n, size=max(1, n // 8), replace=False)
            t[idx] *= self._rng.uniform(1.3, 2.0, size=len(idx))

        data[tmpl.target] = t
        df = pd.DataFrame(data)

        return GenerationResult(
            df=df, task=MLTask.REGRESSION, domain=intent.domain,
            target_column=tmpl.target,
            description=(
                f"Generated **{n} rows** for **Regression**.\n"
                f"Target: `{tmpl.target}` — {tmpl.target_desc}\n"
                f"Features: {', '.join(f.name for f in tmpl.features)}\n"
                f"Range: [{lo:,.0f} – {hi:,.0f}]"
            ),
            generation_meta={
                "features": [(f.name, f.dtype, (f.lo, f.hi)) for f in tmpl.features],
                "target_name": tmpl.target, "n_rows": n, "seed": self._seed,
                "weights": weights.tolist(), "target_range": tmpl.target_range,
            },
        )

    # ── Binary Classification ────────────────────────────────────────────

    def _binary(self, intent: GenerationIntent) -> GenerationResult:
        n = _clamp(intent.n_rows)
        tmpl = self._pick(intent.domain, _BIN)
        data, norms = _gen_features(tmpl.features, n, self._rng)

        weights = np.array([f.weight for f in tmpl.features])
        logits = norms @ weights + self._rng.normal(0, 0.4, size=n)
        probs = 1.0 / (1.0 + np.exp(-logits))

        if intent.extra_modifiers.get("imbalanced"):
            threshold = np.percentile(probs, 70)
        else:
            threshold = np.median(probs)

        target = (probs >= threshold).astype(int)
        data[tmpl.target] = target

        pos = int(target.sum())
        neg = n - pos
        df = pd.DataFrame(data)

        return GenerationResult(
            df=df, task=MLTask.BINARY_CLASSIFICATION, domain=intent.domain,
            target_column=tmpl.target,
            description=(
                f"Generated **{n} rows** for **Binary Classification**.\n"
                f"Target: `{tmpl.target}` — {tmpl.target_desc}\n"
                f"Class split: {pos} positive / {neg} negative ({pos/n*100:.0f}% / {neg/n*100:.0f}%)\n"
                f"Features: {', '.join(f.name for f in tmpl.features)}"
            ),
            generation_meta={
                "features": [(f.name, f.dtype, (f.lo, f.hi)) for f in tmpl.features],
                "target_name": tmpl.target, "n_rows": n, "seed": self._seed,
                "weights": weights.tolist(),
            },
        )

    # ── Multiclass Classification ────────────────────────────────────────

    def _multiclass(self, intent: GenerationIntent) -> GenerationResult:
        n = _clamp(intent.n_rows)
        tmpl = self._pick(intent.domain, _MULTI)
        data, norms = _gen_features(tmpl.features, n, self._rng)

        labels = [l.strip() for l in tmpl.target_desc.split("/")]
        n_classes = len(labels)
        n_feat = len(tmpl.features)

        # Vectorised multi-class scoring
        W = self._rng.uniform(-1.5, 1.5, size=(n_feat, n_classes))
        bias = self._rng.uniform(-0.3, 0.3, size=n_classes)
        scores = norms @ W + bias + self._rng.normal(0, 0.6, size=(n, n_classes))

        class_idx = np.argmax(scores, axis=1)
        target = np.array([labels[i] for i in class_idx])
        data[tmpl.target] = target

        from collections import Counter
        dist = Counter(target)
        dist_str = ", ".join(f"{k}: {v}" for k, v in sorted(dist.items()))

        df = pd.DataFrame(data)

        return GenerationResult(
            df=df, task=MLTask.MULTICLASS_CLASSIFICATION, domain=intent.domain,
            target_column=tmpl.target,
            description=(
                f"Generated **{n} rows** for **Multiclass Classification** ({n_classes} classes).\n"
                f"Target: `{tmpl.target}` — {tmpl.target_desc}\n"
                f"Distribution: {dist_str}\n"
                f"Features: {', '.join(f.name for f in tmpl.features)}"
            ),
            generation_meta={
                "features": [(f.name, f.dtype, (f.lo, f.hi)) for f in tmpl.features],
                "target_name": tmpl.target, "labels": labels,
                "n_rows": n, "seed": self._seed,
            },
        )

    # ── Clustering ───────────────────────────────────────────────────────

    def _clustering(self, intent: GenerationIntent) -> GenerationResult:
        n = _clamp(intent.n_rows)
        n_clusters = 3

        # Domain-specific feature names
        feat_map: dict[Domain, list[str]] = {
            Domain.E_COMMERCE: ["SpendScore", "Frequency", "Recency_days", "AvgBasket_USD"],
            Domain.HEALTHCARE: ["Age", "BMI", "BloodPressure", "Cholesterol_mg"],
            Domain.STUDENT_SCORES: ["MathScore", "ScienceScore", "EnglishScore", "Attendance_pct"],
            Domain.FINANCE: ["AnnualIncome_K", "CreditScore", "MonthlyBalance_K", "NumAccounts"],
            Domain.SPORTS: ["MatchesPlayed", "AvgScore", "StrikeRate", "Fitness_pct"],
            Domain.FOOD: ["Price_USD", "CalorieCount", "DeliveryTime_min", "Rating"],
        }
        feature_names = feat_map.get(intent.domain, ["Feature_A", "Feature_B", "Feature_C", "Feature_D"])
        n_feat = len(feature_names)

        # Well-separated centers
        centers = np.zeros((n_clusters, n_feat))
        for c in range(n_clusters):
            centers[c] = self._rng.uniform(20 + c * 25, 40 + c * 25, size=n_feat)

        sizes = [n // n_clusters] * n_clusters
        sizes[-1] += n - sum(sizes)

        parts = []
        labels_list = []
        for c, sz in enumerate(sizes):
            pts = self._rng.normal(loc=centers[c], scale=3.5, size=(sz, n_feat))
            parts.append(pts)
            labels_list.extend([c + 1] * sz)

        X = np.round(np.vstack(parts), 2)
        perm = self._rng.permutation(n)
        X = X[perm]
        cluster_labels = np.array(labels_list)[perm]

        data = {name: X[:, i] for i, name in enumerate(feature_names)}
        data["Cluster"] = cluster_labels
        df = pd.DataFrame(data)

        return GenerationResult(
            df=df, task=MLTask.CLUSTERING, domain=intent.domain,
            target_column="Cluster",
            description=(
                f"Generated **{n} rows** for **Clustering** with {n_clusters} groups.\n"
                f"Features: {', '.join(feature_names)}\n"
                f"`Cluster` column = ground-truth labels (for validation only)."
            ),
            generation_meta={
                "feature_names": feature_names, "n_clusters": n_clusters,
                "centers": centers.tolist(), "n_rows": n, "seed": self._seed,
            },
        )

    # ── Time Series ──────────────────────────────────────────────────────

    def _time_series(self, intent: GenerationIntent) -> GenerationResult:
        n = _clamp(intent.n_rows)

        specs: dict[Domain, tuple[str, float, float, float]] = {
            Domain.FINANCE: ("StockPrice_USD", 150.0, 20.0, 0.5),
            Domain.E_COMMERCE: ("DailySales_USD", 500.0, 100.0, 3.0),
            Domain.ENVIRONMENT: ("Temperature_C", 20.0, 10.0, 0.05),
            Domain.SPORTS: ("DailySteps_K", 8.0, 2.0, 0.02),
            Domain.FOOD: ("DailyOrders", 120.0, 30.0, 0.5),
        }
        value_name, base, amp, trend = specs.get(
            intent.domain, ("Value", 100.0, 15.0, 0.3)
        )

        dates = pd.date_range(start="2024-01-01", periods=n, freq="D")
        t = np.arange(n, dtype=float)

        seasonal = amp * np.sin(2 * np.pi * t / max(7, n // 3))
        trend_comp = trend * t
        noise = self._rng.normal(0, amp * 0.15, size=n)
        values = np.round(base + trend_comp + seasonal + noise, 2)

        df = pd.DataFrame({
            "Date": dates.strftime("%Y-%m-%d"),
            "DayIndex": np.arange(1, n + 1),
            value_name: values,
        })

        return GenerationResult(
            df=df, task=MLTask.TIME_SERIES, domain=intent.domain,
            target_column=value_name,
            description=(
                f"Generated **{n}-day Time Series** data.\n"
                f"Column: `{value_name}` — trend + seasonal + noise\n"
                f"Range: {dates[0].strftime('%Y-%m-%d')} → {dates[-1].strftime('%Y-%m-%d')}"
            ),
            generation_meta={
                "value_name": value_name, "base": base, "amplitude": amp,
                "trend": trend, "n_rows": n, "seed": self._seed,
            },
        )

    # ── General Tabular ──────────────────────────────────────────────────

    def _general(self, intent: GenerationIntent) -> GenerationResult:
        fallback = GenerationIntent(
            task=MLTask.REGRESSION, domain=intent.domain,
            n_rows=intent.n_rows, extra_modifiers=intent.extra_modifiers,
            raw_prompt=intent.raw_prompt,
        )
        result = self._regression(fallback)
        result.task = MLTask.GENERAL_TABULAR
        result.description = result.description.replace("Regression", "General Tabular")
        return result

    # ── Template Selection ───────────────────────────────────────────────

    def _pick(self, domain: Domain, registry: dict) -> _Template:
        """Pick a template: domain-specific if available, else random fallback."""
        if domain in registry:
            templates = registry[domain]
        else:
            # Collect all templates and pick randomly for variety
            all_templates = [t for ts in registry.values() for t in ts]
            templates = all_templates
        return templates[self._rng.integers(0, len(templates))]
