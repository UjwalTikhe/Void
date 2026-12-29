"""Power BI connection lifecycle and read-only queries.

Sign-in uses the OAuth 2.0 authorization-code flow with PKCE against Azure Entra
ID. Credentials come from the environment only; tokens are encrypted before they
touch the database.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator

import jwt
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.exceptions import (
    PowerBINotConfiguredError,
    PowerBINotConnectedError,
    ValidationError,
)
from app.db.repositories.powerbi_repository import PowerBIConnectionModel, PowerBIConnectionRepository
from app.engines.powerbi.client import PowerBIClient
from app.engines.powerbi.schemas import (
    AuthorizeResponse,
    Dataset,
    DatasetSchema,
    PowerBIStatus,
    Report,
    TokenSet,
    Workspace,
)
from app.engines.powerbi.vault import decrypt_secret, encrypt_secret

STATE_PURPOSE = "powerbi-oauth"
STATE_TTL_SECONDS = 600
REFRESH_MARGIN = timedelta(seconds=90)


def _as_utc(value: datetime) -> datetime:
    """Mongo hands back naive datetimes; comparisons need an aware one."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _make_state(user_id: str) -> tuple[str, str]:
    verifier = secrets.token_urlsafe(32)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "purpose": STATE_PURPOSE,
            "v": verifier,
            "exp": datetime.now(timezone.utc) + timedelta(seconds=STATE_TTL_SECONDS),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token, verifier


def _read_state(state: str) -> tuple[str, str]:
    try:
        payload = jwt.decode(state, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise ValidationError(
            "That Power BI sign-in link has expired or was not started from this account. "
            "Start the connection again."
        ) from exc
    if payload.get("purpose") != STATE_PURPOSE or not payload.get("sub") or not payload.get("v"):
        raise ValidationError("That Power BI sign-in link is not valid. Start the connection again.")
    return str(payload["sub"]), str(payload["v"])


class PowerBIService:
    def __init__(self, db: Any):
        self.repo = PowerBIConnectionRepository(db)

    def _require_configuration(self) -> None:
        if not settings.powerbi_is_configured:
            raise PowerBINotConfiguredError(settings.powerbi_missing_env_vars)

    @asynccontextmanager
    async def _client(self) -> AsyncIterator[PowerBIClient]:
        client = PowerBIClient(
            tenant_id=settings.POWERBI_TENANT_ID,
            client_id=settings.POWERBI_CLIENT_ID,
            client_secret=settings.POWERBI_CLIENT_SECRET,
            redirect_uri=settings.POWERBI_REDIRECT_URI,
            scope=settings.POWERBI_SCOPE,
        )
        try:
            yield client
        finally:
            await client.aclose()

    async def status(self, user_id: str) -> PowerBIStatus:
        if not settings.powerbi_is_configured:
            return PowerBIStatus(
                configured=False,
                connected=False,
                missing_env_vars=settings.powerbi_missing_env_vars,
                redirect_uri=settings.POWERBI_REDIRECT_URI,
                scope_hint=settings.POWERBI_SCOPE,
                setup_hint=(
                    "Register an app in Azure Entra ID, grant it the Power BI Service delegated "
                    "permission, and add the values above to backend/.env. Then restart the backend."
                ),
            )

        connection = await self.repo.find_by_user(str(user_id))
        if not connection:
            return PowerBIStatus(
                configured=True,
                connected=False,
                tenant_id=settings.POWERBI_TENANT_ID,
                redirect_uri=settings.POWERBI_REDIRECT_URI,
                scope_hint=settings.POWERBI_SCOPE,
            )

        readable = decrypt_secret(connection.access_token) is not None
        return PowerBIStatus(
            configured=True,
            connected=readable,
            needs_reconnect=not readable,
            account=connection.account or None,
            tenant_id=connection.tenant_id,
            redirect_uri=settings.POWERBI_REDIRECT_URI,
            scope=connection.scope or None,
            expires_at=_as_utc(connection.expires_at),
            setup_hint=None
            if readable
            else "The saved Power BI sign-in can no longer be read, so it needs to be authorised again.",
        )

    def build_authorization(self, user_id: str) -> AuthorizeResponse:
        self._require_configuration()
        state, verifier = _make_state(user_id)
        client = PowerBIClient(
            tenant_id=settings.POWERBI_TENANT_ID,
            client_id=settings.POWERBI_CLIENT_ID,
            client_secret=settings.POWERBI_CLIENT_SECRET,
            redirect_uri=settings.POWERBI_REDIRECT_URI,
            scope=settings.POWERBI_SCOPE,
        )
        url = client.authorization_url(state=state, code_challenge=_code_challenge(verifier))
        return AuthorizeResponse(authorization_url=url, expires_in_seconds=STATE_TTL_SECONDS)

    async def complete_sign_in(self, *, code: str, state: str) -> tuple[str, TokenSet]:
        self._require_configuration()
        user_id, verifier = _read_state(state)
        async with self._client() as client:
            tokens = await client.exchange_code(code=code, code_verifier=verifier)

        connection = PowerBIConnectionModel(
            user_id=user_id,
            tenant_id=settings.POWERBI_TENANT_ID,
            account=tokens.account,
            scope=tokens.scope,
            access_token=encrypt_secret(tokens.access_token),
            refresh_token=encrypt_secret(tokens.refresh_token),
            expires_at=tokens.expires_at,
        )
        await self.repo.save(connection)
        return user_id, tokens

    async def disconnect(self, user_id: str) -> bool:
        return await self.repo.delete_by_user(str(user_id))

    async def _access_token(self, user_id: str) -> str:
        connection = await self.repo.find_by_user(str(user_id))
        if not connection:
            raise PowerBINotConnectedError()

        access = decrypt_secret(connection.access_token)
        if access and _as_utc(connection.expires_at) > datetime.now(timezone.utc) + REFRESH_MARGIN:
            return access

        refresh = decrypt_secret(connection.refresh_token)
        if not refresh:
            raise PowerBINotConnectedError(
                "Your Power BI sign-in has expired and cannot be renewed automatically. "
                "Disconnect and connect again."
            )

        async with self._client() as client:
            tokens = await client.refresh(refresh_token=refresh)

        await self.repo.update(
            str(connection.id),
            {
                "access_token": encrypt_secret(tokens.access_token),
                "refresh_token": encrypt_secret(tokens.refresh_token) or connection.refresh_token,
                "scope": tokens.scope or connection.scope,
                "expires_at": tokens.expires_at,
                "account": tokens.account or connection.account,
                "tenant_id": settings.POWERBI_TENANT_ID or connection.tenant_id,
            },
        )
        return tokens.access_token

    async def list_workspaces(self, user_id: str) -> list[Workspace]:
        self._require_configuration()
        token = await self._access_token(user_id)
        async with self._client() as client:
            return await client.list_workspaces(token)

    async def list_datasets(self, user_id: str, workspace_id: str) -> list[Dataset]:
        self._require_configuration()
        token = await self._access_token(user_id)
        async with self._client() as client:
            return await client.list_datasets(token, workspace_id)

    async def list_reports(self, user_id: str, workspace_id: str) -> list[Report]:
        self._require_configuration()
        token = await self._access_token(user_id)
        async with self._client() as client:
            return await client.list_reports(token, workspace_id)

    async def get_schema(self, user_id: str, workspace_id: str, dataset_id: str) -> DatasetSchema:
        self._require_configuration()
        token = await self._access_token(user_id)
        async with self._client() as client:
            return await client.get_schema(token, workspace_id, dataset_id)

    async def execute_query(self, user_id: str, workspace_id: str, dataset_id: str, dax: str) -> list[dict[str, Any]]:
        self._require_configuration()
        token = await self._access_token(user_id)
        async with self._client() as client:
            return await client.execute_query(token, workspace_id, dataset_id, dax)
