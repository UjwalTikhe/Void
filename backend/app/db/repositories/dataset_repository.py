from __future__ import annotations
from app.db.base_repository import BaseMongoModel, BaseMongoRepository

class DatasetModel(BaseMongoModel):
    project_id: str
    user_id: str
    filename: str  # stored filename (UUID-based)
    original_filename: str
    file_size: int  # bytes
    file_type: str  # csv, xlsx, xls
    mime_type: str
    storage_path: str
    row_count: int | None = None
    column_count: int | None = None
    selected_sheet: str | None = None  # for Excel
    upload_status: str = "uploaded"  # uploaded, profiling, profiled, error
    dataset_hash: str | None = None  # SHA256 for versioning

class DatasetRepository(BaseMongoRepository[DatasetModel]):
    def __init__(self, db):
        super().__init__(db, "datasets", DatasetModel)
        
    async def find_by_project(self, project_id: str) -> list[DatasetModel]:
        return await self.list({"project_id": project_id, "upload_status": {"$ne": "error"}}, 0, 100)
