from __future__ import annotations

import time
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from app.config import DesktopConfig
from app.main_window import MainWindow
from app.services.settings_store import AppSettings


def test_main_window_renders_without_backend(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = DesktopConfig(data_directory=tmp_path, smoke_test=True)
    window = MainWindow(config)
    window.show()
    app.processEvents()

    assert window.centralWidget() is not None
    assert window.assistant_prompt.isEnabled()
    assert window.statusBar() is not None
    assert window.store.path == tmp_path / "workspace.json"

    project = window.store.create_project("Smoke project", "UI test")
    window._load_projects(select_id=project["id"])
    window.center_stack.setCurrentWidget(window.project_page)
    window._render_project(project["id"])
    assert window.project_title.text() == "Smoke project"

    window.assistant_prompt.setPlainText("What should I check first?")
    window._send_prompt(window.assistant_prompt)
    transcript = window.chat_view.toPlainText().lower()
    assert "you asked" in transcript and "profile" in transcript

    window.close()
    app.processEvents()


def test_settings_apply_theme_and_server_preferences(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(DesktopConfig(data_directory=tmp_path, smoke_test=True))
    window._apply_settings(
        AppSettings(
            theme="light",
            accent_color="#00aa88",
            auto_connect_server=False,
            server_url="http://example.test:9000",
        )
    )
    app.processEvents()
    assert window.settings.theme == "light"
    assert window.api_client.base_url == "http://example.test:9000"
    assert "#f5f6f8" in window.styleSheet()
    assert window.server_status_button.text().endswith("Local mode")
    window.close()
    app.processEvents()


def test_dataset_profiling_runs_on_worker_thread(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(DesktopConfig(data_directory=tmp_path, smoke_test=True))

    project = window.store.create_project("Worker project")
    window._load_projects(select_id=project["id"])
    window.current_project_id = project["id"]
    dataset_path = tmp_path / "worker.csv"
    dataset_path.write_text("a,b\n1,2\n", encoding="utf-8")

    window._start_profiling(str(dataset_path))
    thread = window._profile_thread
    worker = window._profile_worker
    assert thread is not None
    assert worker is not None
    assert worker.thread() is thread

    deadline = time.monotonic() + 5
    while window._profile_thread is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert window._profile_thread is None
    assert window._selected_project()["dataset"]["row_count"] == 1
    window.close()
    app.processEvents()


def test_fullscreen_toggle(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = DesktopConfig(data_directory=tmp_path, smoke_test=True, start_fullscreen=True)
    window = MainWindow(config)
    window.show()
    app.processEvents()

    assert not window.isFullScreen()
    window.toggle_fullscreen()
    assert window.isFullScreen()
    window.toggle_fullscreen()
    assert not window.isFullScreen()
    window.close()
    app.processEvents()
