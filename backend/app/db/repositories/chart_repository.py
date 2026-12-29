from __future__ import annotations

from bson import ObjectId

from app.db.base_repository import BaseMongoModel, BaseMongoRepository
from app.engines.charts.schemas import ChartSourceKind, ChartSpec


class ChartModel(BaseMongoModel):
    """A chart the assistant built. Only the recipe is stored, never the data."""

    user_id: str
    project_id: str
    source_kind: ChartSourceKind = ChartSourceKind.DATASET
    dataset_id: str | None = None
    workspace_id: str | None = None
    powerbi_dataset_id: str | None = None
    powerbi_dataset_name: str | None = None
    spec: ChartSpec
    dax: str | None = None
    request_text: str = ""


class ChartRepository(BaseMongoRepository[ChartModel]):
    def __init__(self, db):
        super().__init__(db, "charts", ChartModel)

    async def find_for_user(self, chart_id: str, user_id: str) -> ChartModel | None:
        if not ObjectId.is_valid(chart_id):
            return None
        chart = await self.get(chart_id)
        return chart if chart and chart.user_id == str(user_id) else None

    async def list_by_project(self, project_id: str, user_id: str) -> list[ChartModel]:
        return await self.list({"project_id": project_id, "user_id": user_id}, 0, 100)
