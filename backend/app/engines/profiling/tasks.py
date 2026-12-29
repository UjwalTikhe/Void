from __future__ import annotations
from app.worker.celery_app import celery_app
from app.worker.celery_utils import run_async
from app.engines.profiling.service import ProfilingService
from app.db.client import mongo_manager
import asyncio
from app.core.config import settings
from motor.motor_asyncio import AsyncIOMotorClient

async def _profile(dataset_id: str, task) -> dict:
    # We need a separate mongo client for the celery worker
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.MONGODB_DB_NAME]
    try:
        service = ProfilingService(db)
        profile = await service.profile_dataset(dataset_id)
        task.update_state(state="SUCCESS", meta={"percent": 100, "message": "Profiling complete"})
        return {"status": "success", "dataset_id": dataset_id, "profile_id": str(profile.id)}
    except Exception as e:
        task.update_state(state="FAILURE", meta={"error": str(e)})
        raise
    finally:
        client.close()

@celery_app.task(bind=True, name="profiling.run_dataset_profiling")
def run_dataset_profiling(self, dataset_id: str) -> dict:
    self.update_state(state="PROGRESS", meta={"percent": 0, "message": "Starting profiling..."})
    result = run_async(_profile(dataset_id, self))
    return result
