"""Local workspace persistence and lightweight dataset profiling.

This module is deliberately independent of the web/API stack.  A desktop
user can create a project, open a CSV/TSV/XLSX file, and inspect useful
metadata even when MongoDB, Redis, and a network connection are unavailable.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import tempfile
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


MAX_PROFILE_DATA_ROWS = 100_000


class WorkspaceError(RuntimeError):
    """Raised when a local workspace operation cannot be completed."""


class DatasetProfileError(WorkspaceError):
    """Raised when a selected file cannot be profiled."""


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


_MISSING_TOKENS = {
    "",
    "na",
    "n/a",
    "na.",
    "nan",
    "<na>",
    "null",
    "none",
    "?",
    "-",
}


def _clean_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    # ``float('nan')`` is the value produced by pandas for blank cells.
    if text != text or text.lower() in _MISSING_TOKENS:
        return ""
    return text


def _safe_float(value: str) -> float | None:
    try:
        result = float(value.replace(",", "").strip())
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _looks_like_date(value: str) -> bool:
    value = value.strip()
    if not value or len(value) > 40:
        return False
    patterns = (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    )
    for pattern in patterns:
        try:
            datetime.strptime(value[: len(value) + 2], pattern)
            return True
        except ValueError:
            continue
    return bool(re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}", value))


def _format_number(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        if not math.isfinite(value):
            return "—"
        if abs(value) >= 1000:
            return f"{value:,.0f}"
        return f"{value:.{digits}g}"
    return str(value)


class WorkspaceStore:
    """Atomic JSON-backed storage for projects and dataset metadata."""

    VERSION = 1

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        if path is None:
            path = Path.home() / ".datamentor" / "workspace.json"
        self.path = Path(path).expanduser()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            # Keep the UI alive even if the configured directory is locked.
            self.path = Path(tempfile.gettempdir()) / "datamentor-workspace.json"
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._memory_only = False
        self._memory: dict[str, Any] = {"version": self.VERSION, "projects": []}
        if not self.path.exists():
            try:
                self._write(self._memory)
            except WorkspaceError:
                self._memory_only = True

    def _read(self) -> dict[str, Any]:
        if self._memory_only:
            return self._memory
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                value = json.load(handle)
            if not isinstance(value, dict):
                raise ValueError("workspace root must be an object")
            projects = value.get("projects", [])
            if not isinstance(projects, list):
                raise ValueError("projects must be a list")
            value["version"] = value.get("version", self.VERSION)
            value["projects"] = [p for p in projects if isinstance(p, dict)]
            return value
        except FileNotFoundError:
            return {"version": self.VERSION, "projects": []}
        except (OSError, json.JSONDecodeError, ValueError):
            # Keep a damaged file for recovery and continue with an empty
            # workspace.  Recreate a valid file immediately so projects made
            # in this session are not lost when the store is memory-only.
            try:
                backup = self.path.with_suffix(
                    self.path.suffix + f".corrupt-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
                )
                self.path.replace(backup)
            except OSError:
                pass
            self._memory = {"version": self.VERSION, "projects": []}
            self._memory_only = False
            try:
                self._write(self._memory)
            except WorkspaceError:
                self._memory_only = True
            return self._memory

    def _write(self, value: dict[str, Any]) -> None:
        if self._memory_only:
            self._memory = value
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, temporary = tempfile.mkstemp(
                prefix="workspace-", suffix=".tmp", dir=str(self.path.parent)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(value, handle, indent=2, ensure_ascii=False)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, self.path)
            finally:
                try:
                    if os.path.exists(temporary):
                        os.unlink(temporary)
                except OSError:
                    pass
        except OSError as exc:
            raise WorkspaceError(f"Could not save local workspace: {exc}") from exc

    def flush(self) -> None:
        """Persist the current in-memory state (used during shutdown)."""
        self._write(self._read())

    def list_projects(self, query: str = "") -> list[dict[str, Any]]:
        projects = list(self._read().get("projects", []))
        projects.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        query = query.strip().lower()
        if not query:
            return projects
        return [
            project
            for project in projects
            if query in str(project.get("name", "")).lower()
            or query in str(project.get("description", "")).lower()
        ]

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        return next(
            (project for project in self._read().get("projects", [])
             if str(project.get("id")) == str(project_id)),
            None,
        )

    def create_project(self, name: str, description: str = "") -> dict[str, Any]:
        clean_name = " ".join(str(name).strip().split())
        if not clean_name:
            raise WorkspaceError("Project name cannot be empty")
        if len(clean_name) > 120:
            raise WorkspaceError("Project name is too long")
        value = self._read()
        timestamp = _now()
        project = {
            "id": uuid.uuid4().hex,
            "name": clean_name[:120],
            "description": str(description).strip()[:1000],
            "status": "active",
            "created_at": timestamp,
            "updated_at": timestamp,
            "dataset": None,
            "server_project_id": None,
            "server_dataset_id": None,
            "server_analysis_id": None,
            "server_task_id": None,
        }
        value.setdefault("projects", []).append(project)
        self._write(value)
        return dict(project)

    def update_project(
        self, project_id: str, updates: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        updates = updates or {}
        value = self._read()
        for project in value.get("projects", []):
            if str(project.get("id")) == str(project_id):
                for key in (
                    "name",
                    "description",
                    "status",
                    "server_project_id",
                    "server_dataset_id",
                    "server_analysis_id",
                    "server_task_id",
                ):
                    if key in updates:
                        if key == "name":
                            clean_name = " ".join(str(updates[key]).strip().split())
                            if not clean_name:
                                raise WorkspaceError("Project name cannot be empty")
                            project[key] = clean_name[:120]
                        elif key.startswith("server_"):
                            raw = updates[key]
                            project[key] = None if raw in (None, "") else str(raw).strip()
                        else:
                            project[key] = str(updates[key]).strip()[:1000]
                project["updated_at"] = _now()
                self._write(value)
                return dict(project)
        raise WorkspaceError("Project not found")

    def delete_project(self, project_id: str) -> bool:
        value = self._read()
        before = len(value.get("projects", []))
        value["projects"] = [
            project
            for project in value.get("projects", [])
            if str(project.get("id")) != str(project_id)
        ]
        deleted = len(value["projects"]) != before
        if deleted:
            self._write(value)
        return deleted

    def attach_dataset(self, project_id: str, dataset: dict[str, Any]) -> dict[str, Any]:
        value = self._read()
        for project in value.get("projects", []):
            if str(project.get("id")) == str(project_id):
                project["dataset"] = dataset
                project["updated_at"] = _now()
                project["status"] = "profiled" if dataset.get("row_count", 0) else "active"
                self._write(value)
                return dict(project)
        raise WorkspaceError("Project not found")

    @staticmethod
    def profile_file(
        path: str | os.PathLike[str],
        cancel_check: Callable[[], bool] | None = None,
        max_size_mb: int = 100,
    ) -> dict[str, Any]:
        """Profile CSV/TSV or Excel files using lightweight local readers."""

        file_path = Path(path).expanduser()
        if not file_path.exists() or not file_path.is_file():
            raise DatasetProfileError("The selected file could not be found.")
        suffix = file_path.suffix.lower()
        if suffix not in {".csv", ".tsv", ".xlsx", ".xlsm", ".xls"}:
            raise DatasetProfileError("Choose a CSV, TSV, or Excel file.")
        try:
            size = file_path.stat().st_size
        except OSError as exc:
            raise DatasetProfileError(f"Could not read the selected file: {exc}") from exc
        if size == 0:
            raise DatasetProfileError("The selected file is empty.")
        if size > max(1, int(max_size_mb)) * 1024 * 1024:
            raise DatasetProfileError(
                f"For this local preview, choose a file smaller than {max(1, int(max_size_mb))} MB."
            )

        if suffix in {".csv", ".tsv"}:
            rows, truncated = _read_delimited(file_path, suffix, cancel_check)
        else:
            rows, truncated = _read_excel(file_path, cancel_check)

        _check_cancel(cancel_check)
        if not rows:
            raise DatasetProfileError("The file does not contain a readable header row.")
        headers = _unique_headers(rows[0])
        data_rows = rows[1:]
        if not data_rows:
            # Still show useful column metadata for a header-only file.
            data_rows = []
        columns = [_profile_column(headers[i], [row[i] if i < len(row) else "" for row in data_rows])
                   for i in range(len(headers))]
        missing_cells = sum(int(column["missing_count"]) for column in columns)
        total_cells = max(1, len(data_rows) * len(headers))
        normalized_rows = [
            tuple(_clean_cell(value) for value in row[: len(headers)])
            for row in data_rows
        ]
        duplicate_rows = len(normalized_rows) - len(set(normalized_rows))
        numerical_count = sum(1 for column in columns if column["inferred_type"] == "numerical")
        categorical_count = sum(1 for column in columns if column["inferred_type"] in {"categorical", "text"})
        datetime_count = sum(1 for column in columns if column["inferred_type"] == "datetime")
        return {
            "filename": file_path.name,
            "path": str(file_path),
            "file_type": suffix.lstrip(".").upper(),
            "file_size": size,
            "row_count": len(data_rows),
            "profiled_row_count": len(data_rows),
            "truncated": truncated,
            "column_count": len(headers),
            "missing_count": missing_cells,
            "missing_percentage": round(missing_cells / total_cells * 100, 2),
            "duplicate_rows": duplicate_rows,
            "duplicate_percentage": round(duplicate_rows / max(1, len(data_rows)) * 100, 2),
            "numerical_count": numerical_count,
            "categorical_count": categorical_count,
            "datetime_count": datetime_count,
            "columns": columns,
            "sample_rows": [
                {headers[i]: _clean_cell(row[i] if i < len(row) else "") for i in range(len(headers))}
                for row in data_rows[:8]
            ],
            "profiled_at": _now(),
        }


def _check_cancel(cancel_check: Callable[[], bool] | None) -> None:
    if cancel_check is not None and cancel_check():
        raise DatasetProfileError("Profiling cancelled")


def _read_delimited(
    path: Path,
    suffix: str,
    cancel_check: Callable[[], bool] | None = None,
) -> tuple[list[list[str]], bool]:
    # Read a bounded sample for the interactive desktop preview.  The UI
    # labels this as a preview, while the backend can perform full profiling.
    max_rows = MAX_PROFILE_DATA_ROWS + 1  # header + data rows
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        sample = handle.read(16_384)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = "\t" if suffix == ".tsv" else ","
        rows: list[list[str]] = []
        truncated = False
        for row in csv.reader(handle, delimiter=delimiter):
            _check_cancel(cancel_check)
            if not any(str(value).strip() for value in row):
                continue
            rows.append([str(value) for value in row])
            if len(rows) > max_rows:
                truncated = True
                rows = rows[:max_rows]
                break
    return rows, truncated


def _read_excel(
    path: Path,
    cancel_check: Callable[[], bool] | None = None,
) -> tuple[list[list[str]], bool]:
    if path.suffix.lower() == ".xls":
        try:
            import pandas as pd
        except ImportError as exc:
            raise DatasetProfileError(
                "Legacy .xls support needs pandas and xlrd. "
                "Install desktop[excel] or convert the file to .xlsx/CSV."
            ) from exc
        try:
            # header=None is intentional: the generic profiler below owns
            # header detection and must not silently discard the first row.
            frame = pd.read_excel(
                path,
                header=None,
                nrows=MAX_PROFILE_DATA_ROWS + 2,
            )
            rows: list[list[str]] = []
            truncated = len(frame) > MAX_PROFILE_DATA_ROWS + 1
            for row in frame.itertuples(index=False, name=None):
                _check_cancel(cancel_check)
                values = []
                for value in row:
                    if value is None:
                        values.append("")
                    else:
                        try:
                            if pd.isna(value):
                                values.append("")
                            else:
                                values.append(str(value))
                        except (TypeError, ValueError):
                            values.append(str(value))
                rows.append(values)
            if truncated:
                rows = rows[: MAX_PROFILE_DATA_ROWS + 1]
            return rows, truncated
        except DatasetProfileError:
            raise
        except ImportError as exc:
            raise DatasetProfileError(
                "Legacy .xls support needs pandas and xlrd. "
                "Install desktop[excel] or convert the file to .xlsx/CSV."
            ) from exc
        except Exception as exc:
            raise DatasetProfileError(f"Could not read the Excel workbook: {exc}") from exc

    try:
        from openpyxl import load_workbook
    except ImportError:
        return _read_xlsx_builtin(path, cancel_check)

    workbook = None
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook.active
        rows: list[list[str]] = []
        truncated = False
        for row in sheet.iter_rows(max_row=MAX_PROFILE_DATA_ROWS + 2, values_only=True):
            _check_cancel(cancel_check)
            values = ["" if value is None else str(value) for value in row]
            if any(value.strip() for value in values):
                rows.append(values)
            if len(rows) > MAX_PROFILE_DATA_ROWS + 1:
                truncated = True
                rows = rows[: MAX_PROFILE_DATA_ROWS + 1]
                break
        return rows, truncated
    except DatasetProfileError:
        raise
    except Exception as exc:
        # Some minimal XLSX files are readable by the standard-library
        # fallback even when openpyxl rejects missing package metadata.
        try:
            return _read_xlsx_builtin(path, cancel_check)
        except DatasetProfileError:
            raise DatasetProfileError(f"Could not read the Excel workbook: {exc}") from exc
    finally:
        if workbook is not None:
            workbook.close()


def _read_xlsx_builtin(
    path: Path,
    cancel_check: Callable[[], bool] | None = None,
) -> tuple[list[list[str]], bool]:
    """Read a basic XLSX sheet with the standard library.

    ``openpyxl`` is preferred when installed, but keeping a small fallback
    means the desktop client can still preview a normal workbook on a clean
    machine.  It intentionally supports the common cell types used for data
    tables rather than trying to be a full spreadsheet renderer.
    """
    namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    try:
        with zipfile.ZipFile(path) as archive:
            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in archive.namelist():
                shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                for item in shared_root.findall("x:si", namespace):
                    shared_strings.append(
                        "".join(text.text or "" for text in item.findall(".//x:t", namespace))
                    )

            sheet_names = sorted(
                name
                for name in archive.namelist()
                if name.startswith("xl/worksheets/") and name.endswith(".xml")
            )
            if not sheet_names:
                raise DatasetProfileError("The Excel workbook does not contain a worksheet.")
            sheet_root = ET.fromstring(archive.read(sheet_names[0]))
            rows: list[list[str]] = []
            truncated = False
            next_row = 1
            for row_node in sheet_root.findall(".//x:sheetData/x:row", namespace):
                _check_cancel(cancel_check)
                row_number = int(row_node.attrib.get("r", next_row))
                next_row = row_number + 1
                cells: dict[int, str] = {}
                for cell in row_node.findall("x:c", namespace):
                    reference = cell.attrib.get("r", "")
                    column = _column_index(reference) if reference else len(cells)
                    cell_type = cell.attrib.get("t", "")
                    if cell_type == "inlineStr":
                        value = "".join(
                            text.text or "" for text in cell.findall(".//x:t", namespace)
                        )
                    else:
                        value_node = cell.find("x:v", namespace)
                        value = "" if value_node is None or value_node.text is None else value_node.text
                        if cell_type == "s":
                            try:
                                value = shared_strings[int(value)]
                            except (ValueError, IndexError):
                                value = ""
                        elif cell_type == "b":
                            value = "TRUE" if value == "1" else "FALSE"
                    cells[column] = value
                if cells:
                    width = max(cells) + 1
                    values = [cells.get(index, "") for index in range(width)]
                    if any(str(value).strip() for value in values):
                        rows.append(values)
                if len(rows) > MAX_PROFILE_DATA_ROWS + 1:
                    truncated = True
                    rows = rows[: MAX_PROFILE_DATA_ROWS + 1]
                    break
            return rows, truncated
    except DatasetProfileError:
        raise
    except (OSError, zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
        raise DatasetProfileError(f"Could not read the Excel workbook: {exc}") from exc


def _column_index(reference: str) -> int:
    letters = re.match(r"^[A-Za-z]+", reference or "")
    if not letters:
        return 0
    value = 0
    for character in letters.group(0).upper():
        value = value * 26 + ord(character) - ord("A") + 1
    return value - 1


def _unique_headers(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    used: Counter[str] = Counter()
    for index, value in enumerate(values, start=1):
        base = str(value).strip() or f"column_{index}"
        used[base] += 1
        result.append(base if used[base] == 1 else f"{base}_{used[base]}")
    return result


def _profile_column(name: str, values: list[str]) -> dict[str, Any]:
    clean = [_clean_cell(value) for value in values]
    non_empty = [value for value in clean if value]
    missing = len(clean) - len(non_empty)
    unique_values = set(non_empty)
    numeric_values = [_safe_float(value) for value in non_empty]
    numeric = [value for value in numeric_values if value is not None]
    numeric_ratio = len(numeric) / max(1, len(non_empty))
    if non_empty and numeric_ratio >= 0.9:
        inferred = "numerical"
    elif non_empty and sum(_looks_like_date(value) for value in non_empty) / len(non_empty) >= 0.8:
        inferred = "datetime"
    elif len(unique_values) <= max(20, len(non_empty) * 0.25):
        inferred = "categorical"
    else:
        inferred = "text"

    column: dict[str, Any] = {
        "name": name,
        "inferred_type": inferred,
        "missing_count": missing,
        "missing_percentage": round(missing / max(1, len(clean)) * 100, 2),
        "unique_count": len(unique_values),
        "sample_values": non_empty[:5],
    }
    if inferred == "numerical" and numeric:
        column.update(
            {
                "min": min(numeric),
                "max": max(numeric),
                "mean": sum(numeric) / len(numeric),
                "median": sorted(numeric)[len(numeric) // 2],
            }
        )
    elif inferred == "categorical":
        counts = Counter(non_empty)
        column["top_categories"] = [
            {"value": value, "count": count}
            for value, count in counts.most_common(6)
        ]
    return column


__all__ = [
    "DatasetProfileError",
    "WorkspaceError",
    "WorkspaceStore",
]
