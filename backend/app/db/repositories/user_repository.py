from __future__ import annotations
from app.db.base_repository import BaseMongoModel, BaseMongoRepository

class UserModel(BaseMongoModel):
    email: str
    hashed_password: str
    full_name: str
    role: str = "user"  # user, evaluator, admin
    is_active: bool = True
    expertise_level: str = "beginner"  # beginner, intermediate, expert
    preferred_language: str = "en"

class UserRepository(BaseMongoRepository[UserModel]):
    def __init__(self, db):
        super().__init__(db, "users", UserModel)
        
    async def find_by_email(self, email: str) -> UserModel | None:
        doc = await self.collection.find_one({"email": email})
        return self.model(**doc) if doc else None
