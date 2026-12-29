"""Power BI REST client behaviour against a fake Azure/Power BI service."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from app.core.exceptions import PowerBIError
from app.engines.powerbi.client import PowerBIClient

CREDS = {
    "tenant_id": "tenant-1",
    "client_id": "client-1",
    "client_secret": "secret-1",
    "redirect_uri": "http://localhost:8000/api/v1/powerbi/callback",
    "scope": "https://analysis.windows.net/powerbi/api/.default offline_access",
}


def _fake_access_token(upn: str = "analyst@contoso.com") -> str:
    return jwt.encode(
        {"upn": upn, "exp": datetime.now(timezone.utc).timestamp() + 3600},
        "not-the-real-key",
        algorithm="HS256",
    )


def _client(handler) -> PowerBIClient:
    return PowerBIClient(**CREDS, transport=httpx.MockTransport(handler))


def test_authorization_url_carries_pkce_and_state():
    client = _client(lambda request: httpx.Response(200, json={}))
    url = client.authorization_url(state="state-1", code_challenge="challenge-1")
    query = parse_qs(urlparse(url).query)

    assert url.startswith("https://login.microsoftonline.com/tenant-1/oauth2/v2.0/authorize?")
    assert query["response_type"] == ["code"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == ["challenge-1"]
    assert query["state"] == ["state-1"]
    assert query["client_id"] == ["client-1"]
    assert query["redirect_uri"] == [CREDS["redirect_uri"]]
    assert "offline_access" in query["scope"][0]


async def test_exchange_code_parses_tokens_and_account():
    seen: dict[str, httpx.Request] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["token"] = request
        return httpx.Response(
            200,
            json={
                "access_token": _fake_access_token(),
                "refresh_token": "refresh-1",
                "expires_in": 3600,
                "scope": CREDS["scope"],
            },
        )

    async with _client(handler) as client:
        tokens = await client.exchange_code(code="code-1", code_verifier="verifier-1")

    body = seen["token"].read().decode()
    assert "grant_type=authorization_code" in body
    assert "code_verifier=verifier-1" in body
    assert "client_secret=secret-1" in body
    assert tokens.access_token
    assert tokens.refresh_token == "refresh-1"
    assert tokens.account == "analyst@contoso.com"
    assert tokens.expires_at > datetime.now(timezone.utc)


async def test_sign_in_failure_points_at_the_env_vars():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_client", "error_description": "AADSTS70011: bad scope"})

    async with _client(handler) as client:
        with pytest.raises(PowerBIError) as failure:
            await client.refresh(refresh_token="refresh-1")

    message = failure.value.detail
    assert "AADSTS70011" in message
    assert "POWERBI_CLIENT_SECRET" in message


async def test_missing_access_token_explains_the_redirect_uri():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"token_type": "Bearer"})

    async with _client(handler) as client:
        with pytest.raises(PowerBIError) as failure:
            await client.exchange_code(code="code-1", code_verifier="verifier-1")

    assert CREDS["redirect_uri"] in failure.value.detail


async def test_lists_workspaces_datasets_and_reports():
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/groups"):
            return httpx.Response(
                200,
                json={"value": [{"id": "ws-1", "name": "Sales", "type": "Workspace", "isReadOnly": False}]},
            )
        if path.endswith("/datasets"):
            return httpx.Response(
                200,
                json={"value": [{"id": "ds-1", "name": "Sales model", "tables": [{"name": "Fact"}]}]},
            )
        if path.endswith("/reports"):
            return httpx.Response(
                200, json={"value": [{"id": "rp-1", "name": "Monthly", "webUrl": "https://app.powerbi.com/x"}]}
            )
        return httpx.Response(404, json={"error": {"code": "NotFound"}})

    async with _client(handler) as client:
        workspaces = await client.list_workspaces("token")
        datasets = await client.list_datasets("token", "ws-1")
        reports = await client.list_reports("token", "ws-1")

    assert [workspace.name for workspace in workspaces] == ["Sales"]
    assert datasets[0].tables == ["Fact"]
    assert reports[0].web_url == "https://app.powerbi.com/x"


async def test_schema_reads_tables_then_columns_and_quotes_names():
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.raw_path.decode('ascii'))
        if request.url.path.endswith("/tables"):
            return httpx.Response(200, json={"value": [{"name": "Sales Fact"}]})
        return httpx.Response(
            200,
            json={"value": [{"name": "Amount", "dataType": "Double"}, {"name": "Region", "dataType": "String"}]},
        )

    async with _client(handler) as client:
        schema = await client.get_schema("token", "ws-1", "ds-1")

    assert schema.tables[0].name == "Sales Fact"
    assert [column.name for column in schema.tables[0].columns] == ["Amount", "Region"]
    assert any("Sales%20Fact" in path for path in requested)
    assert schema.truncated is False


async def test_execute_query_maps_columns_onto_rows():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "tables": [
                            {
                                "columns": [{"name": "Year"}, {"name": "Sales"}],
                                "rows": [[2023, 100.5], [2024, 220.0]],
                            }
                        ]
                    }
                ]
            },
        )

    async with _client(handler) as client:
        rows = await client.execute_query("token", "ws-1", "ds-1", "EVALUATE ROW(\"Year\", 2023)")

    assert rows == [{"Year": 2023, "Sales": 100.5}, {"Year": 2024, "Sales": 220.0}]


async def test_powerbi_refusal_is_explained_in_plain_language():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"code": "NotAllowed", "message": "Dataset not allowed"}})

    async with _client(handler) as client:
        with pytest.raises(PowerBIError) as failure:
            await client.list_datasets("token", "ws-1")

    assert "refused" in failure.value.detail
    assert "Dataset not allowed" in failure.value.detail


async def test_dax_error_message_is_passed_through():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={"error": {"code": "BadRequest", "message": {"value": "The query contains a syntax error"}}},
        )

    async with _client(handler) as client:
        with pytest.raises(PowerBIError) as failure:
            await client.execute_query("token", "ws-1", "ds-1", "EVALUATE nonsense")

    assert "syntax error" in failure.value.detail


async def test_unreachable_service_says_so():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route to host", request=request)

    async with _client(handler) as client:
        with pytest.raises(PowerBIError) as failure:
            await client.list_workspaces("token")

    assert "Could not reach the Power BI service" in failure.value.detail
