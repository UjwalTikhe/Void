from __future__ import annotations

import io
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.dependencies import get_current_active_user, get_database
from app.core.exceptions import AuthorizationError, NotFoundError
from app.db.repositories.dataset_repository import DatasetRepository
from app.engines.bi_studio.service import (
    BIChartRequest,
    BIChartResponse,
    BIMutateRequest,
    BIMutateResponse,
    BIStateResponse,
    bi_studio_manager,
)
from app.engines.dataio import load_dataframe

router = APIRouter(prefix="/bi-studio", tags=["BI Studio"])


async def _load_session(dataset_id: str, current_user, db):
    dataset = await DatasetRepository(db).get(dataset_id)
    if not dataset:
        raise NotFoundError("Dataset not found")
    if dataset.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
    return bi_studio_manager.get_or_create(
        user_id=str(current_user.id),
        dataset_id=dataset_id,
        filename=dataset.original_filename,
        df_loader=lambda: load_dataframe(
            dataset.storage_path, dataset.file_type, getattr(dataset, "selected_sheet", None)
        ),
    )


@router.get("/{dataset_id}/state", response_model=BIStateResponse)
async def get_state(
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.state()


@router.post("/{dataset_id}/chart", response_model=BIChartResponse)
async def build_chart(
    dataset_id: str,
    request: BIChartRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.chart(request)


@router.post("/{dataset_id}/mutate", response_model=BIMutateResponse)
async def mutate_dataframe(
    dataset_id: str,
    request: BIMutateRequest,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.mutate(request.command, request.selection)


@router.post("/{dataset_id}/undo", response_model=BIMutateResponse)
async def undo_change(
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.undo()


@router.post("/{dataset_id}/redo", response_model=BIMutateResponse)
async def redo_change(
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.redo()


@router.post("/{dataset_id}/reset", response_model=BIMutateResponse)
async def reset_dataframe(
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    return session.reset()


@router.get("/{dataset_id}/export")
async def export_clean_csv(
    dataset_id: str,
    current_user=Depends(get_current_active_user),
    db=Depends(get_database),
):
    session = await _load_session(dataset_id, current_user, db)
    buf = io.StringIO()
    with session._lock:
        session.df.to_csv(buf, index=False)
    buf.seek(0)
    out_name = f"{Path(session.filename).stem}_clean.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )
