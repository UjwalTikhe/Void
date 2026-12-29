from __future__ import annotations
from pydantic import BaseModel


class IntentModel(BaseModel):
    problem_type: str  # binary_classification | multiclass_classification | regression | clustering | time_series
    target_column: str | None = None
    priority: str = "balanced"  # interpretability | accuracy | speed | robustness | balanced
    goal_statement: str | None = None
    constraints: list[str] = []
    domain_hints: list[str] = []
