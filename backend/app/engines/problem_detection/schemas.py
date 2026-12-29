from __future__ import annotations
from pydantic import BaseModel


class ProblemStatement(BaseModel):
    problem_type: str  # machine slug
    title: str
    description: str  # human-readable explanation with evidence
    severity: str  # critical | warning | info
    evidence_columns: list[str] = []
    affects: str  # preprocessing | modeling | fairness | evaluation | all
