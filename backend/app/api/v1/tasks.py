from __future__ import annotations
from fastapi import APIRouter
from celery.result import AsyncResult
from app.worker.celery_app import celery_app

router = APIRouter(prefix="/tasks", tags=["Tasks"])

@router.get("/{task_id}")
async def get_task_status(task_id: str):
    result = AsyncResult(task_id, app=celery_app)
    return {
        "task_id": task_id,
        "status": result.status,
        "progress": result.info if result.status == "PROGRESS" else None,
        "result": result.result if result.ready() and not result.failed() else None,
        "error": str(result.result) if result.failed() else None
    }
