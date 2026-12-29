from __future__ import annotations
from pydantic import BaseModel
from app.db.base_repository import BaseMongoModel


class QualityIssue(BaseModel):
    check: str  # machine slug, e.g. "missing_values"
    severity: str  # critical | warning | info
    title: str  # human-readable headline
    message: str  # human-readable detail with evidence
    columns: list[str] = []
    evidence: dict = {}


class FairnessFinding(BaseModel):
    attribute: str  # sensitive column name
    finding_type: str  # representation | outcome | missingness
    message: str
    metric: dict = {}


class QualityReportModel(BaseMongoModel):
    dataset_id: str
    row_count: int
    column_count: int
    overall_score: float  # 0-100
    issues: list[QualityIssue] = []
    fairness: list[FairnessFinding] = []
    sensitive_attributes: list[str] = []
    engine_version: str = "1.0.0"
