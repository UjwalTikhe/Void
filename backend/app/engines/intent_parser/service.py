from __future__ import annotations
import re
from app.engines.intent_parser.schemas import IntentModel

PROBLEM_KEYWORDS = {
    "binary_classification": [
        "churn", "attrition", "yes or no", "whether", "default", "fraud",
        "convert", "conversion", "subscribe", "attrite", "retain", "retention",
        "respond", "click", "binary classification", "classify",
    ],
    "multiclass_classification": [
        "categorize", "category", "multiclass", "multi-class", "class label",
        "segment type", "grade", "tier", "classify into",
    ],
    "regression": [
        "regression", "predict the price", "predict price", "estimate", "continuous",
        "forecast the value", "how much", "amount of", "housing price",
    ],
    "clustering": [
        "cluster", "segment", "group similar", "group customers", "persona",
        "discover groups", "natural groups", "clustering",
    ],
    "time_series": [
        "time series", "forecast", "over time", "next month", "next quarter",
        "trend", "seasonal", "seasonality",
    ],
}

PRIORITY_KEYWORDS = {
    "interpretability": [
        "interpretable", "explain", "explainable", "transparent", "understandable",
        "white box", "white-box", "regulatory", "audit", "trust",
    ],
    "accuracy": [
        "accuracy", "accurate", "best performance", "maximize", "highest",
        "state of the art", "state-of-the-art", "best model", "most powerful",
    ],
    "speed": [
        "fast", "quick", "speed", "real-time", "realtime", "latency", "low latency",
        "rapid", "online", "near real time",
    ],
    "robustness": [
        "robust", "noise", "outlier resistant", "stable", "reliable", "resilient",
    ],
}

CONSTRAINT_PATTERNS = [
    (r"limited data|small dataset|few rows|little data", "small dataset"),
    (r"real[- ]?time|low latency|must be fast", "fast prediction required"),
    (r"must be explainable|needs? to be explainable|regulatory|compliance", "explainability required"),
    (r"no gpu|cpu only|limited compute|edge device", "limited compute budget"),
    (r"production|deploy", "production deployment"),
]

DOMAIN_KEYWORDS = {
    "banking/finance": ["bank", "finance", "financial", "loan", "credit", "investment", "fraud"],
    "telecom": ["telecom", "telco", "subscriber", "churn", "mobile", "isp"],
    "healthcare": ["health", "medical", "patient", "clinical", "diagnos", "hospital"],
    "retail/ecommerce": ["retail", "ecommerce", "e-commerce", "store", "product", "customer"],
    "insurance": ["insurance", "claim", "policyholder", "premium", "underwriting"],
    "marketing": ["marketing", "campaign", "ad ", "advertis", "click", "conversion", "lead"],
    "hr/workforce": ["employee", "hr ", "workforce", "hiring", "salary", "attrition", "turnover"],
    "real estate": ["housing", "property", "real estate", "house price", "house", "home"],
}


class IntentParserService:
    def parse(
        self,
        requirement: str | None,
        target_column: str | None = None,
        suggested_problem_type: str | None = None,
    ) -> IntentModel:
        text = (requirement or "").lower().strip()

        problem_type = self.detect_problem_type(text) or suggested_problem_type or "clustering"
        priority = self._detect_priority(text)
        constraints = self._detect_constraints(text)
        domain_hints = self._detect_domain(text)
        goal = self._build_goal(requirement, target_column, problem_type)

        return IntentModel(
            problem_type=problem_type,
            target_column=target_column,
            priority=priority,
            goal_statement=goal,
            constraints=constraints,
            domain_hints=domain_hints,
        )

    def detect_problem_type(self, text: str) -> str | None:
        """The problem type the wording actually supports, or None.

        Kept separate from `parse` so a caller can tell evidence from the
        "clustering" fallback that `parse` substitutes when nothing is detected.
        """
        # Outcome nouns (churn, fraud, ...) are the most specific signal and must
        # win over horizon phrases like "next month" that imply time series.
        order = ["binary_classification", "clustering", "multiclass_classification",
                 "time_series", "regression"]
        for ptype in order:
            if any(kw in text for kw in PROBLEM_KEYWORDS[ptype]):
                return ptype
        return None

    def _detect_priority(self, text: str) -> str:
        for priority, keywords in PRIORITY_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return priority
        return "balanced"

    def _detect_constraints(self, text: str) -> list[str]:
        constraints = []
        for pattern, label in CONSTRAINT_PATTERNS:
            if re.search(pattern, text):
                constraints.append(label)
        return constraints

    def _detect_domain(self, text: str) -> list[str]:
        domains = []
        for domain, keywords in DOMAIN_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                domains.append(domain)
        return domains

    def _build_goal(self, requirement: str | None, target_column: str | None, problem_type: str) -> str:
        if requirement and requirement.strip():
            cleaned = " ".join(requirement.split())
            return cleaned[:300]
        if target_column:
            return f"Recommend a suitable modeling approach for predicting '{target_column}' ({problem_type.replace('_', ' ')})."
        return "Recommend a suitable modeling approach for the dataset."
