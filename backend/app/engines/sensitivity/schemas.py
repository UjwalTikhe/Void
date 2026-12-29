from __future__ import annotations
from pydantic import BaseModel, Field

from app.engines.recommendation.schemas import Recommendation


class ScenarioResult(BaseModel):
    scenario: str
    priority: str
    top: Recommendation


class SensitivityResult(BaseModel):
    baseline_top_id: str
    baseline_top_name: str
    scenarios: list[ScenarioResult] = Field(default_factory=list)
    stability: str  # stable | moderate | volatile
    message: str
