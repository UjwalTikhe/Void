from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.dependencies import get_current_active_user, get_database
from app.core.exceptions import DataMentorException
from app.engines.powerbi.schemas import (
    AuthorizeResponse,
    Dataset,
    DatasetSchema,
    PowerBIStatus,
    QueryRequest,
    QueryResult,
    Report,
    Workspace,
)
from app.engines.powerbi.service import PowerBIService

router = APIRouter(prefix="/powerbi", tags=["Power BI"])

FRONTEND_PAGE = "/powerbi"


def _frontend_redirect(params: str) -> RedirectResponse:
    base = settings.POWERBI_FRONTEND_URL.rstrip("/")
    return RedirectResponse(f"{base}{FRONTEND_PAGE}?{params}")


@router.get("/status", response_model=PowerBIStatus)
async def connection_status(current_user=Depends(get_current_active_user), db=Depends(get_database)):
    return await PowerBIService(db).status(str(current_user.id))


@router.get("/authorize", response_model=AuthorizeResponse)
async def authorize(current_user=Depends(get_current_active_user), db=Depends(get_database)):
    """Returns the Azure sign-in URL. The browser navigates to it directly."""
    return PowerBIService(db).build_authorization(str(current_user.id))


@router.get("/callback", include_in_schema=False)
async def callback(
    db=Depends(get_database),
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
):
    """Azure sends the browser back here. Nothing is rendered — the user is
    returned to the Power BI page with the outcome in the query string."""
    if error:
        message = error_description or error
        return _frontend_redirect(f"error={quote(str(message))}")
    if not code or not state:
        return _frontend_redirect(
            f"error={quote('The sign-in came back without an authorization code. Try connecting again.')}"
        )
    try:
        _, tokens = await PowerBIService(db).complete_sign_in(code=code, state=state)
    except DataMentorException as exc:
        return _frontend_redirect(f"error={quote(exc.detail)}")

    params = "connected=1"
    if tokens.account:
        params += f"&account={quote(tokens.account)}"
    return _frontend_redirect(params)


@router.post("/disconnect", status_code=204)
async def disconnect(current_user=Depends(get_current_active_user), db=Depends(get_database)):
    await PowerBIService(db).disconnect(str(current_user.id))
    return None


@router.get("/workspaces", response_model=list[Workspace])
async def list_workspaces(current_user=Depends(get_current_active_user), db=Depends(get_database)):
    return await PowerBIService(db).list_workspaces(str(current_user.id))


@router.get("/workspaces/{workspace_id}/datasets", response_model=list[Dataset])
async def list_datasets(
    workspace_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await PowerBIService(db).list_datasets(str(current_user.id), workspace_id)


@router.get("/workspaces/{workspace_id}/reports", response_model=list[Report])
async def list_reports(
    workspace_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await PowerBIService(db).list_reports(str(current_user.id), workspace_id)


@router.get("/workspaces/{workspace_id}/datasets/{dataset_id}/schema", response_model=DatasetSchema)
async def dataset_schema(
    workspace_id: str,
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await PowerBIService(db).get_schema(str(current_user.id), workspace_id, dataset_id)


@router.post("/workspaces/{workspace_id}/datasets/{dataset_id}/query", response_model=QueryResult)
async def run_dax_query(
    workspace_id: str,
    dataset_id: str,
    request: QueryRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
    row_limit: int = Query(1000, ge=1, le=10000),
):
    rows = await PowerBIService(db).execute_query(
        str(current_user.id), workspace_id, dataset_id, request.dax
    )
    return QueryResult(rows=rows[:row_limit], row_count=len(rows), dax=request.dax)
