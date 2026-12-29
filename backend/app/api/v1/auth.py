from __future__ import annotations
from fastapi import APIRouter, Depends, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field, TypeAdapter
from pydantic import ValidationError as PydanticValidationError
from app.core.config import settings
from app.core.security import verify_password, hash_password, create_access_token, create_refresh_token, decode_token
from app.db.repositories.user_repository import UserRepository, UserModel
from app.core.dependencies import get_database, get_current_user
from app.core.exceptions import AuthenticationError, ConflictError, ValidationError

EMAIL_HINT = "Please enter a valid email address, like you@example.com."
EMAIL_FIELD = TypeAdapter(EmailStr)

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=100)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    expertise_level: str
    preferred_language: str

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(request: RegisterRequest, response: Response, db = Depends(get_database)):
    repo = UserRepository(db)
    if await repo.find_by_email(request.email):
        raise ConflictError("Email already registered")

    user = UserModel(
        email=request.email,
        hashed_password=hash_password(request.password),
        full_name=request.full_name
    )
    user = await repo.create(user)

    access_token = create_access_token(subject=str(user.id))
    refresh_token = create_refresh_token(subject=str(user.id))

    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=settings.COOKIE_SECURE, samesite="lax")
    return TokenResponse(access_token=access_token)

@router.post("/login", response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), response: Response = None, db = Depends(get_database)):
    try:
        EMAIL_FIELD.validate_python(form_data.username)
    except PydanticValidationError:
        raise ValidationError(EMAIL_HINT)

    repo = UserRepository(db)
    user = await repo.find_by_email(form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise AuthenticationError("Incorrect email or password")

    access_token = create_access_token(subject=str(user.id))
    refresh_token = create_refresh_token(subject=str(user.id))

    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=settings.COOKIE_SECURE, samesite="lax")
    return TokenResponse(access_token=access_token)

@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: Request, response: Response, db = Depends(get_database)):
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise AuthenticationError("No refresh token provided")
        
    payload = decode_token(refresh_token)
    if not payload:
        raise AuthenticationError("Invalid refresh token")
        
    user_id = payload.get("sub")
    repo = UserRepository(db)
    user = await repo.get(user_id)
    if not user:
        raise AuthenticationError("User not found")
        
    access_token = create_access_token(subject=str(user.id))
    new_refresh_token = create_refresh_token(subject=str(user.id))

    response.set_cookie(key="refresh_token", value=new_refresh_token, httponly=True, secure=settings.COOKIE_SECURE, samesite="lax")
    return TokenResponse(access_token=access_token)

@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(key="refresh_token")
    return {"message": "Logged out"}

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: UserModel = Depends(get_current_user)):
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        expertise_level=current_user.expertise_level,
        preferred_language=current_user.preferred_language
    )
