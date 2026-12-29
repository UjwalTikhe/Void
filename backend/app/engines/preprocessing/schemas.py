from __future__ import annotations
from pydantic import BaseModel


class PreprocessingStep(BaseModel):
    order: int
    action: str  # slug matching the catalogue preprocessing-hint vocabulary
    title: str
    columns: list[str]
    params: dict = {}
    rationale: str
    addresses: str  # problem slug this step resolves


class PreprocessingPlan(BaseModel):
    steps: list[PreprocessingStep] = []

    def actions(self) -> set[str]:
        return {s.action for s in self.steps}
