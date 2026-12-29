from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PowerBIStatus(BaseModel):
    configured: bool
    connected: bool = False
    missing_env_vars: list[str] = Field(default_factory=list)
    setup_hint: str | None = None
    redirect_uri: str = ""
    scope_hint: str = ""

    account: str | None = None
    tenant_id: str | None = None
    scope: str | None = None
    expires_at: datetime | None = None
    needs_reconnect: bool = False


class AuthorizeResponse(BaseModel):
    authorization_url: str
    expires_in_seconds: int


class TokenSet(BaseModel):
    access_token: str
    refresh_token: str = ""
    scope: str = ""
    expires_at: datetime
    account: str = ""


class Workspace(BaseModel):
    id: str
    name: str
    type: str | None = None
    is_read_only: bool = False
    is_on_dedicated_capacity: bool | None = None


class Dataset(BaseModel):
    id: str
    name: str
    configured_by: str | None = None
    add_rows_api_enabled: bool = False
    tables: list[str] = Field(default_factory=list)


class Report(BaseModel):
    id: str
    name: str
    web_url: str | None = None
    dataset_id: str | None = None


class DatasetColumn(BaseModel):
    name: str
    data_type: str | None = None


class DatasetTable(BaseModel):
    name: str
    columns: list[DatasetColumn] = Field(default_factory=list)


class DatasetSchema(BaseModel):
    dataset_id: str
    dataset_name: str | None = None
    tables: list[DatasetTable] = Field(default_factory=list)
    truncated: bool = False


class QueryRequest(BaseModel):
    dax: str = Field(min_length=1)


class QueryResult(BaseModel):
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    dax: str
