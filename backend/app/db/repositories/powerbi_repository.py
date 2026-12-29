from __future__ import annotations

from datetime import datetime

from app.db.base_repository import BaseMongoModel, BaseMongoRepository


class PowerBIConnectionModel(BaseMongoModel):
    user_id: str
    tenant_id: str
    account: str = ""
    scope: str = ""
    # Encrypted at rest; see app.engines.powerbi.vault.
    access_token: str = ""
    refresh_token: str = ""
    expires_at: datetime


class PowerBIConnectionRepository(BaseMongoRepository[PowerBIConnectionModel]):
    def __init__(self, db):
        super().__init__(db, "powerbi_connections", PowerBIConnectionModel)

    async def find_by_user(self, user_id: str) -> PowerBIConnectionModel | None:
        docs = await self.list({"user_id": user_id}, 0, 1)
        return docs[0] if docs else None

    async def save(self, connection: PowerBIConnectionModel) -> PowerBIConnectionModel:
        existing = await self.find_by_user(connection.user_id)
        if existing:
            updated = await self.update(
                str(existing.id),
                connection.model_dump(exclude={"id", "created_at", "updated_at"}),
            )
            return updated or connection
        return await self.create(connection)

    async def delete_by_user(self, user_id: str) -> bool:
        result = await self.collection.delete_one({"user_id": user_id})
        return result.deleted_count > 0
