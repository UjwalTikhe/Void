from __future__ import annotations

import zipfile
from pathlib import Path

import app.services.workspace_store as workspace_store_module
from app.services.workspace_store import WorkspaceStore


def test_project_crud_and_csv_profile(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path / "workspace.json")
    project = store.create_project("  Retention study ", "Understand churn")
    assert project["name"] == "Retention study"
    assert len(store.list_projects()) == 1

    result = WorkspaceStore.profile_file(_write_csv(tmp_path))
    assert result["row_count"] == 3
    assert result["column_count"] == 3
    assert result["missing_count"] == 1
    assert result["duplicate_rows"] == 1
    assert result["columns"][1]["inferred_type"] == "numerical"

    updated = store.update_project(project["id"], {"description": "Updated question"})
    assert updated["description"] == "Updated question"
    assert store.delete_project(project["id"]) is True
    assert store.list_projects() == []


def test_xlsx_profile_has_stdlib_fallback(tmp_path: Path) -> None:
    path = tmp_path / "sample.xlsx"
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{namespace}"><si><t>name</t></si><si><t>age</t></si></sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{namespace}"><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            '<row r="2"><c r="A2" t="inlineStr"><is><t>Ada</t></is></c><c r="B2"><v>30</v></c></row>'
            '</sheetData></worksheet>',
        )

    result = WorkspaceStore.profile_file(path)
    assert result["row_count"] == 1
    assert result["columns"][1]["inferred_type"] == "numerical"


def test_corrupt_workspace_is_recreated(tmp_path: Path) -> None:
    path = tmp_path / "workspace.json"
    path.write_text("{not-json", encoding="utf-8")
    store = WorkspaceStore(path)
    project = store.create_project("Recovered")

    assert store._memory_only is False
    assert path.exists()
    assert len(WorkspaceStore(path).list_projects()) == 1
    assert project["name"] == "Recovered"


def test_profile_marks_preview_cap_and_common_missing_tokens(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(workspace_store_module, "MAX_PROFILE_DATA_ROWS", 2)
    path = tmp_path / "missing.csv"
    path.write_text("value\n1\nN/A\nnan\nNone\n", encoding="utf-8")

    result = WorkspaceStore.profile_file(path)
    assert result["row_count"] == 2
    assert result["profiled_row_count"] == 2
    assert result["truncated"] is True
    assert result["missing_count"] == 1


def test_mapping_a_project_to_the_server_keeps_every_local_project(tmp_path: Path) -> None:
    path = tmp_path / "workspace.json"
    store = WorkspaceStore(path)
    project = store.create_project("Churn study")
    store.create_project("Second project")

    store.update_project(
        project["id"], {"server_project_id": "remote-1", "server_dataset_id": "ds-9"}
    )

    reread = WorkspaceStore(path).list_projects()
    assert {p["name"] for p in reread} == {"Churn study", "Second project"}
    mapped = next(p for p in reread if p["id"] == project["id"])
    assert mapped["server_project_id"] == "remote-1"
    assert mapped["server_dataset_id"] == "ds-9"
    assert not list(tmp_path.glob("*.corrupt-*"))


def _write_csv(tmp_path: Path) -> Path:
    path = tmp_path / "sample.csv"
    path.write_text(
        "name,age,target\nAda,30,1\nGrace,,0\nAda,30,1\n",
        encoding="utf-8",
    )
    return path
