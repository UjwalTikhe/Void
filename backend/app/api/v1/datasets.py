from __future__ import annotations
import uuid
import hashlib
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, UploadFile, Form, File, BackgroundTasks
from pydantic import BaseModel
from app.core.config import settings
from app.core.dependencies import get_database, get_current_active_user
from app.db.repositories.dataset_repository import DatasetRepository, DatasetModel
from app.db.repositories.project_repository import ProjectRepository
from app.db.repositories.user_repository import UserModel
from app.core.exceptions import DatasetValidationError, NotFoundError, AuthorizationError

class DatasetResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    filename: str
    original_filename: str
    file_size: int
    file_type: str
    mime_type: str
    storage_path: str
    row_count: int | None
    column_count: int | None
    selected_sheet: str | None
    upload_status: str
    dataset_hash: str | None
    created_at: datetime
    updated_at: datetime

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xlsm", ".xls"}
ALLOWED_MIMES = {
    "text/csv", "application/vnd.ms-excel",
    "application/vnd.ms-excel.sheet.macroEnabled.12",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/csv", "text/plain"
}

router = APIRouter(prefix="/datasets", tags=["Datasets"])

@router.post("/upload", response_model=DatasetResponse, status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    project_id: str = Form(...),
    selected_sheet: str | None = Form(None),
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    proj_repo = ProjectRepository(db)
    project = await proj_repo.get(project_id)
    if not project or project.status != "active":
        raise NotFoundError("Project not found")
    if project.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DatasetValidationError(f"Invalid extension {ext}")
        
    mime = file.content_type
    if mime not in ALLOWED_MIMES and ext != ".csv":
        raise DatasetValidationError(f"Invalid MIME type {mime}")
        
    content = await file.read()
    if not content:
        raise DatasetValidationError("Uploaded file is empty")
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise DatasetValidationError(f"File exceeds max size of {settings.MAX_UPLOAD_SIZE_MB}MB")
        
    file_type = "csv" if ext == ".csv" else ext.strip(".")
    
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    stored_filename = f"{uuid.uuid4()}{ext}"
    storage_path = upload_dir / stored_filename
    
    with open(storage_path, "wb") as f:
        f.write(content)
        
    file_hash = hashlib.sha256(content).hexdigest()
    
    ds_repo = DatasetRepository(db)
    dataset = DatasetModel(
        project_id=project_id,
        user_id=str(current_user.id),
        filename=stored_filename,
        original_filename=file.filename or "unknown",
        file_size=len(content),
        file_type=file_type,
        mime_type=mime or "application/octet-stream",
        storage_path=str(storage_path.absolute()),
        selected_sheet=selected_sheet,
        dataset_hash=file_hash
    )
    
    created = await ds_repo.create(dataset)
    return created

@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = DatasetRepository(db)
    ds = await repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
    return ds

@router.get("/{dataset_id}/preview")
async def preview_dataset(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    import pandas as pd
    repo = DatasetRepository(db)
    ds = await repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
        
    try:
        if ds.file_type == "csv":
            df = pd.read_csv(ds.storage_path, nrows=20)
        else:
            df = pd.read_excel(ds.storage_path, sheet_name=ds.selected_sheet, nrows=20)
        
        # fill nan with None to serialize correctly
        df = df.astype(object).where(pd.notnull(df), None)
        return {"columns": df.columns.tolist(), "data": df.to_dict(orient="records")}
    except Exception as e:
        raise DatasetValidationError(f"Could not read dataset preview: {e}")

@router.get("/{dataset_id}/sheets")
async def get_excel_sheets(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    import pandas as pd
    repo = DatasetRepository(db)
    ds = await repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")
        
    if ds.file_type == "csv":
        return {"sheets": []}
        
    try:
        xl = pd.ExcelFile(ds.storage_path)
        return {"sheets": xl.sheet_names}
    except Exception as e:
        raise DatasetValidationError(f"Could not read excel sheets: {e}")

@router.get("/{dataset_id}/profile")
async def get_dataset_profile(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    from app.db.repositories.profile_repository import ProfileRepository
    repo = DatasetRepository(db)
    ds = await repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

    profile = await ProfileRepository(db).find_by_dataset(dataset_id)
    if not profile:
        raise NotFoundError("Profile not found")
    return profile.model_dump(by_alias=False)

@router.delete("/{dataset_id}", status_code=204)
async def delete_dataset(
    dataset_id: str,
    current_user: UserModel = Depends(get_current_active_user),
    db = Depends(get_database)
):
    repo = DatasetRepository(db)
    ds = await repo.get(dataset_id)
    if not ds:
        raise NotFoundError("Dataset not found")
    if ds.user_id != str(current_user.id):
        raise AuthorizationError("Access denied")

    await repo.delete(dataset_id)
    try:
        Path(ds.storage_path).unlink(missing_ok=True)
    except OSError:
        pass
