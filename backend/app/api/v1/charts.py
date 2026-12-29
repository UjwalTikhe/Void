from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_active_user, get_database
from app.core.exceptions import AuthorizationError, NotFoundError
from app.db.repositories.project_repository import ProjectRepository
from app.engines.charts.schemas import (
    BuildChartRequest,
    ChartEditResult,
    ChartResult,
    ChartSelection,
    EditChartRequest,
    KindChangeRequest,
)
from app.engines.charts.service import ChartService

router = APIRouter(prefix="/charts", tags=["Charts"])


async def _assert_project_access(project_id: str, user_id: str, db) -> None:
    project = await ProjectRepository(db).get(project_id)
    if not project:
        raise NotFoundError("Project not found")
    if project.user_id != str(user_id):
        raise AuthorizationError("Access denied")


@router.post("/build", response_model=ChartResult)
async def build_chart(
    request: BuildChartRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    """Turns one plain-language sentence into a chart drawn from real data."""
    await _assert_project_access(request.project_id, current_user.id, db)
    return await ChartService(db).build_from_message(
        project_id=request.project_id,
        user_id=str(current_user.id),
        message=request.message,
        dataset_id=request.dataset_id,
        workspace_id=request.workspace_id,
        powerbi_dataset_id=request.powerbi_dataset_id,
    )


@router.post("/selection", response_model=ChartEditResult)
async def apply_marked_points(
    request: ChartSelection,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    """Applies points marked on the chart as a non-destructive view filter."""
    return await ChartService(db).apply_selection(
        user_id=str(current_user.id), selection=request, message=request.message
    )


@router.post("/{chart_id}/edit", response_model=ChartEditResult)
async def edit_chart(
    chart_id: str,
    request: EditChartRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await ChartService(db).edit_with_message(
        chart_id=chart_id, user_id=str(current_user.id), message=request.message
    )


@router.post("/{chart_id}/kind", response_model=ChartResult)
async def change_chart_kind(
    chart_id: str,
    request: KindChangeRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await ChartService(db).set_kind(
        chart_id=chart_id, user_id=str(current_user.id), kind=request.kind
    )


@router.get("/{chart_id}", response_model=ChartResult)
async def get_chart(
    chart_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await ChartService(db).get_chart(chart_id=chart_id, user_id=str(current_user.id))


@router.delete("/{chart_id}/filters/{index}", response_model=ChartResult)
async def remove_filter(
    chart_id: str,
    index: int,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    return await ChartService(db).remove_filter(
        chart_id=chart_id, user_id=str(current_user.id), index=index
    )
