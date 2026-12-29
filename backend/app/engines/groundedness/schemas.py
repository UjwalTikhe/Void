from __future__ import annotations
from pydantic import BaseModel

class GroundednessCheck(BaseModel):
    claim: str
    evidence: str | None = None
    is_grounded: bool = True
    confidence: float = 1.0
    source: str = ''  # 'data_profile', 'quality_report', 'algorithm_catalogue', etc.

class GroundednessReport(BaseModel):
    section_id: str
    checks: list[GroundednessCheck] = []
    overall_grounded: bool = True
    grounded_ratio: float = 1.0  # % of claims that are grounded
    mode: str = 'review'  # 'strict', 'review', 'permissive'
