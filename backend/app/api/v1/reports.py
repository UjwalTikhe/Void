from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.core.dependencies import get_current_active_user, get_database
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.db.repositories.analysis_repository import AnalysisRepository
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.db.repositories.project_repository import ProjectRepository
from app.db.repositories.user_repository import UserModel
from app.engines.reporting import ComposedReport, compose_report, render_html, render_markdown

router = APIRouter(prefix="/reports", tags=["Reports"])


async def _compose_for_dataset(dataset_id: str, current_user: UserModel, db) -> ComposedReport:
    dataset = await DatasetRepository(db).get(dataset_id)
    if not dataset:
        raise NotFoundError("Dataset not found")
    if dataset.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

    analysis = await AnalysisRepository(db).find_by_dataset(dataset_id)
    if not analysis:
        raise NotFoundError(
            "No analysis has been run on this dataset yet. Run the decision analysis first, then open the report."
        )
    if analysis.status == "running":
        raise ConflictError("The analysis is still running. The report is ready as soon as it finishes.")
    if analysis.status != "completed":
        raise ConflictError(
            "The analysis did not complete, so there is nothing to report yet. "
            + (analysis.error or "Run it again from the Analysis tab.")
        )

    project = await ProjectRepository(db).get(dataset.project_id)
    profile = await ProfileRepository(db).find_by_dataset(dataset_id)
    return compose_report(project=project, dataset=dataset, profile=profile, analysis=analysis)


def _filename(report: ComposedReport, extension: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", f"{report.project_name}-{report.dataset_name}".lower()).strip("-")
    return f"{stem or 'report'}-analysis.{extension}"


@router.get("/datasets/{dataset_id}", response_model=ComposedReport)
async def get_report(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db=Depends(get_database),
):
    """The report as structured sections, built only from stored analysis records."""
    return await _compose_for_dataset(dataset_id, current_user, db)


@router.get("/datasets/{dataset_id}/export")
async def export_report(
    dataset_id: str,
    fmt: str = Query("markdown", alias="format", pattern="^(markdown|html)$"),
    current_user: UserModel = Depends(get_current_active_user),
    db=Depends(get_database),
):
    """Download the same report as Markdown, or as printable HTML."""
    report = await _compose_for_dataset(dataset_id, current_user, db)

    if fmt == "html":
        body, media_type, extension = render_html(report), "text/html; charset=utf-8", "html"
    else:
        body, media_type, extension = render_markdown(report), "text/markdown; charset=utf-8", "md"

    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{_filename(report, extension)}"'},
    )
