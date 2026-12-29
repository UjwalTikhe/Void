from __future__ import annotations
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.db.client import mongo_lifespan, mongo_manager
from app.api.router import api_router
from app.core.logging_config import setup_logging
from app.worker.celery_app import celery_app

setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mongo_lifespan(app):
        yield

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    register_exception_handlers(app)
    app.include_router(api_router)
    
    @app.get("/health")
    async def health():
        checks: dict[str, str] = {}

        if mongo_manager.client is None:
            checks["mongodb"] = "unavailable"
        else:
            try:
                await asyncio.wait_for(mongo_manager.client.admin.command("ping"), timeout=2)
                checks["mongodb"] = "ok"
            except Exception:
                checks["mongodb"] = "unavailable"

        try:
            await asyncio.to_thread(
                celery_app.connection().ensure_connection, max_retries=0, timeout=2
            )
            checks["broker"] = "ok"
        except Exception:
            checks["broker"] = "unavailable"

        try:
            # A reachable broker is not a live consumer: without a worker, tasks
            # queue forever, which looks like a hang. Ask the workers directly.
            replies = await asyncio.to_thread(celery_app.control.inspect(timeout=1).ping)
            checks["worker"] = "ok" if replies else "unavailable"
        except Exception:
            checks["worker"] = "unavailable"

        status = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"
        return {"status": status, "version": settings.APP_VERSION, "checks": checks}
    
    return app

app = create_app()
