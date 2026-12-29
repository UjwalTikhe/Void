from __future__ import annotations
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from datetime import datetime
from app.core.dependencies import get_database, get_current_active_user
from app.db.repositories.project_repository import ProjectRepository, ProjectModel
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.analysis_repository import AnalysisRepository
from app.db.repositories.user_repository import UserModel
from app.core.exceptions import NotFoundError, AuthorizationError
from app.api.v1.datasets import DatasetResponse

class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    requirement: str = Field(default="", max_length=5000)

class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    requirement: str
    status: str
    created_at: datetime
    updated_at: datetime

class WorkspaceStats(BaseModel):
    total_projects: int
    total_datasets: int
    completed_analyses: int

router = APIRouter(prefix="/projects", tags=["Projects"])

@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(
    request: CreateProjectRequest,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    project = ProjectModel(
        name=request.name,
        description=request.description,
        requirement=request.requirement,
        user_id=str(current_user.id)
    )
    created = await repo.create(project)
    return ProjectResponse(**created.model_dump(by_alias=False))

@router.get("/", response_model=list[ProjectResponse])
async def list_projects(
    skip: int = 0,
    limit: int = 50,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    projects = await repo.list_by_user(str(current_user.id), skip, limit)
    return [ProjectResponse(**p.model_dump(by_alias=False)) for p in projects]

@router.get("/stats", response_model=WorkspaceStats)
async def workspace_stats(
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    user_id = str(current_user.id)
    return WorkspaceStats(
        total_projects=await ProjectRepository(db).count({"user_id": user_id, "status": "active"}),
        total_datasets=await DatasetRepository(db).count({"user_id": user_id}),
        completed_analyses=await AnalysisRepository(db).count({"user_id": user_id, "status": "completed"}),
    )

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    project = await repo.get(project_id)
    if not project or project.status != "active":
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
    return ProjectResponse(**project.model_dump(by_alias=False))

@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    request: CreateProjectRequest,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    project = await repo.get(project_id)
    if not project or project.status != "active":
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
        
    updated = await repo.update(project_id, request.model_dump())
    if not updated:
        raise NotFoundError("Update failed")
    return ProjectResponse(**updated.model_dump(by_alias=False))

@router.get("/{project_id}/datasets", response_model=list[DatasetResponse])
async def list_project_datasets(
    project_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    project = await repo.get(project_id)
    if not project or project.status != "active":
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

    datasets = await DatasetRepository(db).find_by_project(project_id)
    return [DatasetResponse(**ds.model_dump(by_alias=False)) for ds in datasets]

@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = ProjectRepository(db)
    project = await repo.get(project_id)
    if not project or project.status != "active":
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
        
    await repo.update(project_id, {"status": "deleted"})
