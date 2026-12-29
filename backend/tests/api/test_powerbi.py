"""Power BI connection API: configuration guard, sign-in, and stored tokens."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from app.core.config import settings
from app.engines.powerbi.client import PowerBIClient
from app.engines.powerbi.vault import decrypt_secret

FRONTEND = "http://localhost:3000"
CALLBACK = "http://localhost:8000/api/v1/powerbi/callback"
ACCESS_TOKEN = jwt.encode(
    {"upn": "analyst@contoso.com", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
    "a-key-that-is-long-enough-for-hs256-signing",
    algorithm="HS256",
)


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "POWERBI_TENANT_ID", "tenant-1")
    monkeypatch.setattr(settings, "POWERBI_CLIENT_ID", "client-1")
    monkeypatch.setattr(settings, "POWERBI_CLIENT_SECRET", "secret-1")
    monkeypatch.setattr(settings, "POWERBI_REDIRECT_URI", CALLBACK)
    monkeypatch.setattr(settings, "POWERBI_FRONTEND_URL", FRONTEND)
    return settings


@pytest.fixture
def fake_powerbi(monkeypatch):
    """Routes every Azure and Power BI call through an in-memory transport."""
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        calls.append(url)
        if "/oauth2/v2.0/token" in url:
            return httpx.Response(
                200,
                json={
                    "access_token": ACCESS_TOKEN,
                    "refresh_token": "refresh-1",
                    "expires_in": 3600,
                    "scope": settings.POWERBI_SCOPE,
                },
            )
        if url.endswith("/groups") or "/groups?" in url:
            return httpx.Response(200, json={"value": [{"id": "ws-1", "name": "Sales", "type": "Workspace"}]})
        if url.endswith("/datasets"):
            return httpx.Response(200, json={"value": [{"id": "ds-1", "name": "Sales model"}]})
        if url.endswith("/reports"):
            return httpx.Response(200, json={"value": [{"id": "rp-1", "name": "Monthly"}]})
        if "/executeQuery" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "tables": [
                                {
                                    "columns": [{"name": "Year"}, {"name": "Sales"}],
                                    "rows": [[2023, 10.0], [2024, 20.0]],
                                }
                            ]
                        }
                    ]
                },
            )
        return httpx.Response(404, json={"error": {"code": "NotFound", "message": "unexpected test call"}})

    real_client = PowerBIClient

    def factory(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(**kwargs)

    monkeypatch.setattr("app.engines.powerbi.service.PowerBIClient", factory)
    return calls


async def test_status_names_the_missing_env_vars_when_unconfigured(client, auth_headers):
    assert settings.powerbi_is_configured is False

    response = await client.get("/api/v1/powerbi/status", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is False
    assert body["connected"] is False
    assert body["missing_env_vars"] == ["POWERBI_TENANT_ID", "POWERBI_CLIENT_ID", "POWERBI_CLIENT_SECRET"]
    assert "Azure Entra" in body["setup_hint"]


async def test_action_endpoints_refuse_with_setup_instructions_when_unconfigured(client, auth_headers):
    authorize = await client.get("/api/v1/powerbi/authorize", headers=auth_headers)
    workspaces = await client.get("/api/v1/powerbi/workspaces", headers=auth_headers)

    for response in (authorize, workspaces):
        assert response.status_code == 503
        message = response.json()["error"]["message"]
        assert "Power BI is not configured" in message
        assert "backend/.env" in message
        assert "Traceback" not in message


async def test_queries_need_a_connection(client, auth_headers, configured, fake_powerbi):
    response = await client.get("/api/v1/powerbi/workspaces", headers=auth_headers)

    assert response.status_code == 409
    assert "not connected yet" in response.json()["error"]["message"]
    assert fake_powerbi == []  # nothing left the server


async def test_sign_in_then_browse_then_disconnect(client, auth_headers, db, configured, fake_powerbi):
    authorize = await client.get("/api/v1/powerbi/authorize", headers=auth_headers)
    assert authorize.status_code == 200
    url = authorize.json()["authorization_url"]
    query = parse_qs(urlparse(url).query)
    assert query["code_challenge_method"] == ["S256"]
    state = query["state"][0]

    callback = await client.get("/api/v1/powerbi/callback", params={"code": "code-1", "state": state})
    assert callback.status_code == 307
    location = callback.headers["location"]
    assert location.startswith(f"{FRONTEND}/powerbi?")
    assert "connected=1" in location
    assert "analyst%40contoso.com" in location

    status = await client.get("/api/v1/powerbi/status", headers=auth_headers)
    assert status.json()["connected"] is True
    assert status.json()["account"] == "analyst@contoso.com"

    stored = await db.powerbi_connections.find_one({})
    assert stored["access_token"] != ACCESS_TOKEN
    assert stored["access_token"].startswith("gAAAA")  # Fernet, not plain text
    assert decrypt_secret(stored["access_token"]) == ACCESS_TOKEN

    workspaces = await client.get("/api/v1/powerbi/workspaces", headers=auth_headers)
    assert [workspace["name"] for workspace in workspaces.json()] == ["Sales"]

    datasets = await client.get("/api/v1/powerbi/workspaces/ws-1/datasets", headers=auth_headers)
    assert datasets.json()[0]["id"] == "ds-1"

    reports = await client.get("/api/v1/powerbi/workspaces/ws-1/reports", headers=auth_headers)
    assert reports.json()[0]["name"] == "Monthly"

    query_response = await client.post(
        "/api/v1/powerbi/workspaces/ws-1/datasets/ds-1/query",
        headers=auth_headers,
        json={"dax": 'EVALUATE ROW("Year", 2024)'},
    )
    assert query_response.status_code == 200
    body = query_response.json()
    assert body["row_count"] == 2
    assert body["rows"] == [{"Year": 2023, "Sales": 10.0}, {"Year": 2024, "Sales": 20.0}]

    disconnect = await client.post("/api/v1/powerbi/disconnect", headers=auth_headers)
    assert disconnect.status_code == 204
    assert (await client.get("/api/v1/powerbi/status", headers=auth_headers)).json()["connected"] is False


async def test_expired_token_is_refreshed_before_querying(client, auth_headers, db, configured, fake_powerbi):
    authorize = await client.get("/api/v1/powerbi/authorize", headers=auth_headers)
    state = parse_qs(urlparse(authorize.json()["authorization_url"]).query)["state"][0]
    await client.get("/api/v1/powerbi/callback", params={"code": "code-1", "state": state})

    await db.powerbi_connections.update_one(
        {}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=5)}}
    )
    fake_powerbi.clear()

    response = await client.get("/api/v1/powerbi/workspaces", headers=auth_headers)

    assert response.status_code == 200
    assert any("/oauth2/v2.0/token" in call for call in fake_powerbi)
    assert any("/groups" in call for call in fake_powerbi)


async def test_callback_rejects_a_state_it_did_not_issue(client, configured, fake_powerbi):
    response = await client.get("/api/v1/powerbi/callback", params={"code": "code-1", "state": "not-ours"})

    assert response.status_code == 307
    assert "error=" in response.headers["location"]
    assert "expired" in response.headers["location"]
    assert fake_powerbi == []


async def test_callback_surfaces_azure_refusals(client, configured, fake_powerbi):
    response = await client.get(
        "/api/v1/powerbi/callback",
        params={"error": "access_denied", "error_description": "The user cancelled the sign-in"},
    )

    assert response.status_code == 307
    assert "cancelled" in response.headers["location"]


async def test_connection_is_scoped_to_the_signed_in_user(client, auth_headers, configured, fake_powerbi):
    authorize = await client.get("/api/v1/powerbi/authorize", headers=auth_headers)
    state = parse_qs(urlparse(authorize.json()["authorization_url"]).query)["state"][0]
    await client.get("/api/v1/powerbi/callback", params={"code": "code-1", "state": state})

    other = await client.post(
        "/api/v1/auth/register",
        json={"email": "second@example.com", "password": "SecondPassword123!", "full_name": "Second User"},
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}

    assert (await client.get("/api/v1/powerbi/status", headers=other_headers)).json()["connected"] is False
    assert (await client.get("/api/v1/powerbi/workspaces", headers=other_headers)).status_code == 409
