from __future__ import annotations
from typing import Generic, TypeVar, Any
from pydantic import BaseModel, ConfigDict, Field
from pydantic.functional_validators import BeforeValidator
from typing_extensions import Annotated
from datetime import datetime, timezone
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

PyObjectId = Annotated[str, BeforeValidator(str)]

class BaseMongoModel(BaseModel):
    id: PyObjectId | None = Field(alias="_id", default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

T = TypeVar("T", bound=BaseMongoModel)

class BaseMongoRepository(Generic[T]):
    def __init__(self, db: AsyncIOMotorDatabase, collection_name: str, model: type[T]):
        self.db = db
        self.collection = db[collection_name]
        self.model = model

    async def get(self, id: str) -> T | None:
        doc = await self.collection.find_one({"_id": ObjectId(id)})
        return self.model(**doc) if doc else None

    async def create(self, entity: T) -> T:
        doc = entity.model_dump(by_alias=True, exclude={"id"}, exclude_none=True)
        result = await self.collection.insert_one(doc)
        entity.id = str(result.inserted_id)
        return entity

    async def update(self, id: str, data: dict[str, Any]) -> T | None:
        data["updated_at"] = datetime.now(timezone.utc)
        await self.collection.update_one({"_id": ObjectId(id)}, {"$set": data})
        return await self.get(id)

    async def delete(self, id: str) -> bool:
        result = await self.collection.delete_one({"_id": ObjectId(id)})
        return result.deleted_count > 0

    async def list(self, filter_query: dict = {}, skip: int = 0, limit: int = 50) -> list[T]:
        cursor = self.collection.find(filter_query).skip(skip).limit(limit)
        return [self.model(**doc) async for doc in cursor]

    async def count(self, filter_query: dict = {}) -> int:
        return await self.collection.count_documents(filter_query)
