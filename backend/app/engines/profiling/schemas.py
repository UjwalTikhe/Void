from __future__ import annotations
from pydantic import BaseModel
from app.db.repositories.profile_repository import DatasetProfileModel

class ProfilingRequest(BaseModel):
    project_id: str
    dataset_id: str

class ProfilingProgress(BaseModel):
    task_id: str
    status: str
    percent: int
    message: str

class ProfilingResponse(BaseModel):
    profile: DatasetProfileModel | None = None
    task_id: str
