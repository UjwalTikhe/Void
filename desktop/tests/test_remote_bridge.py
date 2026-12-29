from __future__ import annotations

from unittest.mock import MagicMock

from app.main_window import RemoteAnalysisWorker


def test_remote_analysis_maps_local_project_to_server_ids(tmp_path) -> None:
    dataset = tmp_path / "data.csv"
    dataset.write_text("a,b\n1,2\n", encoding="utf-8")
    client = MagicMock()
    client.create_project.return_value = (True, {"id": "remote-project"}, "created")
    client.upload_dataset.return_value = (True, {"id": "remote-dataset"}, "uploaded")
    client.trigger_decision_analysis.return_value = (
        True,
        {"task_id": "task-1", "analysis_id": "analysis-1"},
        "queued",
    )
    events: list[tuple[bool, str, dict]] = []
    worker = RemoteAnalysisWorker(
        client,
        {"name": "Local project", "description": "Explain churn"},
        str(dataset),
    )
    worker.submitted.connect(lambda success, message, mapping: events.append((success, message, mapping)))
    worker.run()

    assert events[0][0] is True
    assert events[0][2]["server_project_id"] == "remote-project"
    assert events[0][2]["server_dataset_id"] == "remote-dataset"
    assert events[0][2]["server_task_id"] == "task-1"
    client.create_project.assert_called_once()
    client.upload_dataset.assert_called_once_with("remote-project", str(dataset))
