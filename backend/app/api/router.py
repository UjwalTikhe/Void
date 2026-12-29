from __future__ import annotations
from fastapi import APIRouter
from app.api.v1 import auth, projects, datasets, analysis, tasks, chat, code_generation, visualization, reports, powerbi, charts, bi_studio

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(datasets.router)
api_router.include_router(analysis.router)
api_router.include_router(reports.router)
api_router.include_router(tasks.router)
api_router.include_router(chat.router)
api_router.include_router(charts.router)
api_router.include_router(code_generation.router, prefix="/code", tags=["code-generation"])
api_router.include_router(visualization.router, prefix="/visualization", tags=["visualization"])
api_router.include_router(powerbi.router)
api_router.include_router(bi_studio.router)
