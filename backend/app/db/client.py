from __future__ import annotations
from fastapi import FastAPI
from contextlib import asynccontextmanager
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class MongoManager:
    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None

mongo_manager = MongoManager()

@asynccontextmanager
async def mongo_lifespan(app: FastAPI):
    try:
        mongo_manager.client = AsyncIOMotorClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
        mongo_manager.db = mongo_manager.client[settings.MONGODB_DB_NAME]
        await mongo_manager.client.admin.command('ping')
        logger.info("Connected to MongoDB")
    except Exception as e:
        logger.warning(f"Could not connect to MongoDB: {e}")
        logger.warning("Server will run without database - authentication will not work")
        mongo_manager.client = None
        mongo_manager.db = None
    try:
        yield
    finally:
        if mongo_manager.client is not None:
            mongo_manager.client.close()
