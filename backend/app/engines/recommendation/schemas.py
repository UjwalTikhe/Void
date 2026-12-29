from __future__ import annotations
from pydantic import BaseModel, Field


class Recommendation(BaseModel):
    algorithm_id: str
    name: str
    category: str
    match_score: float
    reasons: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    required_preprocessing: list[str] = Field(default_factory=list)


class RecommendationResult(BaseModel):
    problem_type: str
    recommendations: list[Recommendation] = Field(default_factory=list)
