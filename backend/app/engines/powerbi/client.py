"""Thin Power BI REST client.

Only the calls the product actually makes live here: sign-in, workspace and
dataset discovery, dataset schema, and DAX queries through Execute Query.
Every failure is turned into a sentence a beginner can act on.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from app.core.exceptions import PowerBIError
from app.engines.powerbi.schemas import (
    Dataset,
    DatasetColumn,
    DatasetSchema,
    DatasetTable,
    Report,
    TokenSet,
    Workspace,
)

API_ROOT = "https://api.powerbi.com/v1.0/myorg"
MAX_SCHEMA_TABLES = 40


def _decode_unverified(token: str) -> dict[str, Any]:
    """Reads display claims (upn) out of a token we just received from Azure."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(payload))
        return decoded if isinstance(decoded, dict) else {}
    except (IndexError, ValueError, json.JSONDecodeError):
        return {}


def _account_of(payload: dict[str, Any]) -> str:
    for claim in ("upn", "preferred_username", "unique_name", "appid"):
        value = payload.get(claim)
        if isinstance(value, str) and value:
            return value
    return ""


def _error_message(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    error = payload.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, dict):
            return str(message.get("value") or "")
        if isinstance(message, str):
            return message
        code = error.get("code")
        return str(code) if code else ""
    # OAuth token failures carry the useful text in error_description.
    description = payload.get("error_description")
    if isinstance(description, str) and description:
        return description
    if isinstance(error, str):
        return error
    detail = payload.get("message")
    return str(detail) if isinstance(detail, str) else ""


def _translate(status_code: int, service_message: str) -> str:
    detail = f" Power BI said: {service_message}" if service_message else ""
    if status_code in (401, 403):
        return (
            "Power BI refused this request, so the signed-in account may not have access to that "
            f"workspace or dataset, or the connection needs authorising again.{detail}"
        )
    if status_code == 404:
        return f"Power BI could not find that workspace, dataset, or report. It may have been renamed or deleted.{detail}"
    if status_code == 429:
        return f"Power BI is rate limiting these requests. Wait a minute and try again.{detail}"
    if status_code >= 500:
        return f"The Power BI service returned an error ({status_code}).{detail}"
    return f"Power BI could not complete that request ({status_code}).{detail}"


class PowerBIClient:
    def __init__(
        self,
        *,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        scope: str,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 30.0,
    ):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.scope = scope
        self._http = httpx.AsyncClient(timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "PowerBIClient":
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    @property
    def _authority(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0"

    def authorization_url(self, *, state: str, code_challenge: str) -> str:
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "response_mode": "query",
            "scope": self.scope,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{self._authority}/authorize?{urlencode(params)}"

    def _token_set(self, payload: dict[str, Any]) -> TokenSet:
        access_token = str(payload.get("access_token") or "")
        if not access_token:
            raise PowerBIError(
                "Azure returned a sign-in response without an access token. "
                "Check that the app registration allows this redirect URI: "
                f"{self.redirect_uri}"
            )
        expires_in = int(payload.get("expires_in") or 3600)
        return TokenSet(
            access_token=access_token,
            refresh_token=str(payload.get("refresh_token") or ""),
            scope=str(payload.get("scope") or self.scope),
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in - 60),
            account=_account_of(_decode_unverified(access_token)),
        )

    async def _token_request(self, data: dict[str, str]) -> TokenSet:
        data.update(
            client_id=self.client_id,
            client_secret=self.client_secret,
            redirect_uri=self.redirect_uri,
        )
        try:
            response = await self._http.post(f"{self._authority}/token", data=data)
        except httpx.HTTPError as exc:
            raise PowerBIError(
                "Could not reach the Azure sign-in service, so the Power BI connection could not be completed. "
                "Check the server's internet connection and try again."
            ) from exc

        if response.status_code >= 400:
            message = _error_message(_safe_json(response))
            hint = (
                "Check POWERBI_TENANT_ID, POWERBI_CLIENT_ID, and POWERBI_CLIENT_SECRET in backend/.env. "
                if response.status_code in (400, 401)
                else ""
            )
            raise PowerBIError(
                f"Azure refused the Power BI sign-in ({response.status_code}). {message} {hint}".strip()
            )
        return self._token_set(_safe_json(response))

    async def exchange_code(self, *, code: str, code_verifier: str) -> TokenSet:
        return await self._token_request(
            {"grant_type": "authorization_code", "code": code, "code_verifier": code_verifier}
        )

    async def refresh(self, *, refresh_token: str) -> TokenSet:
        return await self._token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})

    async def _request(self, method: str, url: str, token: str, json_body: dict | None = None) -> Any:
        try:
            response = await self._http.request(
                method,
                url,
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json=json_body,
            )
        except httpx.HTTPError as exc:
            raise PowerBIError(
                "Could not reach the Power BI service. Check the server's internet connection and try again."
            ) from exc

        if response.status_code >= 400:
            raise PowerBIError(_translate(response.status_code, _error_message(_safe_json(response))))
        if response.status_code == 204 or not response.content:
            return None
        return _safe_json(response)

    async def list_workspaces(self, token: str) -> list[Workspace]:
        payload = await self._request("GET", f"{API_ROOT}/groups?$top=100", token)
        groups = (payload or {}).get("value") or []
        return [
            Workspace(
                id=str(group.get("id")),
                name=str(group.get("name") or "Untitled workspace"),
                type=group.get("type"),
                is_read_only=bool(group.get("isReadOnly")),
                is_on_dedicated_capacity=group.get("isOnDedicatedCapacity"),
            )
            for group in groups
            if group.get("id")
        ]

    async def list_datasets(self, token: str, workspace_id: str) -> list[Dataset]:
        payload = await self._request("GET", f"{API_ROOT}/groups/{workspace_id}/datasets", token)
        return [
            Dataset(
                id=str(item.get("id")),
                name=str(item.get("name") or "Untitled dataset"),
                configured_by=item.get("configuredBy"),
                add_rows_api_enabled=bool(item.get("addRowsAPIEnabled")),
                tables=[str(table.get("name")) for table in (item.get("tables") or []) if table.get("name")],
            )
            for item in (payload or {}).get("value") or []
            if item.get("id")
        ]

    async def list_reports(self, token: str, workspace_id: str) -> list[Report]:
        payload = await self._request("GET", f"{API_ROOT}/groups/{workspace_id}/reports", token)
        return [
            Report(
                id=str(item.get("id")),
                name=str(item.get("name") or "Untitled report"),
                web_url=item.get("webUrl"),
                dataset_id=item.get("datasetId"),
            )
            for item in (payload or {}).get("value") or []
            if item.get("id")
        ]

    async def get_schema(self, token: str, workspace_id: str, dataset_id: str) -> DatasetSchema:
        base = f"{API_ROOT}/groups/{workspace_id}/datasets/{dataset_id}"
        tables_payload = await self._request("GET", f"{base}/tables", token)
        names = [str(table.get("name")) for table in (tables_payload or {}).get("value") or [] if table.get("name")]
        truncated = len(names) > MAX_SCHEMA_TABLES

        tables: list[DatasetTable] = []
        for name in names[:MAX_SCHEMA_TABLES]:
            columns_payload = await self._request("GET", f"{base}/tables/{quote(name, safe='')}/columns", token)
            tables.append(
                DatasetTable(
                    name=name,
                    columns=[
                        DatasetColumn(name=str(column.get("name")), data_type=column.get("dataType"))
                        for column in (columns_payload or {}).get("value") or []
                        if column.get("name")
                    ],
                )
            )
        return DatasetSchema(dataset_id=dataset_id, tables=tables, truncated=truncated)

    async def execute_query(self, token: str, workspace_id: str, dataset_id: str, dax: str) -> list[dict[str, Any]]:
        payload = await self._request(
            "POST",
            f"{API_ROOT}/groups/{workspace_id}/datasets/{dataset_id}/executeQuery",
            token,
            json_body={"queries": [{"query": dax}], "serializerSettings": {"includeNulls": True}},
        )
        results = ((payload or {}).get("results") or [{}])[0]
        tables = results.get("tables") or []
        if not tables:
            return []

        table = tables[0]
        columns = [str(column.get("name")) for column in table.get("columns") or []]
        rows: list[dict[str, Any]] = []
        for values in table.get("rows") or []:
            if isinstance(values, dict):
                rows.append(values)
            else:
                rows.append(dict(zip(columns, values)))
        return rows


def _safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None
