from __future__ import annotations
from typing import Any
from pydantic import BaseModel, Field


class PreviewResult(BaseModel):
    steps_applied: list[str] = Field(default_factory=list)
    rows_before: int = 0
    rows_after: int = 0
    columns_before: int = 0
    columns_after: int = 0
    dropped_columns: list[str] = Field(default_factory=list)
    added_columns: list[str] = Field(default_factory=list)
    sample_before: list[dict[str, Any]] = Field(default_factory=list)
    sample_after: list[dict[str, Any]] = Field(default_factory=list)
