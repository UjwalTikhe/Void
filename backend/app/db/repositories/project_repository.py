from __future__ import annotations
from app.db.base_repository import BaseMongoModel, BaseMongoRepository

class ProjectModel(BaseMongoModel):
    name: str
    description: str = ""
    requirement: str = ""  # Natural language requirement
    user_id: str
    status: str = "active"  # active, archived, deleted

class ProjectRepository(BaseMongoRepository[ProjectModel]):
    def __init__(self, db):
        super().__init__(db, "projects", ProjectModel)
        
    async def list_by_user(self, user_id: str, skip=0, limit=50) -> list[ProjectModel]:
        return await self.list({"user_id": user_id, "status": "active"}, skip, limit)
