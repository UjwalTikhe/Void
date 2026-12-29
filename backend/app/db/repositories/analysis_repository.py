from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from pydantic import Field

from app.db.base_repository import BaseMongoRepository, BaseMongoModel
from app.engines.intent_parser.schemas import IntentModel
from app.engines.target_detection.schemas import TargetCandidate
from app.engines.problem_detection.schemas import ProblemStatement
from app.engines.preprocessing.schemas import PreprocessingPlan
from app.engines.preprocessing_preview.schemas import PreviewResult
from app.engines.recommendation.schemas import Recommendation
from app.engines.sensitivity.schemas import SensitivityResult


class AnalysisResultModel(BaseMongoModel):
    dataset_id: str
    project_id: str
    user_id: str
    status: str = "running"  # running | completed | failed
    requirement: str = ""
    target_column: str | None = None
    problem_type: str | None = None
    intent: IntentModel | None = None
    quality: dict[str, Any] | None = None  # embedded quality & fairness report
    target_candidates: list[TargetCandidate] = []
    suggested_target: str | None = None
    suggested_problem_type: str | None = None
    problems: list[ProblemStatement] = []
    preprocessing_plan: PreprocessingPlan | None = None
    preprocessing_preview: PreviewResult | None = None
    recommendations: list[Recommendation] = []
    sensitivity: SensitivityResult | None = None
    error: str | None = None
    engine_version: str = "1.0.0"


class AnalysisRepository(BaseMongoRepository[AnalysisResultModel]):
    def __init__(self, db):
        super().__init__(db, "analyses", AnalysisResultModel)

    async def find_by_dataset(self, dataset_id: str) -> AnalysisResultModel | None:
        docs = await self.list({"dataset_id": dataset_id}, 0, 1)
        return docs[0] if docs else None

    async def find_by_project(self, project_id: str) -> list[AnalysisResultModel]:
        """Return the most recent analyses associated with a project."""
        cursor = (self.collection.find({"project_id": project_id})
                  .sort("created_at", -1)
                  .limit(20))
        return [self.model(**doc) async for doc in cursor]

    async def set_status(self, dataset_id: str, status: str, error: str | None = None) -> None:
        await self.collection.update_one(
            {"dataset_id": dataset_id},
            {"$set": {"status": status, "error": error,
                      "updated_at": datetime.now(timezone.utc)}},
        )

    async def upsert_by_dataset(self, entity: AnalysisResultModel) -> AnalysisResultModel:
        existing = await self.find_by_dataset(entity.dataset_id)
        if existing is None:
            return await self.create(entity)
        # $set semantics: keep None values so stale fields (e.g. a previous
        # run's error) are cleared on re-run.
        await self.update(str(existing.id), entity.model_dump(
            by_alias=True, exclude={"id", "created_at"}))
        return await self.get(str(existing.id))
