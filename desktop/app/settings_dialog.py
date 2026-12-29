"""Settings dialog for the native DataMentor desktop application."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from PyQt6.QtCore import QObject, QThread, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.api_client import APIClient
from app.services.settings_store import AppSettings
from app.theme.dark_theme import DarkTheme


_TEST_JOBS: set[tuple[QThread, QObject]] = set()


class _ConnectionTestWorker(QObject):
    checked = pyqtSignal(bool, dict, str)

    def __init__(self, client: APIClient) -> None:
        super().__init__()
        self.client = client

    @pyqtSlot()
    def run(self) -> None:
        try:
            healthy, data, message = self.client.check_health()
            self.checked.emit(healthy, data, message)
        except Exception as exc:  # worker boundary
            self.checked.emit(False, {}, str(exc))


class SettingsDialog(QDialog):
    """Basic application settings with persisted appearance and server options."""

    settings_saved = pyqtSignal(object)

    def __init__(
        self,
        settings: AppSettings,
        data_directory: str | Path,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings · DataMentor AI")
        self.setModal(True)
        self.setMinimumSize(560, 560)
        self.setObjectName("settingsDialog")
        self._settings = settings.normalized()
        self._accent_color = self._settings.accent_color
        self._data_directory = Path(data_directory)
        self._test_thread: Optional[QThread] = None
        self._test_worker: Optional[_ConnectionTestWorker] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 18)
        layout.setSpacing(14)

        heading = QLabel("Settings")
        heading.setObjectName("heroTitle")
        layout.addWidget(heading)
        subtitle = QLabel("Tune the workspace without leaving your analysis flow.")
        subtitle.setObjectName("mutedLabel")
        layout.addWidget(subtitle)

        tabs = QTabWidget()
        tabs.setObjectName("settingsTabs")
        tabs.addTab(self._appearance_tab(), "Appearance")
        tabs.addTab(self._workspace_tab(), "Workspace")
        tabs.addTab(self._server_tab(), "Server")
        layout.addWidget(tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Save settings")
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primaryButton")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        button_row = QHBoxLayout()
        reset_button = QPushButton("Restore defaults")
        reset_button.setObjectName("ghostButton")
        reset_button.clicked.connect(self._restore_defaults)
        button_row.addWidget(reset_button)
        button_row.addStretch()
        button_row.addWidget(buttons)
        layout.addLayout(button_row)

    def _appearance_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        theme_group = QGroupBox("Theme")
        theme_layout = QVBoxLayout(theme_group)
        self.dark_radio = QRadioButton("Dark mode")
        self.light_radio = QRadioButton("Light mode")
        self.system_radio = QRadioButton("Use system theme")
        self.dark_radio.setObjectName("darkThemeRadio")
        self.light_radio.setObjectName("lightThemeRadio")
        self.system_radio.setObjectName("systemThemeRadio")
        for button in (self.dark_radio, self.light_radio, self.system_radio):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            theme_layout.addWidget(button)
        theme_layout.addStretch()
        layout.addWidget(theme_group)

        preferences = QGroupBox("Interface")
        preferences_form = QFormLayout(preferences)
        self.font_size = QSpinBox()
        self.font_size.setRange(10, 18)
        self.font_size.setSuffix(" px")
        self.font_size.setToolTip("Base interface text size")
        preferences_form.addRow("Text size", self.font_size)
        self.accent_button = QPushButton("Choose accent color")
        self.accent_button.clicked.connect(self._choose_accent)
        self._update_accent_button()
        preferences_form.addRow("Accent color", self.accent_button)
        self.compact_mode = QCheckBox("Use compact spacing")
        preferences_form.addRow("", self.compact_mode)
        layout.addWidget(preferences)
        layout.addStretch()
        self._select_theme(self._settings.theme)
        self.font_size.setValue(self._settings.font_size)
        self.compact_mode.setChecked(self._settings.compact_mode)
        return page

    def _workspace_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        behavior = QGroupBox("Workspace behavior")
        form = QFormLayout(behavior)
        self.confirm_delete = QCheckBox("Ask before deleting a project")
        self.show_recent_projects = QCheckBox("Show recent projects on the welcome page")
        self.open_data_folder = QCheckBox("Open the data folder when the app starts")
        form.addRow("", self.confirm_delete)
        form.addRow("", self.show_recent_projects)
        form.addRow("", self.open_data_folder)
        layout.addWidget(behavior)

        data_group = QGroupBox("Local data")
        data_layout = QVBoxLayout(data_group)
        path_label = QLabel(str(self._data_directory))
        path_label.setObjectName("hintLabel")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        data_layout.addWidget(path_label)
        note = QLabel("Projects and preferences are stored locally on this device.")
        note.setObjectName("hintLabel")
        note.setWordWrap(True)
        data_layout.addWidget(note)
        layout.addWidget(data_group)
        layout.addStretch()

        self.confirm_delete.setChecked(self._settings.confirm_delete)
        self.show_recent_projects.setChecked(self._settings.show_recent_projects)
        self.open_data_folder.setChecked(self._settings.open_data_folder_on_start)
        return page

    def _server_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        server_group = QGroupBox("Optional backend connection")
        form = QFormLayout(server_group)
        self.server_url = QLineEdit(self._settings.server_url)
        self.server_url.setPlaceholderText("http://127.0.0.1:8000")
        form.addRow("Server URL", self.server_url)
        self.server_timeout = QDoubleSpinBox()
        self.server_timeout.setRange(1.0, 60.0)
        self.server_timeout.setSingleStep(0.5)
        self.server_timeout.setSuffix(" s")
        form.addRow("Request timeout", self.server_timeout)
        self.auto_connect = QCheckBox("Check the server when the app starts")
        form.addRow("", self.auto_connect)
        layout.addWidget(server_group)

        status_row = QHBoxLayout()
        self.test_button = QPushButton("Test connection")
        self.test_button.clicked.connect(self._test_connection)
        status_row.addWidget(self.test_button)
        self.connection_status = QLabel("Not tested")
        self.connection_status.setObjectName("hintLabel")
        self.connection_status.setWordWrap(True)
        status_row.addWidget(self.connection_status, 1)
        layout.addLayout(status_row)

        note = QLabel(
            "Local-first mode remains fully usable when the server is offline. "
            "Use File → Server connectivity to sign in to the optional backend."
        )
        note.setObjectName("hintLabel")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        self.server_timeout.setValue(self._settings.server_timeout)
        self.auto_connect.setChecked(self._settings.auto_connect_server)
        return page

    def _update_accent_button(self) -> None:
        self.accent_button.setText(f"● {self._accent_color.upper()}")
        self.accent_button.setStyleSheet(
            f"background: {self._accent_color}; color: #ffffff; "
            "border: 1px solid rgba(255, 255, 255, 0.25); border-radius: 6px; padding: 6px 14px; font-weight: 600;"
        )

    def _choose_accent(self) -> None:
        color = QColorDialog.getColor(QColor(self._accent_color), self, "Choose accent color")
        if color.isValid():
            self._accent_color = color.name()
            self._update_accent_button()

    def _select_theme(self, mode: str) -> None:
        buttons = {
            "dark": self.dark_radio,
            "light": self.light_radio,
            "system": self.system_radio,
        }
        selected = buttons.get(mode, self.system_radio)
        selected.setChecked(True)

    def _selected_theme(self) -> str:
        if self.dark_radio.isChecked():
            return "dark"
        if self.light_radio.isChecked():
            return "light"
        return "system"

    def _restore_defaults(self) -> None:
        defaults = AppSettings()
        self._select_theme(defaults.theme)
        self.font_size.setValue(defaults.font_size)
        self._accent_color = defaults.accent_color
        self._update_accent_button()
        self.compact_mode.setChecked(defaults.compact_mode)
        self.confirm_delete.setChecked(defaults.confirm_delete)
        self.show_recent_projects.setChecked(defaults.show_recent_projects)
        self.open_data_folder.setChecked(defaults.open_data_folder_on_start)
        self.server_url.setText(defaults.server_url)
        self.server_timeout.setValue(defaults.server_timeout)
        self.auto_connect.setChecked(defaults.auto_connect_server)
        self.connection_status.setText("Defaults restored; save to apply")

    def _test_connection(self) -> None:
        if self._test_thread is not None and self._test_thread.isRunning():
            return
        url = self.server_url.text().strip().rstrip("/")
        if not url:
            self.connection_status.setText("Enter a server URL first")
            return
        self.test_button.setEnabled(False)
        self.connection_status.setText("Checking…")
        client = APIClient(
            base_url=url,
            timeout=min(5.0, float(self.server_timeout.value())),
        )
        thread = QThread(self)
        worker = _ConnectionTestWorker(client)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.checked.connect(self._connection_result)
        worker.checked.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_test_thread)
        self._test_thread = thread
        self._test_worker = worker
        thread.start()

    def _connection_result(self, healthy: bool, data: dict[str, Any], message: str) -> None:
        self.test_button.setEnabled(True)
        if healthy:
            version = data.get("version", "unknown")
            self.connection_status.setText(f"Connected · server v{version}")
            self.connection_status.setStyleSheet(f"color: {DarkTheme.SUCCESS};")
        else:
            self.connection_status.setText(f"Unreachable · {message}")
            self.connection_status.setStyleSheet(f"color: {DarkTheme.DANGER};")

    def _clear_test_thread(self) -> None:
        self._test_thread = None
        self._test_worker = None

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt API
        if self._test_thread is not None and self._test_thread.isRunning():
            thread = self._test_thread
            worker = self._test_worker
            thread.quit()
            if not thread.wait(600) and worker is not None:
                thread.setParent(None)
                _TEST_JOBS.add((thread, worker))
                thread.finished.connect(
                    lambda: _TEST_JOBS.discard((thread, worker))
                )
        super().closeEvent(event)

    def _save(self) -> None:
        settings = AppSettings(
            theme=self._selected_theme(),
            accent_color=self._accent_color,
            font_size=self.font_size.value(),
            auto_connect_server=self.auto_connect.isChecked(),
            server_url=self.server_url.text().strip(),
            server_timeout=self.server_timeout.value(),
            confirm_delete=self.confirm_delete.isChecked(),
            show_recent_projects=self.show_recent_projects.isChecked(),
            compact_mode=self.compact_mode.isChecked(),
            open_data_folder_on_start=self.open_data_folder.isChecked(),
        ).normalized()
        self._settings = settings
        self.settings_saved.emit(settings)
        self.accept()


__all__ = ["SettingsDialog"]
