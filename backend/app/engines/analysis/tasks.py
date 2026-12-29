from __future__ import annotations
from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings
from app.worker.celery_app import celery_app
from app.worker.celery_utils import run_async
from app.engines.analysis.service import DecisionAnalysisService

async def _analyze(dataset_id: str, project_id: str, user_id: str,
                   target_column: str | None, requirement: str, task) -> dict:
    # The celery worker needs its own mongo client (separate event loop).
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.MONGODB_DB_NAME]
    try:
        service = DecisionAnalysisService(db)
        result = await service.run(dataset_id, project_id, user_id,
                                   target_column, requirement,
                                   progress=lambda percent, message:
                                   task.update_state(state="PROGRESS",
                                                     meta={"percent": percent,
                                                           "message": message}))
        task.update_state(state="SUCCESS",
                          meta={"percent": 100, "message": "Analysis complete"})
        return {"status": "success", "dataset_id": dataset_id,
                "analysis_id": str(result.id)}
    except Exception as e:
        task.update_state(state="FAILURE", meta={"error": str(e)})
        raise
    finally:
        client.close()


@celery_app.task(bind=True, name="analysis.run_decision_analysis")
def run_decision_analysis(self, dataset_id: str, project_id: str, user_id: str,
                          target_column: str | None = None,
                          requirement: str = "") -> dict:
    self.update_state(state="PROGRESS",
                      meta={"percent": 0, "message": "Starting analysis..."})
    return run_async(_analyze(dataset_id, project_id, user_id,
                              target_column, requirement, self))
