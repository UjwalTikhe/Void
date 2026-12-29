from __future__ import annotations
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.core.dependencies import get_database, get_current_active_user
from app.db.repositories.user_repository import UserModel
from app.db.repositories.dataset_repository import DatasetRepository
from app.core.exceptions import NotFoundError, AuthorizationError, WorkerUnavailableError
from app.worker.celery_app import celery_app
from app.db.repositories.analysis_repository import AnalysisRepository, AnalysisResultModel


def _dispatch(task_name: str, args: list) -> str:
    """Queue a Celery task, failing fast when the broker/worker is not running."""
    try:
        return celery_app.send_task(task_name, args=args).id
    except Exception as exc:
        raise WorkerUnavailableError() from exc

class AnalysisRequest(BaseModel):
    project_id: str
    dataset_id: str

class DecisionAnalysisRequest(BaseModel):
    project_id: str
    dataset_id: str
    target_column: str | None = None
    requirement: str = ""

router = APIRouter(prefix="/analysis", tags=["Analysis"])

@router.post("/", status_code=202)
async def run_analysis(
    request: AnalysisRequest,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    ds_repo = DatasetRepository(db)
    ds = await ds_repo.get(request.dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
        
    # Trigger profiling Celery task
    task_id = _dispatch("profiling.run_dataset_profiling", [request.dataset_id])

    await ds_repo.update(request.dataset_id, {"upload_status": "profiling"})

    return {"task_id": task_id, "dataset_id": request.dataset_id}


async def _get_owned_dataset(dataset_id: str, current_user: UserModel, db):
    ds_repo = DatasetRepository(db)
    ds = await ds_repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
    return ds


@router.post("/decision", status_code=202)
async def run_decision_analysis(
    request: DecisionAnalysisRequest,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    await _get_owned_dataset(request.dataset_id, current_user, db)

    analysis_repo = AnalysisRepository(db)
    record = await analysis_repo.upsert_by_dataset(AnalysisResultModel(
        dataset_id=request.dataset_id, project_id=request.project_id,
        user_id=str(current_user.id), status="running",
        target_column=request.target_column, requirement=request.requirement))

    try:
        task_id = _dispatch(
            "analysis.run_decision_analysis",
            [request.dataset_id, request.project_id, str(current_user.id),
             request.target_column, request.requirement])
    except WorkerUnavailableError as exc:
        await analysis_repo.set_status(request.dataset_id, "failed", exc.detail)
        raise

    return {"task_id": task_id, "analysis_id": str(record.id)}


@router.get("/datasets/{dataset_id}/result")
async def get_decision_result_by_dataset(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    await _get_owned_dataset(dataset_id, current_user, db)
    analysis_repo = AnalysisRepository(db)
    result = await analysis_repo.find_by_dataset(dataset_id)
    if not result:
        raise NotFoundError("No analysis found for this dataset yet")
    return result.model_dump(by_alias=False)


@router.get("/{analysis_id}/result")
async def get_decision_result(
    analysis_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    analysis_repo = AnalysisRepository(db)
    result = await analysis_repo.get(analysis_id)
    if not result:
        raise NotFoundError("Analysis not found")
    if result.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
    return result.model_dump(by_alias=False)
