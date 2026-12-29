"""The desktop chat must use the same backend agent as the web app."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from app.config import DesktopConfig
from app.main_window import ExportDownloadWorker, MainWindow, RemoteChatWorker
from app.services.api_client import CHAT_TIMEOUT_SECONDS, APIClient


def _response(payload: bytes) -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = payload
    resp.__enter__.return_value = resp
    return resp


def _sse(*events: dict) -> MagicMock:
    """A streamed reply, line by line, the way urllib hands it over."""
    body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
    resp = MagicMock()
    resp.__enter__.return_value = resp
    resp.__iter__.return_value = iter(body.encode("utf-8").splitlines(keepends=True))
    return resp


# Dropping the last reference to QApplication destroys every widget with it, so
# each test holds the application for as long as it holds the window.
def _window(tmp_path: Path, *, connected: bool, mapped: bool) -> tuple[QApplication, MainWindow]:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(DesktopConfig(data_directory=tmp_path, smoke_test=True))
    project = window.store.create_project("Churn study")
    if mapped:
        window.store.update_project(
            project["id"], {"server_project_id": "remote-1", "server_dataset_id": "ds-9"}
        )
    window._load_projects(select_id=project["id"])
    window.is_server_connected = connected
    window.api_client.set_token("jwt-123" if connected else None)
    # Construction stays in smoke mode to skip timers; dispatch must not.
    window.config.smoke_test = False
    app.processEvents()
    return app, window


def test_chat_waits_long_enough_for_a_full_agent_turn() -> None:
    client = APIClient("http://localhost:8000")
    with patch("urllib.request.urlopen",
               return_value=_sse({"type": "done", "message": "ok"})) as urlopen:
        success, data, _ = client.stream_chat("remote-1", "profile my data", "ds-9")

    assert success is True
    assert data["message"] == "ok"
    assert urlopen.call_args.kwargs["timeout"] == CHAT_TIMEOUT_SECONDS
    assert CHAT_TIMEOUT_SECONDS >= 120
    assert urlopen.call_args.args[0].full_url.endswith("/chat/stream")


def test_chat_failure_repeats_the_servers_own_sentence() -> None:
    client = APIClient("http://localhost:8000")
    body = json.dumps({"error": {"message": "That dataset is not in this project."}}).encode()
    error = HTTPError("http://localhost:8000/api/v1/chat/stream", 400, "Bad Request", {}, io.BytesIO(body))
    with patch("urllib.request.urlopen", side_effect=error):
        success, _, message = client.stream_chat("remote-1", "hello")

    assert success is False
    assert message == "That dataset is not in this project."


def test_stages_and_sentences_are_handed_over_as_they_arrive() -> None:
    client = APIClient("http://localhost:8000")
    seen: list[dict] = []
    stream = _sse(
        {"type": "status", "label": "Running tools on your data"},
        {"type": "token", "text": "Five rows. "},
        {"type": "token", "text": "Five columns."},
        {"type": "done", "message": "Five rows. Five columns."},
    )
    with patch("urllib.request.urlopen", return_value=stream):
        success, data, _ = client.stream_chat("remote-1", "how many rows", on_event=seen.append)

    assert success is True
    assert [event["type"] for event in seen] == ["status", "token", "token"]
    assert data["message"] == "Five rows. Five columns."


def test_an_error_event_stops_the_turn_with_the_servers_sentence() -> None:
    client = APIClient("http://localhost:8000")
    stream = _sse(
        {"type": "status", "label": "Reading your project"},
        {"type": "error", "message": "That dataset is not in this project."},
    )
    with patch("urllib.request.urlopen", return_value=stream):
        success, data, message = client.stream_chat("remote-1", "hello")

    assert success is False
    assert data == {}
    assert message == "That dataset is not in this project."


def test_a_stream_that_ends_without_a_reply_is_a_failure() -> None:
    client = APIClient("http://localhost:8000")
    with patch("urllib.request.urlopen", return_value=_sse({"type": "token", "text": "Half"})):
        success, _, message = client.stream_chat("remote-1", "hello")

    assert success is False
    assert "closed the connection" in message


def test_download_export_fetches_the_named_file() -> None:
    client = APIClient("http://localhost:8000")
    client.set_token("jwt-123")
    with patch("urllib.request.urlopen", return_value=_response(b"a,b\n1,2\n")) as urlopen:
        success, payload, _ = client.download_export("charges by contract-abc123.csv")

    assert success is True
    assert payload == b"a,b\n1,2\n"
    request = urlopen.call_args.args[0]
    assert request.full_url.endswith("/chat/exports/charges%20by%20contract-abc123.csv")
    assert request.headers["Authorization"] == "Bearer jwt-123"


def test_clearing_history_sends_delete_to_the_server() -> None:
    client = APIClient("http://localhost:8000")
    with patch("urllib.request.urlopen", return_value=_response(b"{}")) as urlopen:
        success, _ = client.clear_chat_history("remote-1")

    assert success is True
    request = urlopen.call_args.args[0]
    assert request.get_method() == "DELETE"
    assert request.full_url.endswith("/chat/remote-1/history")


def test_the_agent_answers_first_when_the_server_knows_the_project(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        with patch.object(window, "_send_remote_prompt") as remote, \
             patch.object(window, "_send_ollama_prompt") as ollama:
            window.assistant_prompt.setPlainText("Which model fits this data?")
            window._send_prompt(window.assistant_prompt)

        remote.assert_called_once_with("Which model fits this data?")
        ollama.assert_not_called()
    finally:
        window.close()


def test_the_local_assistant_answers_when_the_server_is_offline(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=False, mapped=True)
    try:
        with patch.object(window, "_send_remote_prompt") as remote, \
             patch.object(window, "_send_ollama_prompt") as ollama:
            window.assistant_prompt.setPlainText("What should I check in my dataset first?")
            window._send_prompt(window.assistant_prompt)

        remote.assert_not_called()
        ollama.assert_called_once()
    finally:
        window.close()


def test_a_project_the_server_has_never_seen_is_not_sent_to_the_agent(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=False)
    try:
        assert window._agent_available() is False
        with patch.object(window, "_send_remote_prompt") as remote, \
             patch.object(window, "_send_ollama_prompt") as ollama:
            window.assistant_prompt.setPlainText("Summarise my data")
            window._send_prompt(window.assistant_prompt)
        remote.assert_not_called()
        ollama.assert_called_once()
    finally:
        window.close()


def test_the_worker_hands_over_the_whole_agent_payload() -> None:
    payload = {
        "message": "Here is the breakdown.",
        "grounded": True,
        "citations": ["Dataset dossier: Data quality"],
        "attachment": {"filename": "out.csv", "format": "csv", "row_count": 12,
                       "download_url": "/api/v1/chat/exports/out.csv"},
    }
    client = MagicMock()
    client.stream_chat.return_value = (True, payload, "ok")
    worker = RemoteChatWorker(client, "remote-1", "export this", "ds-9")
    received: list[dict] = []
    worker.chat_received.connect(received.append)
    worker.run()

    assert received == [payload]
    args, kwargs = client.stream_chat.call_args
    assert args == ("remote-1", "export this", "ds-9")
    assert callable(kwargs["on_event"])


def test_the_worker_turns_stream_events_into_signals() -> None:
    client = MagicMock()

    def fake_stream(project_id, message, dataset_id, on_event):
        on_event({"type": "status", "label": "Writing the answer"})
        on_event({"type": "token", "text": "Five rows."})
        return True, {"message": "Five rows."}, "ok"

    client.stream_chat.side_effect = fake_stream
    worker = RemoteChatWorker(client, "remote-1", "how many rows")
    statuses: list[str] = []
    tokens: list[str] = []
    worker.chat_status.connect(statuses.append)
    worker.chat_token.connect(tokens.append)
    worker.run()

    assert statuses == ["Writing the answer"]
    assert tokens == ["Five rows."]


def test_the_answer_fills_a_bubble_while_it_arrives(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        window.chat_view.begin_stream()
        window._on_remote_chat_status("Running tools on your data")
        window._on_remote_chat_token("Five rows. ")
        window._on_remote_chat_token("Five columns.")
        app.processEvents()

        transcript = window.chat_view.toPlainText()
        assert "Five rows. Five columns." in transcript
        labels = [w.text() for w in window.chat_view.findChildren(QLabel)]
        assert "Running tools on your data" in labels
        # Nothing is recorded until the verified reply replaces the draft.
        assert window.chat_view.message_count() == 0
    finally:
        window.close()


def test_the_verified_reply_replaces_the_partial_bubble(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        window.chat_view.begin_stream()
        window._on_remote_chat_token("An answer that was cut short")
        window._on_remote_chat_success({"message": "The verified answer.", "grounded": True})
        app.processEvents()

        transcript = window.chat_view.toPlainText()
        assert "The verified answer." in transcript
        assert "An answer that was cut short" not in transcript
        assert window.chat_view.message_count() == 1
    finally:
        window.close()


def test_a_failed_turn_leaves_no_half_written_bubble(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        window.chat_view.begin_stream()
        window._on_remote_chat_token("Half an answer")
        window._on_remote_chat_error("The server closed the connection.")
        app.processEvents()

        assert "Half an answer" not in window.chat_view.toPlainText()
        assert window.chat_view.message_count() == 1
    finally:
        window.close()


def test_an_agent_reply_shows_its_chart_values_and_download(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        window._on_remote_chat_success({
            "message": "Monthly charges by contract.",
            "grounded": True,
            "citations": ["Dataset dossier: Overview"],
            "chart": {
                "spec": {"title": "Charges by contract", "aggregate": "sum",
                         "x": {"name": "Contract"}, "y": {"name": "TotalCharges"}},
                "points": [{"label": "Month-to-month", "y": 1250.5},
                           {"label": "Two year", "y": 900.0}],
            },
            "attachment": {"filename": "charges.csv", "format": "csv", "row_count": 2,
                           "download_url": "/api/v1/chat/exports/charges.csv"},
        })
        app.processEvents()

        texts = [w.text() for w in window.chat_view.findChildren(QLabel)]
        assert "Charges by contract" in texts
        assert "sum of TotalCharges by Contract" in texts
        assert "Month-to-month" in texts
        assert "1,250.50" in texts
        assert "900" in texts
        buttons = [b.text() for b in window.chat_view.findChildren(QPushButton)]
        assert "Download CSV — 2 rows" in buttons
    finally:
        window.close()


def test_an_agent_answer_keeps_its_comparisons_and_code(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        answer = "The difference is significant (p < 0.05). Filter with df[df['age'] > 30]."
        window._on_remote_chat_success({"message": answer, "grounded": True})
        app.processEvents()

        assert answer in window.chat_view.toPlainText()
    finally:
        window.close()


def test_the_download_button_asks_where_to_save_and_writes_the_file(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    destination = tmp_path / "saved.csv"
    try:
        window.api_client.download_export = MagicMock(return_value=(True, b"a,b\n1,2\n", "ok"))
        with patch("app.main_window.QFileDialog.getSaveFileName",
                   return_value=(str(destination), "")) as dialog:
            window._on_export_requested({"filename": "charges.csv", "format": "csv", "row_count": 1})
            window._export_thread.wait(5000)
            app.processEvents()

        dialog.assert_called_once()
        assert destination.read_bytes() == b"a,b\n1,2\n"
        window.api_client.download_export.assert_called_once_with("charges.csv")
    finally:
        window.close()


def test_a_failed_download_says_why_without_a_traceback(tmp_path: Path) -> None:
    worker = ExportDownloadWorker(MagicMock(), "gone.csv", str(tmp_path / "gone.csv"))
    worker.api_client.download_export.return_value = (
        False, b"", "That file is no longer available. Ask for the export again."
    )
    failures: list[str] = []
    worker.failed.connect(failures.append)
    worker.run()

    assert failures == ["That file is no longer available. Ask for the export again."]
    assert not (tmp_path / "gone.csv").exists()


def test_clearing_the_chat_also_clears_the_servers_memory(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=True, mapped=True)
    try:
        window.api_client.clear_chat_history = MagicMock(return_value=(True, "cleared"))
        window.clear_chat()
        window._clear_thread.wait(5000)
        app.processEvents()

        window.api_client.clear_chat_history.assert_called_once_with("remote-1")
        assert window.chat_view.message_count() == 0
    finally:
        window.close()


def test_clearing_an_offline_chat_does_not_call_the_server(tmp_path: Path) -> None:
    app, window = _window(tmp_path, connected=False, mapped=True)
    try:
        window.api_client.clear_chat_history = MagicMock()
        window.clear_chat()
        window.api_client.clear_chat_history.assert_not_called()
    finally:
        window.close()