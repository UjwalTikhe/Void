from __future__ import annotations
from pydantic import BaseModel


class TargetCandidate(BaseModel):
    column: str
    problem_type: str  # binary_classification | multiclass_classification | regression
    score: float
    reasons: list[str]


class TargetDetectionResult(BaseModel):
    dataset_id: str
    candidates: list[TargetCandidate]
    suggested_target: str | None
    suggested_problem_type: str | None
