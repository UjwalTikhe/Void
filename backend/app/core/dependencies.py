from __future__ import annotations
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.core.config import settings
from app.core.security import decode_token
from app.db.client import mongo_manager
from app.db.repositories.user_repository import UserRepository
from app.core.exceptions import AuthenticationError, DatabaseUnavailableError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")

async def get_database():
    if mongo_manager.db is None:
        raise DatabaseUnavailableError()
    return mongo_manager.db

async def get_current_user(token: str = Depends(oauth2_scheme), db = Depends(get_database)):
    payload = decode_token(token)
    if not payload:
        raise AuthenticationError("Could not validate credentials")
    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Could not validate credentials")
    
    user_repo = UserRepository(db)
    user = await user_repo.get(user_id)
    if not user:
        raise AuthenticationError("User not found")
    return user

async def get_current_active_user(current_user = Depends(get_current_user)):
    if not current_user.is_active:
        raise AuthenticationError("Inactive user")
    return current_user
