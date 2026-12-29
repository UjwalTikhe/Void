"""Writes a query result to a file the reader can download."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import pandas as pd

from app.core.config import settings

FORMATS = {"csv": ".csv", "xlsx": ".xlsx"}


def export_directory(user_id: str) -> Path:
    return Path(settings.UPLOAD_DIR) / "exports" / str(user_id)


def safe_stem(name: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return stem[:60] or "query-result"


def save_export(rows: list[dict], columns: list[str], fmt: str, user_id: str, name: str) -> Path:
    """One file per export, under the owning user's folder.

    The random suffix keeps a guessed filename from reaching someone else's
    result, and the download route additionally checks ownership.
    """
    extension = FORMATS[fmt]
    directory = export_directory(user_id)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{safe_stem(name)}-{uuid.uuid4().hex[:12]}{extension}"

    frame = pd.DataFrame(rows, columns=columns)
    if fmt == "csv":
        frame.to_csv(path, index=False)
    else:
        frame.to_excel(path, index=False)
    return path