from __future__ import annotations
from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "datamentor",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.engines.profiling.tasks", "app.engines.analysis.tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
)
