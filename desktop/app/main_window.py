"""Main window for the standalone DataMentor AI desktop application.

The window is a native PyQt6 application, not an embedded web page.  It is
local-first by design: the shell, project navigation, dataset preview, and
assistant all work without a browser or a running backend.  A backend bridge
can be added later without changing the UI contract.
"""

from __future__ import annotations

import html
import json
import logging
import re
import threading
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

from typing import Any, Optional

from PyQt6 import sip
from PyQt6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QThread,
    QTimeLine,
    QTimer,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import QAction, QActionGroup, QColor, QFontMetrics, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.config import DesktopConfig
from app.services.api_client import APIClient
from app.services.settings_store import AppSettings, SettingsError, SettingsStore
from app.services.workspace_store import (
    DatasetProfileError,
    WorkspaceError,
    WorkspaceStore,
)
from app.settings_page import SettingsPage
from app.theme.dark_theme import DarkTheme
from app.theme.fonts import install_ui_font
from app.theme.icons import make_avatar_pixmap, make_icon, make_logo_icon, make_logo_pixmap
from app.theme.theme_manager import apply_theme
from app.ide_topbar import CommandRegistry, SingleLineTopBar
from app.auth.browser_auth import BrowserAuthService
from app.validation import EMAIL_HINT, is_valid_email
from app.services.companion_engine import DataAnalystCompanion
from app.components.gendata.gendata_view import GenDataView
from app.components.bi_studio.bi_studio_view import BIStudioView
from app.services.web_search import WebSearchService
from app.components.chat_view import ChatView

LOGGER = logging.getLogger(__name__)


def _html_to_plain(content: str) -> str:
    """Normalize legacy HTML assistant payloads into readable plain text."""
    if "<" not in content:
        return content
    text = re.sub(r"<br\s*/?>", "\n", content, flags=re.IGNORECASE)
    text = re.sub(r"</(p|div|li|tr|h[1-6])>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "• ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()



class PromptEdit(QPlainTextEdit):
    """Multi-line prompt input where Enter sends and Shift+Enter newlines."""

    send_requested = pyqtSignal()

    def keyPressEvent(self, event: Any) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.send_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class HoverLiftFrame(QFrame):
    """Outer card frame that animates shadow on hover for a lift effect."""

    def __init__(self, parent=None, shadow_blur_start=12, shadow_blur_end=24, offset_start=4, offset_end=8):
        super().__init__(parent)
        self.shadow_blur_start = shadow_blur_start
        self.shadow_blur_end = shadow_blur_end
        self.offset_start = offset_start
        self.offset_end = offset_end
        self._effect: Optional[QGraphicsDropShadowEffect] = None
        self._blur_anim: Optional[QPropertyAnimation] = None
        self._offset_anim: Optional[QPropertyAnimation] = None
        self._init_shadow()

    def _init_shadow(self) -> None:
        """Safely create or re-create the shadow effect."""
        try:
            curr = self.graphicsEffect()
            if curr is not None and not sip.isdeleted(curr):
                if isinstance(curr, QGraphicsDropShadowEffect):
                    self._effect = curr
                    return
            self._effect = QGraphicsDropShadowEffect(self)
            self._effect.setBlurRadius(self.shadow_blur_start)
            self._effect.setColor(QColor(0, 0, 0, 25))
            self._effect.setOffset(0, self.offset_start)
            self.setGraphicsEffect(self._effect)
        except Exception:
            self._effect = None

    def _ensure_active_effect(self) -> Optional[QGraphicsDropShadowEffect]:
        """Verify that the effect is valid and not deleted in C++."""
        try:
            if self._effect is None or sip.isdeleted(self._effect):
                self._init_shadow()
            else:
                curr = self.graphicsEffect()
                if curr is None or sip.isdeleted(curr) or curr is not self._effect:
                    self._init_shadow()
            return self._effect if (self._effect is not None and not sip.isdeleted(self._effect)) else None
        except Exception:
            return None

    def enterEvent(self, event):
        super().enterEvent(event)
        self._animate(self.shadow_blur_end, self.offset_end)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._animate(self.shadow_blur_start, self.offset_start)

    def _animate(self, target_blur: int, target_offset: int) -> None:
        window = self.window()
        is_smoke = getattr(getattr(window, "config", None), "smoke_test", False)
        effect = self._ensure_active_effect()
        if effect is None or sip.isdeleted(effect):
            return

        if is_smoke:
            try:
                effect.setBlurRadius(target_blur)
                effect.setOffset(0, target_offset)
            except (RuntimeError, Exception):
                pass
            return

        try:
            if self._blur_anim is not None:
                self._blur_anim.stop()
            if self._offset_anim is not None:
                self._offset_anim.stop()

            self._blur_anim = QPropertyAnimation(effect, b"blurRadius", self)
            self._blur_anim.setDuration(180)
            self._blur_anim.setEndValue(target_blur)
            self._blur_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

            self._offset_anim = QPropertyAnimation(effect, b"yOffset", self)
            self._offset_anim.setDuration(180)
            self._offset_anim.setEndValue(target_offset)
            self._offset_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

            self._blur_anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
            self._offset_anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        except (RuntimeError, Exception):
            pass


class AnimatedStackedWidget(QStackedWidget):
    """Stacked widget with silky smooth fade transitions between views."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._pos_anim: Optional[QPropertyAnimation] = None

    def setCurrentWidget(self, widget: QWidget) -> None:
        current = self.currentWidget()
        if current is widget or current is None:
            super().setCurrentWidget(widget)
            return

        window = self.window()
        is_smoke = getattr(getattr(window, "config", None), "smoke_test", False)
        if is_smoke or not self.isVisible() or bool(widget.property("skipFade")):
            super().setCurrentWidget(widget)
            return

        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        super().setCurrentWidget(widget)
        
        geom = widget.geometry()

        self._fade_anim = QPropertyAnimation(effect, b"opacity", self)
        self._fade_anim.setDuration(240)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        self._pos_anim = QPropertyAnimation(widget, b"pos", self)
        self._pos_anim.setDuration(240)
        self._pos_anim.setStartValue(QPoint(geom.x(), geom.y() + 12))
        self._pos_anim.setEndValue(QPoint(geom.x(), geom.y()))
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _on_finished():
            widget.setGraphicsEffect(None)
            self._fade_anim = None
            self._pos_anim = None

        self._fade_anim.finished.connect(_on_finished)
        self._fade_anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._pos_anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


class ProfileWorker(QObject):
    """Run file profiling away from the GUI thread."""

    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(
        self,
        path: str,
        max_size_mb: int = 100,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.path = path
        self.max_size_mb = max_size_mb
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        self._cancelled.set()

    @pyqtSlot()
    def run(self) -> None:
        try:
            result = WorkspaceStore.profile_file(
                self.path,
                self._cancelled.is_set,
                self.max_size_mb,
            )
            if self._cancelled.is_set():
                return
            self.finished.emit(result)
        except (DatasetProfileError, OSError, ValueError) as exc:
            if self._cancelled.is_set():
                return
            self.failed.emit(str(exc))
        except Exception as exc:  # defensive boundary for worker threads
            LOGGER.exception("Unexpected dataset profiling error")
            self.failed.emit(f"Could not profile the file: {exc}")


# A profiling thread can outlive a closing window when a third-party Excel
# reader is inside a blocking call.  Keep such a job alive instead of
# destroying a parented QThread while it is still running.
_BACKGROUND_JOBS: set[tuple[QThread, QObject]] = set()


def _retain_background_job(thread: QThread, worker: QObject) -> None:
    thread.setParent(None)
    _BACKGROUND_JOBS.add((thread, worker))
    thread.finished.connect(
        lambda: _BACKGROUND_JOBS.discard((thread, worker))
    )


class CreateProjectDialog(QDialog):
    """Small native dialog used to create a project."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New project · DataMentor AI")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.setObjectName("projectDialog")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Create a project")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        subtitle = QLabel("Give your analysis a clear home. You can add a dataset next.")
        subtitle.setObjectName("mutedLabel")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(9)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Customer churn analysis")
        self.name_input.setMaxLength(120)
        self.name_input.returnPressed.connect(self._accept_if_valid)
        form.addRow("Project name", self.name_input)

        self.description_input = QPlainTextEdit()
        self.description_input.setPlaceholderText("What question are you trying to answer?")
        self.description_input.setFixedHeight(86)
        form.addRow("Description", self.description_input)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Create project")
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primaryButton")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept_if_valid(self) -> None:
        if not self.name_input.text().strip():
            self.name_input.setFocus()
            return
        self.accept()

    def values(self) -> tuple[str, str]:
        return self.name_input.text().strip(), self.description_input.toPlainText().strip()


class ServerSettingsDialog(QDialog):
    """Native dialog for configuring backend server connectivity."""

    def __init__(self, api_client: APIClient, current_url: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.api_client = api_client
        self._test_thread: Optional[QThread] = None
        self._test_worker: Optional[QObject] = None
        self.setWindowTitle("Server connectivity · DataMentor AI")
        self.setModal(True)
        self.setMinimumWidth(440)
        self.setObjectName("serverDialog")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Server connectivity")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        subtitle = QLabel(
            "Connect the desktop client to a DataMentor backend to run server analysis,"
            "use the assistant with your project data, and keep projects in sync."
        )
        subtitle.setObjectName("mutedLabel")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(10)
        self.url_input = QLineEdit()
        self.url_input.setText(current_url)
        self.url_input.setPlaceholderText("http://127.0.0.1:8000")
        form.addRow("Backend URL", self.url_input)
        self.full_name_input = QLineEdit()
        self.full_name_input.setPlaceholderText("Your name for a new server account")
        form.addRow("Full name", self.full_name_input)
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Optional server account email")
        form.addRow("Server email", self.email_input)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Optional server password")
        form.addRow("Server password", self.password_input)
        layout.addLayout(form)

        self.status_box = QLabel("Status: Click 'Test connection' to probe server.")
        self.status_box.setObjectName("hintLabel")
        self.status_box.setWordWrap(True)
        layout.addWidget(self.status_box)

        action_row = QHBoxLayout()
        self.test_button = QPushButton("Test connection")
        self.test_button.clicked.connect(self._test_connection)
        action_row.addWidget(self.test_button)
        self.login_button = QPushButton("Sign in to server")
        self.login_button.clicked.connect(self._login_to_server)
        action_row.addWidget(self.login_button)
        self.register_button = QPushButton("Create server account")
        self.register_button.clicked.connect(self._register_server)
        action_row.addWidget(self.register_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Apply")
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primaryButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _register_server(self) -> None:
        email = self.email_input.text().strip()
        password = self.password_input.text()
        full_name = self.full_name_input.text().strip()
        if not email or not password or not full_name:
            self.status_box.setText("Full name, email, and password are required")
            return
        if not is_valid_email(email):
            self.status_box.setText(EMAIL_HINT)
            self.email_input.setFocus()
            return
        if self._test_thread is not None and self._test_thread.isRunning():
            return
        client = APIClient(base_url=self.url_input.text().strip(), timeout=3.0)
        self.register_button.setEnabled(False)
        self.status_box.setText("Creating server account…")
        thread = QThread(self)
        worker = ServerRegisterWorker(client, email, password, full_name)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.registered.connect(self._register_result)
        worker.registered.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_test_thread)
        self._test_thread = thread
        self._test_worker = worker
        thread.start()

    def _register_result(self, success: bool, token: str, message: str) -> None:
        self.register_button.setEnabled(True)
        if success and token:
            self.api_client.set_token(token)
            self.status_box.setText("Server account created and signed in")
            self.status_box.setStyleSheet(f"color: {DarkTheme.SUCCESS}; font-weight: 500;")
        else:
            self.status_box.setText(f"Registration failed: {message}")
            self.status_box.setStyleSheet(f"color: {DarkTheme.DANGER};")

    def _login_to_server(self) -> None:
        email = self.email_input.text().strip()
        password = self.password_input.text()
        if not email or not password:
            self.status_box.setText("Enter a server email and password first")
            return
        if not is_valid_email(email):
            self.status_box.setText(EMAIL_HINT)
            self.email_input.setFocus()
            return
        if self._test_thread is not None and self._test_thread.isRunning():
            return
        url = self.url_input.text().strip()
        self.login_button.setEnabled(False)
        self.status_box.setText("Signing in…")
        client = APIClient(base_url=url, timeout=3.0)
        thread = QThread(self)
        worker = ServerAuthWorker(client, email, password)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.authenticated.connect(self._auth_result)
        worker.authenticated.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_test_thread)
        self._test_thread = thread
        self._test_worker = worker
        thread.start()

    def _auth_result(self, success: bool, token: str, message: str) -> None:
        self.login_button.setEnabled(True)
        self.password_input.clear()
        if success and token:
            self.api_client.set_token(token)
            self.status_box.setText("Signed in · server actions enabled")
            self.status_box.setStyleSheet(f"color: {DarkTheme.SUCCESS}; font-weight: 500;")
        else:
            self.status_box.setText(f"Sign-in failed: {message}")
            self.status_box.setStyleSheet(f"color: {DarkTheme.DANGER};")

    def _test_connection(self) -> None:
        if self._test_thread is not None and self._test_thread.isRunning():
            return
        url = self.url_input.text().strip()
        self.status_box.setText("Checking server…")
        self.test_button.setEnabled(False)
        client = APIClient(base_url=url, timeout=3.0)
        thread = QThread(self)
        worker = ServerHealthWorker(client)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.health_checked.connect(self._connection_result)
        worker.health_checked.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_test_thread)
        self._test_thread = thread
        self._test_worker = worker
        thread.start()

    def _connection_result(self, healthy: bool, data: dict, msg: str) -> None:
        self.test_button.setEnabled(True)
        if healthy:
            version = data.get("version", "1.0.0")
            self.status_box.setText(f"Connected: Server online (v{version})")
            self.status_box.setStyleSheet(f"color: {DarkTheme.SUCCESS}; font-weight: 500;")
        else:
            self.status_box.setText(f"Unreachable: {msg}")
            self.status_box.setStyleSheet(f"color: {DarkTheme.DANGER};")

    def _clear_test_thread(self) -> None:
        self._test_thread = None
        self._test_worker = None
        if hasattr(self, "test_button"):
            self.test_button.setEnabled(True)
        if hasattr(self, "login_button"):
            self.login_button.setEnabled(True)

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt API
        if self._test_thread is not None and self._test_thread.isRunning():
            thread = self._test_thread
            worker = self._test_worker
            thread.quit()
            if not thread.wait(600) and worker is not None:
                _retain_background_job(thread, worker)
        super().closeEvent(event)

    def server_url(self) -> str:
        return self.url_input.text().strip()


class ServerAuthWorker(QObject):
    """Authenticate against the optional FastAPI server without blocking Qt."""

    authenticated = pyqtSignal(bool, str, str)

    def __init__(self, client: APIClient, email: str, password: str) -> None:
        super().__init__()
        self.client = client
        self.email = email
        self.password = password

    @pyqtSlot()
    def run(self) -> None:
        try:
            success, token, message = self.client.login(self.email, self.password)
            self.authenticated.emit(success, token or "", message)
        except Exception as exc:
            self.authenticated.emit(False, "", str(exc))


class ServerRegisterWorker(QObject):
    """Create an optional backend account without blocking Qt."""

    registered = pyqtSignal(bool, str, str)

    def __init__(self, client: APIClient, email: str, password: str, full_name: str) -> None:
        super().__init__()
        self.client = client
        self.email = email
        self.password = password
        self.full_name = full_name

    @pyqtSlot()
    def run(self) -> None:
        try:
            success, message = self.client.register(self.email, self.password, self.full_name)
            self.registered.emit(success, self.client.token or "", message)
        except Exception as exc:
            self.registered.emit(False, "", str(exc))


class ServerHealthWorker(QObject):
    """Background worker to probe backend health without blocking the GUI."""

    health_checked = pyqtSignal(bool, dict, str)

    def __init__(self, api_client: APIClient, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.api_client = api_client

    @pyqtSlot()
    def run(self) -> None:
        try:
            healthy, data, msg = self.api_client.check_health()
            self.health_checked.emit(healthy, data, msg)
        except Exception as exc:
            self.health_checked.emit(False, {}, str(exc))


class RemoteChatWorker(QObject):
    """One turn of the shared backend agent, off the UI thread."""

    chat_received = pyqtSignal(dict)
    chat_failed = pyqtSignal(str)
    chat_status = pyqtSignal(str)
    chat_token = pyqtSignal(str)

    def __init__(
        self,
        api_client: APIClient,
        project_id: str,
        message: str,
        dataset_id: Optional[str] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.api_client = api_client
        self.project_id = project_id
        self.message = message
        self.dataset_id = dataset_id

    def _on_event(self, event: dict) -> None:
        kind = event.get("type")
        if kind == "status":
            self.chat_status.emit(str(event.get("label", "")))
        elif kind == "token":
            self.chat_token.emit(str(event.get("text", "")))

    @pyqtSlot()
    def run(self) -> None:
        try:
            success, data, msg = self.api_client.stream_chat(
                self.project_id, self.message, self.dataset_id, on_event=self._on_event
            )
            if success:
                self.chat_received.emit(data)
            else:
                self.chat_failed.emit(msg)
        except Exception as exc:
            self.chat_failed.emit(str(exc))


class ExportDownloadWorker(QObject):
    """Fetches a file the agent generated and writes it where the reader chose."""

    saved = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(
        self,
        api_client: APIClient,
        filename: str,
        destination: str,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.api_client = api_client
        self.filename = filename
        self.destination = destination

    @pyqtSlot()
    def run(self) -> None:
        try:
            success, payload, message = self.api_client.download_export(self.filename)
            if not success:
                self.failed.emit(message)
                return
            Path(self.destination).write_bytes(payload)
            self.saved.emit(self.destination)
        except OSError as exc:
            self.failed.emit(f"The file could not be saved: {exc.strerror or exc}")
        except Exception as exc:
            self.failed.emit(str(exc))


class ClearHistoryWorker(QObject):
    """Clears the server-side conversation without blocking the UI."""

    cleared = pyqtSignal(bool, str)

    def __init__(self, api_client: APIClient, project_id: str, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.api_client = api_client
        self.project_id = project_id

    @pyqtSlot()
    def run(self) -> None:
        try:
            self.cleared.emit(*self.api_client.clear_chat_history(self.project_id))
        except Exception as exc:
            self.cleared.emit(False, str(exc))


class WebSearchWorker(QObject):
    """Retrieves live web context for a question off the UI thread."""

    search_finished = pyqtSignal(object)

    def __init__(self, query: str, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.query = query

    @pyqtSlot()
    def run(self) -> None:
        try:
            result = WebSearchService.resolve_domain_or_search(self.query)
        except Exception as exc:
            LOGGER.debug("Live web search failed: %s", exc)
            result = None
        if result and result.get("source") == "general_knowledge":
            result = None
        self.search_finished.emit(result)


class SessionValidationWorker(QObject):
    """Checks a persisted online session token against the backend /auth/me."""

    validated = pyqtSignal(bool, dict)

    def __init__(self, service: BrowserAuthService, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.service = service

    @pyqtSlot()
    def run(self) -> None:
        user = self.service.validate_token(self.service.current_token)
        self.validated.emit(bool(user), user or {})


_LOCAL_METRIC_RE = re.compile(
    r"\b(?:balanced[\s-]+accuracy|accuracy|f1(?:[\s-]?score)?|f[\s-]?score|"
    r"pr[\s-]?auc|roc[\s-]?auc|auc|rmse|mae|mse|r[\s-]?squared|r2|r\^2|r²|"
    r"precision|recall|log[\s-]?loss|mape|smape)\b",
    re.IGNORECASE,
)
_LOCAL_SCORE_RE = re.compile(
    r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+\s*(?:%|percent)?|\d+\s*(?:%|percent)|\d{4,}",
    re.IGNORECASE,
)
_LOCAL_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_LOCAL_NO_MODEL_NOTE = "No model has been trained, so no performance figure exists."
_OLLAMA_SESSION: Any = None
_OLLAMA_SESSION_LOCK = threading.Lock()


def _get_ollama_session():
    global _OLLAMA_SESSION
    with _OLLAMA_SESSION_LOCK:
        if _OLLAMA_SESSION is None:
            import requests
            _OLLAMA_SESSION = requests.Session()
        return _OLLAMA_SESSION


def _verify_local_reply(text: str) -> tuple[str, int]:
    """Strip fabricated model performance scores from offline Ollama replies."""
    sentences = _LOCAL_SENTENCE_RE.split(text)
    kept = [
        s for s in sentences
        if not (_LOCAL_METRIC_RE.search(s) and _LOCAL_SCORE_RE.search(s))
    ]
    removed = len(sentences) - len(kept)
    if not removed:
        return text, 0
    cleaned = " ".join(part.strip() for part in kept if part.strip()).strip()
    if cleaned:
        return f"{cleaned}\n\n{_LOCAL_NO_MODEL_NOTE}", removed
    return _LOCAL_NO_MODEL_NOTE, removed


def _format_local_dataset_context(dataset: dict) -> str:
    """Build a compact, accurate summary from the local WorkspaceStore profile."""
    if not dataset:
        return ""
    filename = dataset.get("filename", "dataset")
    rows = dataset.get("row_count", 0)
    cols = dataset.get("column_count", 0)
    missing_pct = float(dataset.get("missing_percentage", 0.0) or 0.0)
    dup_rows = int(dataset.get("duplicate_rows", 0) or 0)
    dup_pct = float(dataset.get("duplicate_percentage", 0.0) or 0.0)
    columns = dataset.get("columns", []) or []

    lines = [
        "Verified local dataset profile (answer strictly from these facts):",
        f"- File: {filename} ({rows:,} rows x {cols} columns)",
        f"- Missing cells: {missing_pct:.2f}% | Duplicate rows: {dup_rows:,} ({dup_pct:.2f}%)",
    ]
    if columns:
        lines.append("- Columns:")
        for col in columns[:25]:
            name = col.get("name", "?")
            ctype = col.get("inferred_type", "unknown")
            mpct = float(col.get("missing_percentage", 0.0) or 0.0)
            ucnt = col.get("unique_count")
            parts = [f"{ctype}"]
            if ucnt is not None:
                parts.append(f"{ucnt} unique")
            if mpct > 0:
                parts.append(f"{mpct:.1f}% missing")
            if ctype == "numerical":
                min_v, max_v, mean_v, med_v = (
                    col.get("min"),
                    col.get("max"),
                    col.get("mean"),
                    col.get("median"),
                )
                if min_v is not None and max_v is not None:
                    stats = f"range {float(min_v):.4g}..{float(max_v):.4g}"
                    if mean_v is not None:
                        stats += f", mean {float(mean_v):.4g}"
                    if med_v is not None:
                        stats += f", median {float(med_v):.4g}"
                    parts.append(stats)
            elif col.get("top_categories"):
                cats = ", ".join(
                    f"{c.get('value')}={c.get('count')}"
                    for c in col["top_categories"][:5]
                )
                parts.append(f"top: {cats}")
            elif col.get("sample_values"):
                samples = ", ".join(str(s) for s in col["sample_values"][:3])
                parts.append(f"e.g. {samples}")
            lines.append(f"  - `{name}`: " + "; ".join(parts))
        if len(columns) > 25:
            lines.append(f"  - ...and {len(columns) - 25} more columns")
    return "\n".join(lines)


class OllamaChatWorker(QObject):

    """Background worker to stream Ollama LLM replies with grounding and verification."""

    chat_token = pyqtSignal(str)
    chat_received = pyqtSignal(str)
    chat_failed = pyqtSignal(str)

    def __init__(
        self,
        message: str,
        dataset_context: dict,
        web_context: Optional[dict] = None,
        model: str = "llama3.2",
        history: Optional[list[dict]] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.message = message
        self.dataset_context = dataset_context
        self.web_context = web_context
        self.model = model or "llama3.2"
        self.history = history or []

    @pyqtSlot()
    def run(self) -> None:
        try:
            system_prompt = (
                "You are DataMentor AI, an accurate, beginner-friendly data science decision-support mentor.\n"
                "Rules:\n"
                "- Give recommendations and explanations only. Never train models or report performance metrics "
                "(Accuracy, F1, AUC, RMSE, MAE, R²), because no model has been trained.\n"
                "- State ONLY numbers that appear in the verified profile or web context below. Never invent "
                "rows, columns, or statistics; say plainly when a value was not measured.\n"
                "- Lead with a direct one-sentence answer with key numbers in **bold**, followed by 2–3 concise bullets. "
                "Keep replies under 150 words unless the user asks for detail."
            )

            dataset_block = _format_local_dataset_context(self.dataset_context)
            if dataset_block:
                system_prompt += "\n\n" + dataset_block

            if self.web_context and self.web_context.get("summary"):
                entities = ", ".join(self.web_context.get("entities", [])[:8])
                system_prompt += (
                    "\n\nLive web context "
                    f"(source: {self.web_context.get('source', 'web')}):\n"
                    f"- Topic: {self.web_context.get('title', '')}\n"
                    f"- Facts: {self.web_context.get('summary', '')}\n"
                )
                if entities:
                    system_prompt += f"- Relevant entities: {entities}\n"
                system_prompt += "Use this context for factual details and mention it is grounded in live web search."

            messages = [{"role": "system", "content": system_prompt}]
            for prior in self.history[-6:]:
                role = prior.get("role")
                content = str(prior.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": content[:800]})
            messages.append({"role": "user", "content": self.message})

            ollama_url = "http://127.0.0.1:11434/api/chat"
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "keep_alive": "30m",
                "options": {
                    "temperature": 0.25,
                    "top_p": 0.9,
                    "top_k": 40,
                    "repeat_penalty": 1.1,
                    "num_ctx": 4096,
                    "num_predict": 768,
                },
            }

            session = _get_ollama_session()
            chunks: list[str] = []
            pending: list[str] = []
            pending_len = 0
            last_flush = time.monotonic()

            with session.post(ollama_url, json=payload, stream=True, timeout=(5.0, 60.0)) as resp:
                resp.raise_for_status()
                for raw_line in resp.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    data = json.loads(raw_line)
                    if data.get("error"):
                        self.chat_failed.emit(f"Ollama error: {data['error']}")
                        return
                    piece = (data.get("message") or {}).get("content", "")
                    if piece:
                        chunks.append(piece)
                        pending.append(piece)
                        pending_len += len(piece)
                        now = time.monotonic()
                        if pending_len >= 24 or "\n" in piece or (now - last_flush) >= 0.05:
                            self.chat_token.emit("".join(pending))
                            pending.clear()
                            pending_len = 0
                            last_flush = now
                    if data.get("done"):
                        break

            if pending:
                self.chat_token.emit("".join(pending))

            full_text = "".join(chunks)
            if full_text.strip():
                verified, _removed = _verify_local_reply(full_text)
                self.chat_received.emit(verified)
            else:
                self.chat_failed.emit("Ollama returned empty response")

        except (OSError, TimeoutError) as exc:
            self.chat_failed.emit(f"Ollama is unreachable: {exc}")
        except Exception as exc:
            self.chat_failed.emit(f"Ollama error: {str(exc)}")



class RemoteAnalysisWorker(QObject):

    """Upload a local dataset and queue the server decision pipeline."""

    submitted = pyqtSignal(bool, str, dict)
    failed = pyqtSignal(str)

    def __init__(self, api_client: APIClient, project: dict[str, Any], dataset_path: str) -> None:
        super().__init__()
        self.api_client = api_client
        self.project = dict(project)
        self.dataset_path = dataset_path

    @pyqtSlot()
    def run(self) -> None:
        try:
            remote_project_id = self.project.get("server_project_id")
            if not remote_project_id:
                created, remote_project, message = self.api_client.create_project(
                    self.project.get("name", "DataMentor project"),
                    self.project.get("description", ""),
                )
                if not created:
                    self.submitted.emit(False, message, {})
                    return
                remote_project_id = remote_project.get("id")
            if not remote_project_id:
                self.submitted.emit(False, "Server did not return a project id", {})
                return

            uploaded, dataset, upload_message = self.api_client.upload_dataset(
                str(remote_project_id), self.dataset_path
            )
            if not uploaded:
                self.submitted.emit(False, upload_message, {})
                return
            remote_dataset_id = dataset.get("id") or dataset.get("dataset_id")
            if not remote_dataset_id:
                self.submitted.emit(False, "Server did not return a dataset id", {})
                return

            triggered, analysis, analysis_message = self.api_client.trigger_decision_analysis(
                str(remote_project_id),
                str(remote_dataset_id),
                requirement=str(self.project.get("description", "")),
            )
            mapping = {
                "server_project_id": str(remote_project_id),
                "server_dataset_id": str(remote_dataset_id),
                "server_analysis_id": analysis.get("analysis_id") if triggered else None,
                "server_task_id": analysis.get("task_id") if triggered else None,
            }
            if not triggered:
                self.submitted.emit(False, analysis_message, mapping)
                return
            self.submitted.emit(
                True,
                "Decision analysis queued on the server.",
                mapping,
            )
        except Exception as exc:
            self.submitted.emit(False, str(exc), {})


class RemoteResultWorker(QObject):
    """Fetch a completed server analysis without blocking the GUI."""

    result_ready = pyqtSignal(bool, dict, str)

    def __init__(self, client: APIClient, dataset_id: str) -> None:
        super().__init__()
        self.client = client
        self.dataset_id = dataset_id

    @pyqtSlot()
    def run(self) -> None:
        try:
            success, data, message = self.client.get_analysis_result(self.dataset_id)
            self.result_ready.emit(success, data, message)
        except Exception as exc:
            self.result_ready.emit(False, {}, str(exc))


class MainWindow(QMainWindow):

    """DataMentor's dark, IDE-inspired desktop workspace."""

    def __init__(self, config: Optional[DesktopConfig] = None) -> None:
        super().__init__()
        self.config = config or DesktopConfig()
        self.store = WorkspaceStore(getattr(self.config, "workspace_file", None))
        self.settings_store = SettingsStore(getattr(self.config, "settings_file", None))
        settings_path = Path(self.settings_store.path)
        if settings_path.exists():
            self.settings = self.settings_store.load()
        else:
            self.settings = AppSettings(
                theme=self.config.theme,
                accent_color=self.config.accent_color,
                font_size=self.config.font_size,
                auto_connect_server=self.config.auto_connect_server,
                server_url=self.config.server_url,
                server_timeout=self.config.server_timeout,
                confirm_delete=self.config.confirm_delete,
                show_recent_projects=self.config.show_recent_projects,
                compact_mode=self.config.compact_mode,
                open_data_folder_on_start=self.config.open_data_folder_on_start,
                web_grounding=True,
                ollama_model="llama3.2",
            )
        self._apply_settings_to_config(self.settings)
        self.companion = DataAnalystCompanion(self.store.path.parent / "okf")
        self.current_project_id: Optional[str] = None
        self._profile_thread: Optional[QThread] = None
        self._profile_worker: Optional[ProfileWorker] = None
        self._profiling_project_id: Optional[str] = None
        self.current_user: Optional[dict[str, Any]] = None
        self._chat_history: list[dict[str, str]] = []
        
        # Navigation history for back/forward buttons
        self._navigation_history: list[str] = []  # Stack of project IDs or "welcome"
        self._navigation_index: int = -1  # Current position in history
        
        # User authentication state (Online Browser Auth)
        self.user_email = ""
        self.user_initials = ""
        self.user_avatar_url = ""
        self.is_user_authenticated = False
        self.browser_auth = BrowserAuthService(backend_url=self.settings.server_url, parent=self)
        self.browser_auth.auth_success.connect(self._on_browser_auth_success)
        self.browser_auth.logout_success.connect(self._on_browser_logout)
        self._session_thread: Optional[QThread] = None
        self._session_worker: Optional[SessionValidationWorker] = None
        self.current_mode = "agent"  # "agent" or "editor"

        self.api_client = APIClient(
            base_url=self.settings.server_url,
            timeout=self.settings.server_timeout,
        )
        self.is_server_connected = False
        self._health_thread: Optional[QThread] = None
        self._health_worker: Optional[ServerHealthWorker] = None
        self._chat_thread: Optional[QThread] = None
        self._chat_worker: Optional[RemoteChatWorker] = None
        self._pending_remote_text = ""
        self._export_thread: Optional[QThread] = None
        self._export_worker: Optional[ExportDownloadWorker] = None
        self._clear_thread: Optional[QThread] = None
        self._clear_worker: Optional[ClearHistoryWorker] = None
        self._remote_analysis_thread: Optional[QThread] = None
        self._remote_analysis_worker: Optional[RemoteAnalysisWorker] = None
        self._remote_result_thread: Optional[QThread] = None
        self._remote_result_worker: Optional[RemoteResultWorker] = None
        self._ollama_thread: Optional[QThread] = None
        self._ollama_worker: Optional[OllamaChatWorker] = None
        self._web_thread: Optional[QThread] = None
        self._web_worker: Optional[WebSearchWorker] = None
        self._settings_test_thread: Optional[QThread] = None
        self._settings_test_worker: Optional[ServerHealthWorker] = None
        self._pending_web_context: Optional[dict] = None
        self._pending_web_text: str = ""
        self._terminal_dialog: Optional[QWidget] = None
        self._editor_dialog: Optional[QWidget] = None
        self._git_dialog: Optional[QWidget] = None
        self.server_status_button = QToolButton()
        self.server_status_button.setText("Local mode")
        self.server_status_button.setObjectName("serverStatusButton")
        self.server_status_button.hide()

        # Initialize IDE topbar components
        self.command_registry = CommandRegistry()

        self._setup_command_handlers()

        self.setObjectName("mainWindow")
        self.setWindowTitle(f"{self.config.app_name} · Desktop")
        self.setMinimumSize(
            max(900, int(self.config.window_min_width)),
            max(600, int(self.config.window_min_height)),
        )
        self.resize(int(self.config.window_width), int(self.config.window_height))
        self.setWindowIcon(make_logo_icon(256))
        self.setAcceptDrops(True)
        app = QApplication.instance()
        if app is not None:
            install_ui_font(app)
            apply_theme(app, self.settings.theme, self.settings.accent_color)
            app.setStyleSheet(self._stylesheet_for_settings())
        self.setStyleSheet(self._stylesheet_for_settings())

        # Build IDE topbar (this will handle the menu bar and create actions)
        self._build_ide_topbar()

        # Wire global full screen shortcut (F11)
        from PyQt6.QtGui import QKeySequence, QShortcut
        self._f11_shortcut = QShortcut(QKeySequence(Qt.Key.Key_F11), self)
        self._f11_shortcut.activated.connect(self.toggle_fullscreen)
        
        # Build status bar
        self._build_status_bar()
        self._load_projects()
        self._show_welcome()
        self._set_status("Ready · local workspace loaded")
        if self.settings.open_data_folder_on_start and not getattr(self.config, "smoke_test", False):
            QTimer.singleShot(0, self._show_data_folder)
        if self.settings.auto_connect_server and not getattr(self.config, "smoke_test", False):
            self._check_server_health()



    def _apply_settings_to_config(self, settings: AppSettings) -> None:
        """Copy persisted UI preferences into the runtime config object."""
        self.config.theme = settings.theme
        self.config.accent_color = settings.accent_color
        self.config.server_url = settings.server_url
        self.config.server_timeout = settings.server_timeout
        self.config.auto_connect_server = settings.auto_connect_server
        self.config.font_size = settings.font_size
        self.config.compact_mode = settings.compact_mode
        self.config.confirm_delete = settings.confirm_delete
        self.config.show_recent_projects = settings.show_recent_projects
        self.config.open_data_folder_on_start = settings.open_data_folder_on_start

    def _stylesheet_for_settings(self) -> str:
        sheet = DarkTheme.stylesheet()
        if self.settings.font_size != 13:
            sheet = sheet.replace("font-size: 13px", f"font-size: {self.settings.font_size}px")
        if self.settings.compact_mode:
            sheet = sheet.replace("padding: 7px 12px", "padding: 5px 10px")
            sheet = sheet.replace("padding: 6px 10px", "padding: 5px 8px")
        return sheet

    def _refresh_theme_widgets(self) -> None:
        """Refresh simple dynamic colors after a settings change."""
        if not hasattr(self, "server_status_button"):
            return
        if self.is_server_connected:
            color = DarkTheme.SUCCESS
        else:
            color = DarkTheme.WARNING
        self.server_status_button.setStyleSheet(
            f"color: {color}; font-size: 11px; padding: 3px 8px; "
            f"border: 1px solid {DarkTheme.BORDER}; border-radius: 4px; background: {DarkTheme.INPUT};"
        )
        if hasattr(self, "welcome_logo"):
            self.welcome_logo.setPixmap(make_logo_pixmap(58))
        self._refresh_account_hub()
        if hasattr(self, "new_project_action"):
            self.new_project_action.setIcon(make_icon("plus", DarkTheme.TEXT, 18))
            self.open_dataset_action.setIcon(make_icon("upload", DarkTheme.TEXT, 18))
            self.session_action.setIcon(make_icon("assistant", DarkTheme.TEXT, 18))
        if hasattr(self, "project_open_button"):
            self.project_open_button.setIcon(make_icon("upload", DarkTheme.TEXT, 16))
            self.project_ask_button.setIcon(make_icon("assistant", DarkTheme.TEXT, 16))
            self.project_review_button.setIcon(make_icon("check", DarkTheme.TEXT, 16))
            self.project_remote_button.setIcon(make_icon("assistant", DarkTheme.INFO, 16))
            self.project_refresh_button.setIcon(make_icon("refresh", DarkTheme.INFO, 16))
        self._refresh_sidebar_icons_and_dividers()
        self._style_sidebar_studio_buttons()
        self._refresh_welcome_and_assistant_styles()
        if hasattr(self, "ide_topbar") and hasattr(self.ide_topbar, "apply_theme"):
            self.ide_topbar.apply_theme()
        if hasattr(self, "ide_menu_bar") and hasattr(self.ide_menu_bar, "apply_theme"):
            self.ide_menu_bar.apply_theme()
        if hasattr(self, "chat_view") and hasattr(self.chat_view, "apply_theme"):
            self.chat_view.apply_theme()
        if hasattr(self, "bi_studio_page"):
            self.bi_studio_page.apply_theme()

    def _refresh_sidebar_icons_and_dividers(self) -> None:
        for sep_name in ("sidebar_sep_top", "sidebar_sep_bottom"):
            sep = getattr(self, sep_name, None)
            if sep is not None:
                sep.setStyleSheet(f"background: {DarkTheme.BORDER}; border: none;")
        if hasattr(self, "sidebar_add_project_btn"):
            self.sidebar_add_project_btn.setIcon(make_icon("plus", DarkTheme.TEXT_MUTED, 16))
        if hasattr(self, "sidebar_new_project_btn"):
            self.sidebar_new_project_btn.setIcon(make_icon("plus", DarkTheme.TEXT, 16))
        if hasattr(self, "sidebar_import_btn"):
            self.sidebar_import_btn.setIcon(make_icon("upload", DarkTheme.TEXT, 16))

    def _refresh_welcome_and_assistant_styles(self) -> None:
        is_light = QColor(DarkTheme.BACKGROUND).lightness() > 128
        subtle_bg = "rgba(15, 23, 42, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        subtle_bd = DarkTheme.BORDER if is_light else "rgba(255, 255, 255, 0.08)"
        outer_card_bg = "rgba(15, 23, 42, 0.03)" if is_light else "rgba(255, 255, 255, 0.03)"

        if hasattr(self, "welcome_title"):
            self.welcome_title.setStyleSheet(
                f"font-size: 36px; font-weight: 700; color: {DarkTheme.TEXT}; letter-spacing: -1px; background: transparent;"
            )
        if hasattr(self, "welcome_prompt_card"):
            self.welcome_prompt_card.setStyleSheet(
                f"QFrame#promptCard {{ background: {DarkTheme.CARD}; border-radius: 14px; border: 1px solid {DarkTheme.BORDER}; }}"
            )
        if hasattr(self, "welcome_prompt"):
            self.welcome_prompt.setStyleSheet(
                f"background: transparent; border: none; color: {DarkTheme.TEXT}; font-size: 15px;"
            )
        if hasattr(self, "model_selector"):
            self.model_selector.setStyleSheet(f"""
                QComboBox {{
                    background: {subtle_bg};
                    border: 1px solid {subtle_bd};
                    border-radius: 6px;
                    padding: 0 8px;
                    color: {DarkTheme.TEXT};
                    font-size: 11px;
                    font-weight: 500;
                }}
                QComboBox:hover {{
                    border: 1px solid {DarkTheme.ACCENT};
                    background: {DarkTheme.CARD_HOVER};
                }}
                QComboBox::drop-down {{ border: none; width: 16px; }}
                QComboBox::down-arrow {{
                    width: 0; height: 0;
                    border-left: 4px solid transparent;
                    border-right: 4px solid transparent;
                    border-top: 5px solid {DarkTheme.TEXT_MUTED};
                    margin-right: 6px;
                }}
                QComboBox QAbstractItemView {{
                    background: {DarkTheme.CARD};
                    border: 1px solid {DarkTheme.BORDER};
                    border-radius: 8px;
                    padding: 4px;
                    color: {DarkTheme.TEXT};
                    selection-background-color: {DarkTheme.ACCENT};
                    selection-color: #ffffff;
                    outline: none;
                }}
            """)
        if hasattr(self, "welcome_send"):
            self.welcome_send.setStyleSheet(
                f"QToolButton {{ background: {DarkTheme.ACCENT}; border-radius: 19px; border: none; }} "
                f"QToolButton:hover {{ background: {DarkTheme.ACCENT_HOVER}; }}"
            )
        for outer in getattr(self, "_action_card_outers", []):
            outer.setStyleSheet(f"QFrame#actionCardOuter {{ background: {outer_card_bg}; border-radius: 14px; }}")
        for inner in getattr(self, "_action_card_inners", []):
            inner.setStyleSheet(
                f"QFrame#actionCardInner {{ background: {DarkTheme.CARD}; border: 1px solid {DarkTheme.BORDER}; border-radius: 10px; }}"
            )
        if hasattr(self, "project_title"):
            self.project_title.setStyleSheet(f"color: {DarkTheme.TEXT}; font-weight: 600;")
        if hasattr(self, "assistant_heading"):
            self.assistant_heading.setStyleSheet(
                f"color: {DarkTheme.ACCENT}; font-weight: 600; font-size: 11px; letter-spacing: 0.3px;"
            )
        if hasattr(self, "session_actions"):
            self.session_actions.setStyleSheet(f"""
                QListWidget {{ background: transparent; border: none; outline: none; }}
                QListWidget::item {{
                    background: {subtle_bg};
                    color: {DarkTheme.TEXT};
                    border-radius: 12px;
                    padding: 4px 10px;
                    margin-right: 6px;
                    border: 1px solid {subtle_bd};
                }}
                QListWidget::item:hover {{
                    background: {DarkTheme.CARD_HOVER};
                    border: 1px solid {DarkTheme.ACCENT};
                }}
                QScrollBar:horizontal {{ background: transparent; height: 0; margin: 0; border: none; }}
                QScrollBar::handle:horizontal {{ background: transparent; height: 0; margin: 0; }}
                QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; height: 0; }}
            """)
        if hasattr(self, "assistant_divider"):
            self.assistant_divider.setStyleSheet(f"background: {DarkTheme.BORDER}; border: none;")
        if hasattr(self, "assistant_prompt_area"):
            self.assistant_prompt_area.setStyleSheet(f"""
                QFrame#assistantPromptArea {{
                    background: {DarkTheme.CARD};
                    border: 1px solid {DarkTheme.BORDER};
                    border-radius: 16px;
                }}
                QFrame#assistantPromptArea:focus-within {{
                    border: 1px solid {DarkTheme.ACCENT};
                }}
            """)
        if hasattr(self, "assistant_prompt"):
            self.assistant_prompt.setStyleSheet(
                f"background: transparent; border: none; outline: none; font-size: 13px; color: {DarkTheme.TEXT};"
            )
        if hasattr(self, "web_toggle"):
            self.web_toggle.setStyleSheet(f"""
                QToolButton {{
                    background: {subtle_bg};
                    border: 1px solid {DarkTheme.BORDER};
                    border-radius: 11px;
                    color: {DarkTheme.TEXT_MUTED};
                    font-size: 9px; font-weight: 700; letter-spacing: 0.4px;
                }}
                QToolButton:checked {{
                    background: rgba(16, 185, 129, 0.14);
                    border: 1px solid rgba(16, 185, 129, 0.45);
                    color: {DarkTheme.SUCCESS};
                }}
            """)
        if hasattr(self, "assistant_send"):
            self.assistant_send.setStyleSheet(
                f"QToolButton {{ background: {DarkTheme.ACCENT}; border-radius: 18px; border: none; }} "
                f"QToolButton:hover {{ background: {DarkTheme.ACCENT_HOVER}; }}"
            )

    def _style_sidebar_studio_buttons(self) -> None:
        is_light = QColor(DarkTheme.BACKGROUND).lightness() > 128
        if hasattr(self, "gendata_button"):
            fg = "#3730a3" if is_light else DarkTheme.ACCENT_HOVER
            bg = "rgba(79, 70, 229, 0.08)" if is_light else "rgba(78, 107, 245, 0.06)"
            bd = "rgba(79, 70, 229, 0.25)" if is_light else "rgba(78, 107, 245, 0.18)"
            hover_bg = "rgba(79, 70, 229, 0.14)"
            self.gendata_button.setStyleSheet(f"""
                QPushButton {{
                    background: {bg}; color: {fg};
                    border: 1px solid {bd}; border-radius: 8px;
                    padding: 8px 14px; font-size: 13px; font-weight: 600;
                    text-align: left;
                }}
                QPushButton:hover {{ background: {hover_bg}; border-color: {DarkTheme.ACCENT}; }}
            """)
        if hasattr(self, "bi_studio_button"):
            fg = "#b45309" if is_light else "#fcd34d"
            bg = "rgba(245, 158, 11, 0.10)" if is_light else "rgba(245, 158, 11, 0.08)"
            bd = "rgba(217, 119, 6, 0.30)" if is_light else "rgba(245, 158, 11, 0.25)"
            hover_bg = "rgba(245, 158, 11, 0.18)"
            self.bi_studio_button.setStyleSheet(f"""
                QPushButton {{
                    background: {bg}; color: {fg};
                    border: 1px solid {bd}; border-radius: 8px;
                    padding: 8px 14px; font-size: 13px; font-weight: 600;
                    text-align: left;
                }}
                QPushButton:hover {{ background: {hover_bg}; border-color: #d97706; }}
            """)

    # ------------------------------------------------------------------
    # IDE Topbar construction (single-line topbar)
    # ------------------------------------------------------------------
    def _build_ide_topbar(self) -> None:
        """Build the professional single-line IDE topbar."""
        # First, create the toolbar actions needed by the shell
        self._create_toolbar_actions()
        
        # Create the single-line topbar
        self.ide_topbar = SingleLineTopBar(self.command_registry)
        
        # Create and attach the menu bar inline inside the topbar so the whole
        # chrome (tabs, menus, navigation, account) lives on a single row.
        from app.ide_topbar.menu_bar import IDEMenuBar
        self.ide_menu_bar = IDEMenuBar(self.command_registry)
        self.ide_topbar.attach_menu_bar(self.ide_menu_bar)
        
        # Add the topbar to the main window
        main_container = QWidget()
        main_layout = QVBoxLayout(main_container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Add the single-line topbar
        main_layout.addWidget(self.ide_topbar)
        
        self.setCentralWidget(main_container)
        
        # Connect topbar signals
        self._connect_topbar_signals()
        
        # Build the shell content (panels)
        self._build_shell_content_to_container(main_container)

        # Restore a persisted online session, then verify it against the backend.
        self._restore_online_session()
        
    def _build_shell_content_to_container(self, container: QWidget) -> None:
        """Build the shell panels into the container."""
        # Main splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setObjectName("mainSplitter")
        self.splitter.setHandleWidth(1)
        
        # Left panel (projects)
        self.left_panel = self._build_left_panel()
        self.splitter.addWidget(self.left_panel)
        
        # Center panel (workspace)
        self.center_panel = self._build_workspace_panel()
        self.splitter.addWidget(self.center_panel)
        
        # Right panel (assistant)
        self.right_panel = self._build_assistant_panel()
        self.splitter.addWidget(self.right_panel)
        
        # Set splitter proportions
        self.splitter.setStretchFactor(0, 2)
        self.splitter.setStretchFactor(1, 5)
        self.splitter.setStretchFactor(2, 3)
        
        # Add to container layout
        container.layout().addWidget(self.splitter, 1)
        
    def _connect_topbar_signals(self) -> None:
        """Connect IDE topbar signals to main window methods."""
        self.ide_topbar.agent_toggled.connect(self._handle_agent_editor_toggle)
        self.ide_topbar.back_clicked.connect(self._go_back)
        self.ide_topbar.forward_clicked.connect(self._go_forward)
        self.ide_topbar.sidebar_toggled.connect(lambda: self._toggle_left_panel(not self.left_panel.isVisible()))
        self.ide_topbar.home_clicked.connect(self._show_welcome)
        
    def _show_sign_in_dialog(self) -> None:
        """Launch the online browser authentication flow."""
        self._set_status("Opening browser for online sign in...")
        self.browser_auth.start_login()

    def _restore_online_session(self) -> None:
        """Restore a persisted online session and verify it against the backend."""
        session = self.browser_auth.load_session()
        if not session:
            return
        self.browser_auth.restore_session(session["email"], session.get("name", ""), session["token"])
        self._apply_signed_in_state(session["email"], session.get("name", ""))
        self._set_status(f"Restored online session · {session['email']}")

        self._session_thread = QThread(self)
        self._session_worker = SessionValidationWorker(self.browser_auth)
        self._session_worker.moveToThread(self._session_thread)
        self._session_thread.started.connect(self._session_worker.run)
        self._session_worker.validated.connect(self._on_session_validated)
        self._session_worker.validated.connect(self._session_thread.quit)
        self._session_worker.validated.connect(self._session_worker.deleteLater)
        self._session_thread.finished.connect(self._clear_session_thread)
        self._session_thread.finished.connect(self._session_thread.deleteLater)
        self._session_thread.start()

    def _on_session_validated(self, ok: bool, user: dict) -> None:
        if ok:
            name = str(user.get("full_name", "") or "")
            if name:
                self.browser_auth.current_name = name
                self._apply_signed_in_state(self.browser_auth.current_email, name)
            self._set_status(f"Online session verified · {self.browser_auth.current_email}")
            return
        self.browser_auth.clear_session()
        self.browser_auth.is_authenticated = False
        self.browser_auth.current_email = ""
        self.browser_auth.current_name = ""
        self.browser_auth.current_token = ""
        self._apply_signed_out_state()
        self._set_status("Saved online session expired · sign in to import datasets")

    def _clear_session_thread(self) -> None:
        self._session_thread = None
        self._session_worker = None

    def _apply_signed_in_state(self, email: str, name: str) -> None:
        initials = "".join(part[0].upper() for part in (name or email).split() if part)[:2]
        if not initials:
            initials = email[:2].upper()
        self.user_email = email
        self.user_initials = initials
        self.user_avatar_url = ""
        self.is_user_authenticated = True
        self.current_user = {
            "email": email,
            "full_name": name or email.split("@")[0],
            "token": self.browser_auth.current_token,
            "is_active": True,
        }
        self._refresh_account_hub()

    def _apply_signed_out_state(self) -> None:
        self.user_email = ""
        self.user_initials = ""
        self.user_avatar_url = ""
        self.is_user_authenticated = False
        self.current_user = None
        self._refresh_account_hub()

    def _on_browser_auth_success(self, email: str, name: str, token: str) -> None:
        """Handle successful online browser sign-in."""
        self._apply_signed_in_state(email, name)
        self._set_status(f"Signed in online as {email}")
        QMessageBox.information(
            self,
            "Signed in",
            f"Signed in to DataMentor AI as {name or email}.\n\n"
            "Dataset import and server analysis are now available.",
        )

    def _sign_out(self) -> None:
        """Sign out the user online."""
        self.browser_auth.start_logout()

    def _on_browser_logout(self) -> None:
        """Handle sign-out cleanup."""
        self._apply_signed_out_state()
        self._set_status("Signed out")
        QMessageBox.information(self, "Signed Out", "You have been signed out from DataMentor AI.")

    def _check_auth_gate(self) -> bool:
        """Enforce that the user must be authenticated online before uploading any dataset."""
        if getattr(self.config, "smoke_test", False):
            return True
        if getattr(self, "is_user_authenticated", False) or getattr(self.browser_auth, "is_authenticated", False):
            return True

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Online Sign-In Required")
        msg_box.setText(
            "<h3>Online Authentication Required</h3>"
            "<p>To upload, import, and analyze datasets in your DataMentor AI projects, you must be signed in with your account.</p>"
            "<p>Click <b>Sign In with Browser</b> to log in or create an account online.</p>"
        )
        msg_box.setIcon(QMessageBox.Icon.Information)
        signin_btn = msg_box.addButton("Sign In with Browser", QMessageBox.ButtonRole.AcceptRole)
        cancel_btn = msg_box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        msg_box.setDefaultButton(signin_btn)
        msg_box.exec()

        if msg_box.clickedButton() == signin_btn:
            self.browser_auth.start_login()
        return False
        
    def _handle_agent_editor_toggle(self, mode: str) -> None:
        """Handle Agent/Editor toggle."""
        self.current_mode = mode
        
        if mode == "agent":
            self._toggle_assistant_panel(True)
            self._set_status("Agent mode - AI Assistant active")
        else:
            self._show_editor()
            self._set_status("Editor mode - Python Code Editor active")
        
        # Update button states
        self.ide_topbar.agent_button.setChecked(mode == "agent")
        self.ide_topbar.editor_button.setChecked(mode == "editor")
        
    def _create_toolbar_actions(self) -> None:
        """Create the toolbar actions needed by the shell."""
        self.new_project_action = QAction(make_icon("plus"), "New project", self)
        self.new_project_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_project_action.triggered.connect(self.create_project)
        
        self.open_dataset_action = QAction(make_icon("upload"), "Open dataset", self)
        self.open_dataset_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_dataset_action.triggered.connect(self.open_dataset)
        
        # Create additional actions needed by the shell
        self.session_action = QAction(make_icon("assistant"), "New session", self)
        self.session_action.setToolTip("Start a new assistant session (Ctrl+Shift+N)")
        self.session_action.triggered.connect(self.new_session)
        
        # View toggle actions
        self.toggle_left_action = QAction("Toggle projects", self)
        self.toggle_left_action.setCheckable(True)
        self.toggle_left_action.setChecked(True)
        self.toggle_left_action.setShortcut(QKeySequence("Ctrl+B"))
        self.toggle_left_action.triggered.connect(self._toggle_left_panel)
        
        self.toggle_assistant_action = QAction("Toggle assistant", self)
        self.toggle_assistant_action.setCheckable(True)
        self.toggle_assistant_action.setChecked(True)
        self.toggle_assistant_action.setShortcut(QKeySequence("Ctrl+J"))
        self.toggle_assistant_action.triggered.connect(self._toggle_assistant_panel)

        self.command_palette_action = QAction("Command palette", self)
        self.command_palette_action.setShortcut(QKeySequence("Ctrl+K"))
        self.command_palette_action.triggered.connect(self._show_command_palette)
        self.addAction(self.command_palette_action)

        self.nav_back_action = QAction("Navigate back", self)
        self.nav_back_action.setShortcut(QKeySequence("Alt+Left"))
        self.nav_back_action.triggered.connect(self._go_back)
        self.addAction(self.nav_back_action)

        self.nav_forward_action = QAction("Navigate forward", self)
        self.nav_forward_action.setShortcut(QKeySequence("Alt+Right"))
        self.nav_forward_action.triggered.connect(self._go_forward)
        self.addAction(self.nav_forward_action)

    def _show_command_palette(self) -> None:
        """Open the Raycast-style command palette."""
        from app.ide_topbar.command_palette import CommandPalette
        if not hasattr(self, "_command_palette") or self._command_palette is None:
            self._command_palette = CommandPalette(self.command_registry, self)
        self._command_palette.show_palette()

    def _navigate_back(self) -> None:
        """Handle back navigation."""
        self._go_back()

    def _navigate_forward(self) -> None:
        """Handle forward navigation."""
        self._go_forward()

    def _setup_command_handlers(self) -> None:
        """Setup command handlers for the IDE topbar."""
        from app.ide_topbar.command_registry import Command
        
        # File commands
        self.command_registry.register(Command(
            id="file.new",
            label="New Text File",
            shortcut="Ctrl+N",
            handler=self.create_project,
            category="File"
        ))
        
        self.command_registry.register(Command(
            id="file.open",
            label="Open File...",
            shortcut="Ctrl+O",
            handler=self.open_dataset,
            category="File"
        ))
        
        self.command_registry.register(Command(
            id="file.save",
            label="Save",
            shortcut="Ctrl+S",
            handler=lambda: self._set_status("Save functionality"),
            category="File"
        ))
        
        self.command_registry.register(Command(
            id="file.settings",
            label="Settings",
            shortcut="Ctrl+,",
            handler=self._show_settings,
            category="File"
        ))
        
        self.command_registry.register(Command(
            id="file.exit",
            label="Exit",
            shortcut="",
            handler=self.close,
            category="File"
        ))
        
        # Edit commands
        self.command_registry.register(Command(
            id="edit.newSession",
            label="New Session",
            shortcut="Ctrl+Shift+N",
            handler=self.new_session,
            category="Edit"
        ))
        
        # View commands
        self.command_registry.register(Command(
            id="view.toggleSidebar",
            label="Toggle Projects",
            shortcut="Ctrl+B",
            handler=self._toggle_left_panel,
            category="View"
        ))
        
        self.command_registry.register(Command(
            id="view.togglePanel",
            label="Toggle Assistant",
            shortcut="Ctrl+J",
            handler=self._toggle_assistant_panel,
            category="View"
        ))

        self.command_registry.register(Command(
            id="view.commandPalette",
            label="Command Palette...",
            shortcut="Ctrl+K",
            handler=self._show_command_palette,
            category="View"
        ))

        self.command_registry.register(Command(
            id="view.fullScreen",
            label="Toggle Full Screen",
            shortcut="F11",
            handler=self.toggle_fullscreen,
            category="View"
        ))
        
        # Go commands
        self.command_registry.register(Command(
            id="go.back",
            label="Go Back",
            shortcut="Alt+Left",
            handler=self._go_back,
            category="Go"
        ))
        self.command_registry.register(Command(
            id="go.forward",
            label="Go Forward",
            shortcut="Alt+Right",
            handler=self._go_forward,
            category="Go"
        ))
        
        # Run commands
        self.command_registry.register(Command(
            id="run.startDebugging",
            label="Start Debugging",
            shortcut="F5",
            handler=lambda: self._set_status("Debugging started"),
            category="Run"
        ))
        
        # Terminal commands
        self.command_registry.register(Command(
            id="terminal.new",
            label="New Terminal",
            shortcut="Ctrl+Shift+`",
            handler=self._show_terminal,
            category="Terminal"
        ))
        
        # Help commands
        self.command_registry.register(Command(
            id="help.about",
            label="About",
            shortcut="",
            handler=lambda: QMessageBox.information(self, "About", "DataMentor AI v0.1.0\nDesktop Application"),
            category="Help"
        ))

    # ------------------------------------------------------------------
    # Bottom-left account hub
    # ------------------------------------------------------------------
    def _build_account_hub(self) -> QWidget:
        """Qoder-style account chip pinned to the bottom of the left panel."""
        hub = QFrame()
        hub.setObjectName("accountHub")
        hub.setFixedHeight(52)
        hub.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(hub)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(9)

        self.account_hub_avatar = QLabel()
        self.account_hub_avatar.setFixedSize(32, 32)
        layout.addWidget(self.account_hub_avatar)

        text_column = QVBoxLayout()
        text_column.setSpacing(1)
        self.account_hub_name = QLabel("Guest workspace")
        self.account_hub_name.setObjectName("accountHubName")
        self.account_hub_email = QLabel("Sign in to enable uploads")
        self.account_hub_email.setObjectName("accountHubEmail")
        text_column.addWidget(self.account_hub_name)
        text_column.addWidget(self.account_hub_email)
        layout.addLayout(text_column, 1)

        self.account_hub_chevron = QLabel()
        self.account_hub_chevron.setFixedSize(12, 12)
        layout.addWidget(self.account_hub_chevron, 0, Qt.AlignmentFlag.AlignVCenter)

        hub.mousePressEvent = self._on_account_hub_clicked
        self.account_hub = hub
        self._refresh_account_hub()
        return hub

    def _on_account_hub_clicked(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._show_account_hub_menu()

    def _show_account_hub_menu(self) -> None:
        """Pop the account menu upward from the hub, Qoder-style."""
        menu = QMenu(self)

        if self.is_user_authenticated:
            user = self.current_user or {}
            name = str(user.get("full_name", "") or self.user_email)
            header = menu.addAction(name)
            header.setEnabled(False)
            subheader = menu.addAction(self.user_email)
            subheader.setEnabled(False)
        else:
            header = menu.addAction("Guest workspace")
            header.setEnabled(False)
            subheader = menu.addAction("Sign in to upload datasets")
            subheader.setEnabled(False)
        menu.addSeparator()

        settings_action = QAction(make_icon("settings", DarkTheme.TEXT, 15), "Settings", self)
        settings_action.triggered.connect(lambda: self._show_settings())
        menu.addAction(settings_action)

        appearance_menu = menu.addMenu("Appearance")
        theme_group = QActionGroup(appearance_menu)
        theme_group.setExclusive(True)
        for mode, label in (("dark", "Dark"), ("light", "Light"), ("system", "System default")):
            action = QAction(label, appearance_menu)
            action.setCheckable(True)
            action.setChecked(self.settings.theme == mode)
            action.triggered.connect(lambda _=False, m=mode: self._set_theme_mode(m))
            theme_group.addAction(action)
            appearance_menu.addAction(action)
        menu.addSeparator()

        if self.is_user_authenticated:
            sign_action = QAction("Sign out", self)
            sign_action.triggered.connect(self._sign_out)
        else:
            sign_action = QAction("Sign in", self)
            sign_action.triggered.connect(self._show_sign_in_dialog)
        menu.addAction(sign_action)

        position = self.account_hub.mapToGlobal(QPoint(0, 0))
        position.setY(position.y() - menu.sizeHint().height() - 4)
        menu.exec(position)

    def _refresh_account_hub(self) -> None:
        """Sync the hub avatar, labels, and tooltip with auth + theme state."""
        hub = getattr(self, "account_hub", None)
        if hub is None or sip.isdeleted(hub):
            return
        metrics = QFontMetrics(self.account_hub_name.font())
        if self.is_user_authenticated:
            user = self.current_user or {}
            name = str(user.get("full_name", "") or self.user_email or "Signed in")
            email = self.user_email or "Signed in"
            self.account_hub_avatar.setPixmap(make_avatar_pixmap(email, 32))
            hub.setToolTip(f"Signed in as {email} · open account menu")
        else:
            name = "Guest workspace"
            email = "Sign in to enable uploads"
            self.account_hub_avatar.setPixmap(make_avatar_pixmap("?", 32, background="#3a3a43"))
            hub.setToolTip("Sign in to import datasets")
        self.account_hub_name.setText(metrics.elidedText(name, Qt.TextElideMode.ElideRight, 128))
        self.account_hub_email.setText(metrics.elidedText(email, Qt.TextElideMode.ElideRight, 138))
        self.account_hub_chevron.setPixmap(
            make_icon("chevron-down", DarkTheme.TEXT_MUTED, 12).pixmap(12, 12)
        )

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("leftPanel")
        panel.setMinimumWidth(220)
        panel.setMaximumWidth(390)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(13, 14, 13, 12)
        layout.setSpacing(10)

        # Recent Sessions (Spaces) section at the top
        sessions_header = QHBoxLayout()
        sessions_label = QLabel("RECENT SESSIONS")
        sessions_label.setObjectName("sectionLabel")
        sessions_header.addWidget(sessions_label)
        sessions_header.addStretch()
        layout.addLayout(sessions_header)

        self.sessions_list = QListWidget()
        self.sessions_list.setObjectName("projectList")
        self.sessions_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.sessions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sessions_list.setMaximumHeight(200)
        self.sessions_list.itemClicked.connect(self._session_clicked)
        layout.addWidget(self.sessions_list)

        self.sidebar_sep_top = QFrame()
        self.sidebar_sep_top.setFrameShape(QFrame.Shape.HLine)
        self.sidebar_sep_top.setFixedHeight(1)
        self.sidebar_sep_top.setStyleSheet(f"background: {DarkTheme.BORDER}; border: none;")
        layout.addWidget(self.sidebar_sep_top)

        # Workspace section below
        header = QHBoxLayout()
        section = QLabel("WORKSPACE")
        section.setObjectName("sectionLabel")
        header.addWidget(section)
        header.addStretch()
        self.sidebar_add_project_btn = QToolButton()
        self.sidebar_add_project_btn.setObjectName("iconButton")
        self.sidebar_add_project_btn.setIcon(make_icon("plus", DarkTheme.TEXT_MUTED, 16))
        self.sidebar_add_project_btn.setToolTip("New project")
        self.sidebar_add_project_btn.clicked.connect(self.create_project)
        header.addWidget(self.sidebar_add_project_btn)
        layout.addLayout(header)

        self.project_list = QListWidget()
        self.project_list.setObjectName("projectList")
        self.project_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.project_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.project_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.project_list.customContextMenuRequested.connect(self._show_project_menu)
        self.project_list.currentItemChanged.connect(self._project_selection_changed)
        layout.addWidget(self.project_list, 1)

        self.project_count_label = QLabel("0 projects")
        self.project_count_label.setObjectName("hintLabel")
        layout.addWidget(self.project_count_label)

        self.sidebar_sep_bottom = QFrame()
        self.sidebar_sep_bottom.setFrameShape(QFrame.Shape.HLine)
        self.sidebar_sep_bottom.setFixedHeight(1)
        self.sidebar_sep_bottom.setStyleSheet(f"background: {DarkTheme.BORDER}; border: none;")
        layout.addWidget(self.sidebar_sep_bottom)

        self.sidebar_new_project_btn = QPushButton(make_icon("plus", DarkTheme.TEXT, 16), "New project")
        self.sidebar_new_project_btn.setObjectName("ghostButton")
        self.sidebar_new_project_btn.clicked.connect(self.create_project)
        layout.addWidget(self.sidebar_new_project_btn)

        self.sidebar_import_btn = QPushButton(make_icon("upload", DarkTheme.TEXT, 16), "Import dataset")
        self.sidebar_import_btn.setObjectName("ghostButton")
        self.sidebar_import_btn.clicked.connect(self.open_dataset)
        layout.addWidget(self.sidebar_import_btn)

        self.gendata_button = QPushButton("📊  GenData Studio")
        self.gendata_button.setObjectName("ghostButton")
        self.gendata_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gendata_button.clicked.connect(self._show_gendata)
        layout.addWidget(self.gendata_button)

        self.bi_studio_button = QPushButton("📈  BI Studio")
        self.bi_studio_button.setObjectName("ghostButton")
        self.bi_studio_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bi_studio_button.clicked.connect(self._show_bi_studio)
        layout.addWidget(self.bi_studio_button)
        self._style_sidebar_studio_buttons()

        local_note = QLabel("Files stay on this device\nRight-click a project to rename or delete it")
        local_note.setObjectName("hintLabel")
        local_note.setWordWrap(True)
        layout.addWidget(local_note)

        layout.addWidget(self._build_account_hub())
        return panel

    def _build_workspace_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("workspacePanel")
        panel.setMinimumWidth(520)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.center_stack = AnimatedStackedWidget()
        self.welcome_page = self._build_welcome_page()
        self.project_page = self._build_project_page()
        self.settings_page = self._build_settings_page()
        self.gendata_page = self._build_gendata_page()
        self.bi_studio_page = self._build_bi_studio_page()
        self.center_stack.addWidget(self.welcome_page)
        self.center_stack.addWidget(self.project_page)
        self.center_stack.addWidget(self.settings_page)
        self.center_stack.addWidget(self.gendata_page)
        self.center_stack.addWidget(self.bi_studio_page)
        self.center_stack.currentChanged.connect(lambda _: self._update_navigation_buttons())
        layout.addWidget(self.center_stack)
        return panel

    def _build_settings_page(self) -> SettingsPage:
        page = SettingsPage(
            self.config.data_directory,
            getattr(self.config, "app_version", "0.1.0"),
            self,
        )
        page.settings_changed.connect(self._apply_settings)
        page.sign_in_requested.connect(self._show_sign_in_dialog)
        page.sign_out_requested.connect(self._sign_out)
        page.open_data_folder_requested.connect(self._show_data_folder)
        page.test_connection_requested.connect(self._on_settings_test_connection)
        page.back_requested.connect(self._close_settings_page)
        return page

    def _close_settings_page(self) -> None:
        self._go_back()

    def _on_settings_test_connection(self, url: str, timeout: float) -> None:
        """Probe an arbitrary URL from the settings page in a worker thread."""
        if self._settings_test_thread is not None and self._settings_test_thread.isRunning():
            return
        client = APIClient(base_url=url.rstrip("/"), timeout=min(5.0, max(1.0, timeout)))
        thread = QThread(self)
        worker = ServerHealthWorker(client)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.health_checked.connect(self._on_settings_test_result)
        worker.health_checked.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_settings_test_thread)
        self._settings_test_thread = thread
        self._settings_test_worker = worker
        thread.start()

    def _on_settings_test_result(self, healthy: bool, data: dict, message: str) -> None:
        if healthy:
            version = data.get("version", "unknown")
            self.settings_page.set_connection(True, f"Connected · server v{version}")
        else:
            self.settings_page.set_connection(False, f"Unreachable · {message}")

    def _clear_settings_test_thread(self) -> None:
        self._settings_test_thread = None
        self._settings_test_worker = None

    def _animate_card_entrance(self, cards: list[QWidget], delay_ms: int = 60) -> None:
        if getattr(getattr(self, "config", None), 'smoke_test', False):
            return
        for i, card in enumerate(cards):
            try:
                if card is None or sip.isdeleted(card):
                    continue
                effect = QGraphicsOpacityEffect(card)
                effect.setOpacity(0.0)
                card.setGraphicsEffect(effect)

                def _fade_in(w=card, e=effect):
                    try:
                        if sip.isdeleted(w) or sip.isdeleted(e):
                            return
                        anim = QPropertyAnimation(e, b'opacity', w)
                        anim.setDuration(240)
                        anim.setStartValue(0.0)
                        anim.setEndValue(1.0)
                        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

                        def _cleanup(widget=w):
                            try:
                                if not sip.isdeleted(widget):
                                    if hasattr(widget, "_init_shadow"):
                                        widget._init_shadow()
                                    elif widget.objectName() == "metricCard":
                                        eff = QGraphicsDropShadowEffect(widget)
                                        eff.setBlurRadius(12)
                                        eff.setColor(QColor(0, 0, 0, 20))
                                        eff.setOffset(0, 3)
                                        widget.setGraphicsEffect(eff)
                                    else:
                                        widget.setGraphicsEffect(None)
                            except Exception:
                                pass

                        anim.finished.connect(_cleanup)
                        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
                    except Exception:
                        pass

                QTimer.singleShot(i * delay_ms, _fade_in)
            except Exception:
                pass

    def _build_welcome_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("welcomePage")
        layout = QVBoxLayout(page)
        outer = 22 if self.settings.compact_mode else 38
        layout.setContentsMargins(outer, 24 if self.settings.compact_mode else 34, outer, 24)
        layout.setSpacing(18)

        logo = QLabel()
        logo.setPixmap(make_logo_pixmap(72))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.welcome_logo = logo
        layout.addWidget(logo)

        self.welcome_title = QLabel("DataMentor AI")
        self.welcome_title.setObjectName("heroTitle")
        self.welcome_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.welcome_title)

        subtitle = QLabel("A calm workspace for making sense of your data")
        subtitle.setObjectName("heroSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        self.welcome_prompt_card = QFrame()
        self.welcome_prompt_card.setObjectName("promptCard")
        prompt_card = self.welcome_prompt_card
        
        pc_effect = QGraphicsDropShadowEffect(prompt_card)
        pc_effect.setBlurRadius(20)
        pc_effect.setColor(QColor(0, 0, 0, 25))
        pc_effect.setOffset(0, 4)
        if not getattr(getattr(self, "config", None), 'smoke_test', False):
            prompt_card.setGraphicsEffect(pc_effect)

        prompt_layout = QHBoxLayout(prompt_card)
        prompt_layout.setContentsMargins(12, 8, 12, 8)
        self.welcome_prompt = PromptEdit()
        self.welcome_prompt.setObjectName("welcomePrompt")
        self.welcome_prompt.setPlaceholderText("Describe a question about your data…")
        self.welcome_prompt.setFixedHeight(52)
        self.welcome_prompt.setStyleSheet(f"background: transparent; border: none; color: {DarkTheme.TEXT}; font-size: 15px;")
        self.welcome_prompt.send_requested.connect(
            lambda: self._send_prompt(self.welcome_prompt)
        )
        prompt_layout.addWidget(self.welcome_prompt, 1)

        # Model selector: a single small rectangle dropdown in the prompt bar
        model_name = getattr(self.config, "llm_model", "Llama 2.3")
        if not model_name or model_name in ("local-assistant", "offline"):
            model_name = "Llama 2.3"

        self.model_selector = QComboBox()
        self.model_selector.setObjectName("modelSelector")
        # Only Llama 3.2 is wired up for now; add more entries here as they land.
        self.model_selector.addItem("Llama 2.3")
        idx = self.model_selector.findText(model_name)
        self.model_selector.setCurrentIndex(idx if idx >= 0 else 0)
        self.model_selector.setCursor(Qt.CursorShape.PointingHandCursor)
        self.model_selector.setToolTip("Llama 2.3")
        self.model_selector.setFixedHeight(28)
        self.model_selector.setStyleSheet(f"""
            QComboBox {{
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                padding: 0 6px;
                color: {DarkTheme.TEXT};
                font-size: 10px;
                font-weight: 500;
            }}
            QComboBox:hover {{
                border: 1px solid {DarkTheme.ACCENT};
                background: rgba(78, 107, 245, 0.08);
            }}
            QComboBox::drop-down {{
                border: none;
                width: 16px;
            }}
            QComboBox::down-arrow {{
                width: 0; height: 0;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid {DarkTheme.TEXT_MUTED};
                margin-right: 6px;
            }}
            QComboBox QAbstractItemView {{
                background: {DarkTheme.CARD};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 8px;
                padding: 4px;
                color: {DarkTheme.TEXT};
                selection-background-color: rgba(78, 107, 245, 0.25);
                selection-color: {DarkTheme.TEXT};
                outline: none;
            }}
        """)
        prompt_layout.addWidget(self.model_selector)

        self.welcome_send = QToolButton()
        self.welcome_send.setObjectName("primaryButton")
        self.welcome_send.setIcon(make_icon("send", "#ffffff", 16))
        self.welcome_send.setToolTip("Send prompt (Enter)")
        self.welcome_send.setFixedSize(38, 38)
        self.welcome_send.setStyleSheet(f"QToolButton {{ background: {DarkTheme.ACCENT}; border-radius: 19px; }} QToolButton:hover {{ background: #5a73e6; }}")
        self.welcome_send.clicked.connect(lambda: self._send_prompt(self.welcome_prompt))
        prompt_layout.addWidget(self.welcome_send)
        layout.addWidget(prompt_card)

        prompt_hint = QLabel("Try: “What should I check before modeling this dataset?”")
        prompt_hint.setObjectName("hintLabel")
        prompt_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(prompt_hint)

        quick_label = QLabel("Start here")
        quick_label.setObjectName("sectionLabel")
        layout.addWidget(quick_label)

        cards = QGridLayout()
        cards.setHorizontalSpacing(10)
        cards.setVerticalSpacing(10)
        
        card1 = self._action_card(
            "New project",
            "Organize a question and its data",
            "plus",
            self.create_project,
        )
        card2 = self._action_card(
            "Import dataset",
            "Profile a CSV or Excel file locally",
            "upload",
            self.open_dataset,
        )
        card3 = self._action_card(
            "Ask the assistant",
            "Get a grounded explanation",
            "assistant",
            lambda: self.assistant_prompt.setFocus(),
        )
        card4 = self._action_card(
            "View workspace",
            "Browse your recent projects",
            "folder",
            self._focus_project_list,
        )
        
        cards.addWidget(card1, 0, 0)
        cards.addWidget(card2, 0, 1)
        cards.addWidget(card3, 1, 0)
        cards.addWidget(card4, 1, 1)
        
        layout.addLayout(cards)
        layout.addStretch()

        def start_anim():
            self._animate_card_entrance([card1, card2, card3, card4])
        QTimer.singleShot(100, start_anim)
        self._refresh_welcome_and_assistant_styles()

        return page

    def _action_card(
        self, title: str, description: str, icon: str, callback: Any
    ) -> QFrame:
        card = HoverLiftFrame(shadow_blur_start=16, shadow_blur_end=28, offset_start=4, offset_end=8)
        card.setObjectName("actionCardOuter")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.mouseReleaseEvent = lambda event: callback()  # type: ignore[method-assign]
        if not hasattr(self, "_action_card_outers"):
            self._action_card_outers: list[QFrame] = []
            self._action_card_inners: list[QFrame] = []
        self._action_card_outers.append(card)
        
        outer_layout = QVBoxLayout(card)
        outer_layout.setContentsMargins(4, 4, 4, 4)
        
        inner = QFrame()
        inner.setObjectName("actionCardInner")
        inner.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._action_card_inners.append(inner)
        
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        icon_box = QFrame()
        icon_box.setObjectName("actionIconBox")
        icon_box.setFixedSize(36, 36)
        ib_layout = QVBoxLayout(icon_box)
        ib_layout.setContentsMargins(0, 0, 0, 0)
        ib_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label = QLabel()
        icon_label.setPixmap(make_icon(icon, DarkTheme.ACCENT, 18).pixmap(18, 18))
        ib_layout.addWidget(icon_label)
        header_row.addWidget(icon_box)
        header_row.addStretch()

        arrow = QLabel()
        arrow.setObjectName("actionArrow")
        arrow.setPixmap(make_icon("arrow-up-right", DarkTheme.TEXT_MUTED, 14).pixmap(14, 14))
        header_row.addWidget(arrow)
        layout.addLayout(header_row)

        heading = QLabel(title)
        heading.setObjectName("panelTitle")
        layout.addWidget(heading)

        description_label = QLabel(description)
        description_label.setObjectName("hintLabel")
        description_label.setWordWrap(True)
        layout.addWidget(description_label)
        
        outer_layout.addWidget(inner)
        return card

    def _build_project_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        content.setObjectName("projectPage")
        layout = QVBoxLayout(content)
        outer = 20 if self.settings.compact_mode else 32
        layout.setContentsMargins(outer, 20, outer, 24)
        layout.setSpacing(16)

        heading_row = QHBoxLayout()
        heading_box = QVBoxLayout()
        self.project_title = QLabel("Project")
        self.project_title.setObjectName("projectTitle")
        self.project_title.setStyleSheet(f"color: {DarkTheme.TEXT}; font-weight: 600;")
        heading_box.addWidget(self.project_title)
        self.project_description = QLabel("")
        self.project_description.setObjectName("mutedLabel")
        self.project_description.setWordWrap(True)
        heading_box.addWidget(self.project_description)
        heading_row.addLayout(heading_box, 1)
        
        self.project_status = QLabel("Active")
        self.project_status.setObjectName("statusPill")
        self.project_status.setStyleSheet(f"""
            background: {DarkTheme.CARD};
            color: {DarkTheme.TEXT};
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 4px 10px;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.6px;
            margin: 2px;
        """)
        status_wrapper = QFrame()
        status_wrapper.setStyleSheet(f"background: rgba(255,255,255,0.02); border-radius: 14px; padding: 2px;")
        sw_layout = QVBoxLayout(status_wrapper)
        sw_layout.setContentsMargins(0, 0, 0, 0)
        sw_layout.addWidget(self.project_status)
        heading_row.addWidget(status_wrapper, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(heading_row)

        action_row = QHBoxLayout()
        ghost_style = f"""
            QPushButton {{
                background: transparent;
                border: 1px solid rgba(255,255,255,0.06);
                border-radius: 6px;
                padding: 6px 12px;
                color: {DarkTheme.TEXT};
            }}
            QPushButton:hover {{
                background: rgba(255,255,255,0.04);
                border: 1px solid {DarkTheme.ACCENT};
                color: {DarkTheme.ACCENT};
            }}
        """
        self.project_open_button = QPushButton(make_icon("upload", DarkTheme.TEXT, 16), "Open dataset")
        self.project_open_button.setStyleSheet(ghost_style)
        self.project_open_button.clicked.connect(self.open_dataset)
        action_row.addWidget(self.project_open_button)
        self.project_ask_button = QPushButton(make_icon("assistant", DarkTheme.TEXT, 16), "Ask about this data")
        self.project_ask_button.setStyleSheet(ghost_style)
        self.project_ask_button.clicked.connect(lambda: self.assistant_prompt.setFocus())
        action_row.addWidget(self.project_ask_button)
        self.project_review_button = QPushButton(make_icon("check", DarkTheme.TEXT, 16), "Run local review")
        self.project_review_button.setStyleSheet(ghost_style)
        self.project_review_button.clicked.connect(self._run_local_review)
        action_row.addWidget(self.project_review_button)
        self.project_remote_button = QPushButton(make_icon("assistant", DarkTheme.INFO, 16), "Run server analysis")
        self.project_remote_button.setStyleSheet(ghost_style)
        self.project_remote_button.setToolTip("Run the full analysis pipeline on the connected backend server")
        self.project_remote_button.clicked.connect(self._run_remote_analysis)
        action_row.addWidget(self.project_remote_button)
        self.project_refresh_button = QPushButton(make_icon("refresh", DarkTheme.INFO, 16), "Refresh server result")
        self.project_refresh_button.setStyleSheet(ghost_style)
        self.project_refresh_button.setToolTip("Fetch the latest server analysis result")
        self.project_refresh_button.clicked.connect(self._refresh_remote_analysis)
        action_row.addWidget(self.project_refresh_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.metric_cards: dict[str, tuple[QFrame, QLabel]] = {}
        metrics = QGridLayout()
        metrics.setHorizontalSpacing(10)
        metrics.setVerticalSpacing(10)
        
        cards_to_animate = []
        for index, (key, label) in enumerate(
            (
                ("rows", "Rows"),
                ("columns", "Columns"),
                ("missing", "Missing"),
                ("duplicates", "Duplicates"),
            )
        ):
            card, value = self._metric_card(label)
            self.metric_cards[key] = (card, value)
            metrics.addWidget(card, 0, index)
            cards_to_animate.append(card)
        layout.addLayout(metrics)

        self.dataset_card = QFrame()
        self.dataset_card.setObjectName("datasetCard")
        self.dataset_card.setStyleSheet(f"""
            QFrame#datasetCard {{
                background: {DarkTheme.CARD};
                border-radius: 10px;
                border: 1px solid {DarkTheme.BORDER};
                border-left: 3px solid rgba(89, 115, 230, 0.6);
            }}
        """)
        if not getattr(getattr(self, "config", None), 'smoke_test', False):
            dc_effect = QGraphicsDropShadowEffect(self.dataset_card)
            dc_effect.setBlurRadius(16)
            dc_effect.setColor(QColor(0, 0, 0, 20))
            dc_effect.setOffset(0, 4)
            self.dataset_card.setGraphicsEffect(dc_effect)

        dataset_layout = QVBoxLayout(self.dataset_card)
        dataset_layout.setContentsMargins(18, 16, 18, 16)
        dataset_heading = QHBoxLayout()
        self.dataset_title = QLabel("No dataset attached")
        self.dataset_title.setObjectName("panelTitle")
        dataset_heading.addWidget(self.dataset_title)

        self.dataset_status_pill = QLabel("No dataset")
        self.dataset_status_pill.setStyleSheet(f"""
            background: rgba(148, 151, 161, 0.12);
            color: {DarkTheme.TEXT_MUTED};
            border: 1px solid rgba(148, 151, 161, 0.28);
            border-radius: 10px;
            padding: 2px 8px;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.6px;
        """)
        dataset_heading.addWidget(self.dataset_status_pill)

        dataset_heading.addStretch()
        self.dataset_meta = QLabel("")
        self.dataset_meta.setObjectName("hintLabel")
        dataset_heading.addWidget(self.dataset_meta)
        dataset_layout.addLayout(dataset_heading)
        self.dataset_note = QLabel("Import a CSV, TSV, or Excel file to see a deterministic profile.")
        self.dataset_note.setObjectName("hintLabel")
        self.dataset_note.setWordWrap(True)
        dataset_layout.addWidget(self.dataset_note)
        layout.addWidget(self.dataset_card)
        cards_to_animate.append(self.dataset_card)

        columns_label = QLabel("Column explorer")
        columns_label.setObjectName("sectionLabel")
        layout.addWidget(columns_label)
        self.project_table = QTableWidget(0, 5)
        self.project_table.setObjectName("columnTable")
        self.project_table.setHorizontalHeaderLabels(
            ["Column", "Inferred type", "Missing", "Unique", "Preview"]
        )
        self.project_table.verticalHeader().setVisible(False)
        self.project_table.setAlternatingRowColors(False)
        self.project_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.project_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.project_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.project_table.setMinimumHeight(220)
        layout.addWidget(self.project_table)
        cards_to_animate.append(self.project_table)

        decision_label = QLabel("Decision support checklist")
        decision_label.setObjectName("sectionLabel")
        layout.addWidget(decision_label)
        self.checklist_label = QLabel(
            "Create a project, import a dataset, then ask a question in the assistant panel."
        )
        self.checklist_label.setObjectName("hintLabel")
        self.checklist_label.setWordWrap(True)
        layout.addWidget(self.checklist_label)
        layout.addStretch()
        scroll.setWidget(content)

        def start_anim():
            self._animate_card_entrance(cards_to_animate)
        QTimer.singleShot(100, start_anim)

        return scroll

    def _metric_card(self, label: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("metricCardOuter")
        card.setStyleSheet(f"QFrame#metricCardOuter {{ background: rgba(255,255,255,0.02); border-radius: 14px; border: 1px solid {DarkTheme.BORDER}; }}")
        
        if not getattr(getattr(self, "config", None), 'smoke_test', False):
            effect = QGraphicsDropShadowEffect(card)
            effect.setBlurRadius(12)
            effect.setColor(QColor(0, 0, 0, 20))
            effect.setOffset(0, 3)
            card.setGraphicsEffect(effect)

        outer_layout = QVBoxLayout(card)
        outer_layout.setContentsMargins(5, 5, 5, 5)

        inner = QFrame()
        inner.setObjectName("metricCardInner")
        inner.setStyleSheet(f"QFrame#metricCardInner {{ background: {DarkTheme.CARD}; border-radius: 10px; }}")
        
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(6)
        
        caption = QLabel(label.upper())
        caption.setObjectName("metricLabel")
        caption.setStyleSheet(f"font-family: monospace; font-size: 10px; font-weight: 700; color: {DarkTheme.TEXT_MUTED}; letter-spacing: 0.5px;")
        
        value = QLabel("—")
        value.setObjectName("metricValue")
        value.setStyleSheet(f"font-family: monospace; font-size: 20px; font-weight: 600; color: {DarkTheme.TEXT};")
        
        layout.addWidget(caption)
        layout.addWidget(value)
        outer_layout.addWidget(inner)
        
        return card, value


    def _build_assistant_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("assistantPanel")
        panel.setMinimumWidth(300)
        panel.setMaximumWidth(560)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        # Get current model name
        model_name = getattr(self.config, "llm_model", "Llama 2.3")
        if not model_name or model_name in ("local-assistant", "offline"):
            model_name = "Llama 2.3"

        header = QHBoxLayout()
        header.setSpacing(4)
        self.assistant_heading = QLabel(model_name)
        self.assistant_heading.setObjectName("panelTitle")
        header.addWidget(self.assistant_heading)
        header.addStretch()

        # Panel window controls
        minimize_btn = self._small_icon_button("minimize", "Minimize chat panel")
        minimize_btn.clicked.connect(self._minimize_chat_panel)
        header.addWidget(minimize_btn)

        maximize_btn = self._small_icon_button("maximize", "Maximize chat panel")
        maximize_btn.clicked.connect(self._maximize_chat_panel)
        header.addWidget(maximize_btn)

        close_btn = self._small_icon_button("close", "Close chat panel")
        close_btn.clicked.connect(self._close_assistant_panel)
        header.addWidget(close_btn)

        clear_btn = self._small_icon_button("trash", "Clear conversation history")
        clear_btn.clicked.connect(self.clear_chat)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        self.session_actions = QListWidget()
        session_actions = self.session_actions
        session_actions.setObjectName("sessionActions")
        session_actions.setFixedHeight(38)
        session_actions.setFlow(QListWidget.Flow.LeftToRight)
        session_actions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        session_actions.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for text, icon, callback in (
            ("New session", "plus", self.new_session),
            ("Open file", "file", self.open_dataset),
            ("Workspace guide", "book", self._show_guide),
            ("View changes", "check", self._show_changes),
        ):
            item = QListWidgetItem(make_icon(icon, DarkTheme.TEXT_MUTED, 15), text)
            item.setData(Qt.ItemDataRole.UserRole, text)
            session_actions.addItem(item)
        session_actions.itemClicked.connect(
            lambda item: self._assistant_action(item.text())
        )
        layout.addWidget(session_actions)

        self.assistant_divider = QFrame()
        self.assistant_divider.setFrameShape(QFrame.Shape.HLine)
        self.assistant_divider.setFixedHeight(1)
        layout.addWidget(self.assistant_divider)

        conversation_label = QLabel("Conversation")
        conversation_label.setObjectName("sectionLabel")
        layout.addWidget(conversation_label)

        self.chat_view = ChatView(self)
        self.chat_view.setMinimumHeight(180)
        self.chat_view.suggested_inquiry.connect(self._on_suggested_inquiry)
        self.chat_view.export_requested.connect(self._on_export_requested)
        layout.addWidget(self.chat_view, 1)

        self.assistant_prompt_area = QFrame()
        self.assistant_prompt_area.setObjectName("assistantPromptArea")
        prompt_area = self.assistant_prompt_area
        
        if not getattr(getattr(self, "config", None), 'smoke_test', False):
            prompt_effect = QGraphicsDropShadowEffect(prompt_area)
            prompt_effect.setBlurRadius(20)
            prompt_effect.setColor(QColor(0, 0, 0, 30))
            prompt_effect.setOffset(0, 4)
            prompt_area.setGraphicsEffect(prompt_effect)

        prompt_layout = QHBoxLayout(prompt_area)
        prompt_layout.setContentsMargins(14, 12, 12, 12)
        prompt_layout.setSpacing(8)
        
        self.assistant_prompt = PromptEdit()
        self.assistant_prompt.setObjectName("assistantPrompt")
        self.assistant_prompt.setPlaceholderText("Ask about your data…")
        self.assistant_prompt.setFixedHeight(48)
        self.assistant_prompt.setStyleSheet("background: transparent; border: none; outline: none; font-size: 13px;")
        self.assistant_prompt.send_requested.connect(
            lambda: self._send_prompt(self.assistant_prompt)
        )
        prompt_layout.addWidget(self.assistant_prompt, 1)

        send_layout = QVBoxLayout()
        send_layout.addStretch()
        self.web_toggle = QToolButton()
        self.web_toggle.setObjectName("webToggleButton")
        self.web_toggle.setText("Web")
        self.web_toggle.setCheckable(True)
        self.web_toggle.setChecked(self.settings.web_grounding)
        self.web_toggle.setToolTip(
            "Live web grounding: search the internet for factual context before answering"
        )
        self.web_toggle.setFixedSize(36, 22)
        self.web_toggle.setStyleSheet(f"""
            QToolButton {{
                background: rgba(255,255,255,0.05);
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 11px;
                color: {DarkTheme.TEXT_MUTED};
                font-size: 9px; font-weight: 700; letter-spacing: 0.4px;
            }}
            QToolButton:checked {{
                background: rgba(16, 185, 129, 0.16);
                border: 1px solid rgba(16, 185, 129, 0.45);
                color: {DarkTheme.SUCCESS};
            }}
        """)
        send_layout.addWidget(self.web_toggle)
        self.assistant_send = QToolButton()
        self.assistant_send.setObjectName("primaryButton")
        self.assistant_send.setIcon(make_icon("send", "#ffffff", 16))
        self.assistant_send.setToolTip("Send prompt (Enter)")
        self.assistant_send.setFixedSize(36, 36)
        self.assistant_send.setStyleSheet(f"""
            QToolButton {{
                background: {DarkTheme.ACCENT};
                border-radius: 18px;
            }}
            QToolButton:hover {{
                background: #5a73e6;
            }}
        """)
        self.assistant_send.clicked.connect(lambda: self._send_prompt(self.assistant_prompt))
        send_layout.addWidget(self.assistant_send)
        prompt_layout.addLayout(send_layout)
        
        layout.addWidget(prompt_area)
        self.assistant_panel = panel
        self._refresh_welcome_and_assistant_styles()
        return panel

    def _close_assistant_panel(self) -> None:
        """Close/hide the AI Assistant panel and keep toggle action state updated."""
        self.toggle_assistant_action.setChecked(False)
        self._toggle_assistant_panel(False)

    def _minimize_chat_panel(self) -> None:
        """Shrink the chat panel to its narrowest usable width."""
        if not self.assistant_panel.isVisible():
            self._toggle_assistant_panel(True)
        sizes = self.splitter.sizes()
        if len(sizes) < 3:
            return
        left_w = sizes[0]
        center_w = sizes[1]
        self.splitter.setSizes([left_w, center_w + (sizes[2] - 300), 300])
        self._set_status("Chat panel minimized")

    def _maximize_chat_panel(self) -> None:
        """Expand the chat panel to its widest allowed width."""
        if not self.assistant_panel.isVisible():
            self._toggle_assistant_panel(True)
        sizes = self.splitter.sizes()
        if len(sizes) < 3:
            return
        total = sum(sizes)
        left_w = sizes[0]
        target = 560
        center_w = max(420, total - left_w - target)
        self.splitter.setSizes([left_w, center_w, total - left_w - center_w])
        self._set_status("Chat panel maximized")

    def _small_icon_button(self, icon: str, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("iconButton")
        button.setIcon(make_icon(icon, DarkTheme.TEXT_MUTED, 16))
        button.setToolTip(tooltip)
        button.setFixedSize(26, 26)
        return button

    def _build_status_bar(self) -> None:
        status = QStatusBar()
        status.setObjectName("statusBar")
        status.setStyleSheet(f"QStatusBar {{ background: {DarkTheme.TOP_BAR}; border-top: 1px solid {DarkTheme.BORDER}; }}")
        self.setStatusBar(status)
        self.server_status_label = QLabel("Checking server...")
        self.server_status_label.setObjectName("hintLabel")
        status.addPermanentWidget(self.server_status_label)
        self.local_status = QLabel("Local storage ready")
        self.local_status.setObjectName("hintLabel")
        status.addPermanentWidget(self.local_status)
        self.profile_progress = QProgressBar()
        self.profile_progress.setRange(0, 0)
        self.profile_progress.setTextVisible(False)
        self.profile_progress.setFixedWidth(120)
        self.profile_progress.setFixedHeight(3)
        self.profile_progress.setStyleSheet(f"QProgressBar {{ background: rgba(255,255,255,0.1); border: none; }} QProgressBar::chunk {{ background: {DarkTheme.ACCENT}; }}")
        self.profile_progress.setVisible(False)
        status.addPermanentWidget(self.profile_progress)


    # ------------------------------------------------------------------
    # Project and dataset actions
    # ------------------------------------------------------------------
    def _load_projects(self, select_id: Optional[str] = None) -> None:
        try:
            projects = self.store.list_projects()
        except Exception as exc:
            LOGGER.exception("Could not load local projects")
            projects = []
            self._set_status(f"Workspace unavailable: {exc}")
        self._populate_project_list(projects, select_id=select_id)
        self._update_recent_projects(projects)

    def _populate_project_list(
        self, projects: list[dict[str, Any]], select_id: Optional[str] = None
    ) -> None:
        if not hasattr(self, "project_list"):
            return
        query = self.project_search.text().strip() if hasattr(self, "project_search") else ""
        if query:
            lowered = query.lower()
            projects = [
                project
                for project in projects
                if lowered in str(project.get("name", "")).lower()
                or lowered in str(project.get("description", "")).lower()
            ]
        self.project_list.blockSignals(True)
        self.project_list.clear()
        for project in projects:
            item = QListWidgetItem(
                make_icon("folder", DarkTheme.TEXT_MUTED, 18),
                str(project.get("name", "Untitled project")),
            )
            item.setData(Qt.ItemDataRole.UserRole, str(project.get("id", "")))
            item.setToolTip(str(project.get("description", "")))
            self.project_list.addItem(item)
            if select_id and str(project.get("id")) == str(select_id):
                self.project_list.setCurrentItem(item)
        self.project_list.blockSignals(False)
        self.project_count_label.setText(f"{len(projects)} project{'s' if len(projects) != 1 else ''}")
        if select_id:
            selected = self.project_list.currentItem()
            if selected is not None and str(selected.data(Qt.ItemDataRole.UserRole)) == str(select_id):
                # Signals are blocked while repopulating, so keep the model in
                # sync explicitly.  This also makes store refreshes safe when
                # called from a worker callback.
                self.current_project_id = str(select_id)
            else:
                self.current_project_id = None
                if hasattr(self, "center_stack"):
                    self.center_stack.setCurrentWidget(self.welcome_page)

    def _filter_projects(self, text: str) -> None:
        self._load_projects(select_id=self.current_project_id)

    def _project_selection_changed(
        self, current: Optional[QListWidgetItem], _previous: Optional[QListWidgetItem]
    ) -> None:
        if current is None:
            self.current_project_id = None
            if hasattr(self, "center_stack"):
                self.center_stack.setCurrentWidget(self.welcome_page)
            return
        self.current_project_id = str(current.data(Qt.ItemDataRole.UserRole))
        self._render_project(self.current_project_id)
        self.center_stack.setCurrentWidget(self.project_page)

    def _show_project_menu(self, position: Any) -> None:
        item = self.project_list.itemAt(position)
        if item is None:
            return
        self.project_list.setCurrentItem(item)
        project_id = str(item.data(Qt.ItemDataRole.UserRole))
        menu = QMenu(self)
        open_action = menu.addAction(make_icon("folder", DarkTheme.TEXT_MUTED, 16), "Open project")
        rename_action = menu.addAction(make_icon("settings", DarkTheme.TEXT_MUTED, 16), "Rename project")
        menu.addSeparator()
        delete_action = menu.addAction(make_icon("close", "#f26d7d", 16), "Delete project")
        chosen = menu.exec(self.project_list.viewport().mapToGlobal(position))
        if chosen is open_action:
            self.current_project_id = project_id
            self._render_project(project_id)
            self.center_stack.setCurrentWidget(self.project_page)
        elif chosen is rename_action:
            project = self.store.get_project(project_id)
            if not project:
                return
            new_name, accepted = QInputDialog.getText(
                self, "Rename project", "Project name", text=str(project.get("name", ""))
            )
            if accepted and new_name.strip():
                try:
                    self.store.update_project(project_id, {"name": new_name})
                    self._load_projects(select_id=project_id)
                    self._set_status("Project renamed")
                except WorkspaceError as exc:
                    QMessageBox.warning(self, "Could not rename project", str(exc))
        elif chosen is delete_action:
            project = self.store.get_project(project_id)
            name = str((project or {}).get("name", "this project"))
            if self.settings.confirm_delete:
                answer = QMessageBox.question(
                    self,
                    "Delete project",
                    f"Delete ‘{name}’ and its local dataset metadata?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self.store.delete_project(project_id)
            if self.current_project_id == project_id:
                self.current_project_id = None
                self.center_stack.setCurrentWidget(self.welcome_page)
            self._load_projects()
            self._set_status("Project deleted")

    def _update_recent_projects(self, projects: list[dict[str, Any]]) -> None:
        if not hasattr(self, "sessions_list"):
            return
        self.sessions_list.clear()
        if not projects:
            item = QListWidgetItem("No recent sessions")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.sessions_list.addItem(item)
            return
        for project in projects[:5]:  # Show last 5 projects as recent sessions
            name = str(project.get("name", "Untitled project"))
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, project.get("id"))
            self.sessions_list.addItem(item)

    def _session_clicked(self, item: QListWidgetItem) -> None:
        """Handle clicking on a recent session in the left panel."""
        project_id = item.data(Qt.ItemDataRole.UserRole)
        if project_id:
            self.current_project_id = project_id
            self._render_project(project_id)
            self.center_stack.setCurrentWidget(self.project_page)

    def _focus_project_list(self) -> None:
        self.left_panel.setVisible(True)
        self.toggle_left_action.setChecked(True)
        self.project_search.setFocus()

    def create_project(self) -> None:
        dialog = CreateProjectDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, description = dialog.values()
        try:
            project = self.store.create_project(name, description)
        except WorkspaceError as exc:
            QMessageBox.warning(self, "Could not create project", str(exc))
            return
        self._load_projects(select_id=str(project["id"]))
        self.current_project_id = str(project["id"])
        self._render_project(self.current_project_id)
        self.center_stack.setCurrentWidget(self.project_page)
        self._set_status(f"Created project · {name}")

    def _selected_project(self) -> Optional[dict[str, Any]]:
        if not self.current_project_id:
            return None
        try:
            return self.store.get_project(self.current_project_id)
        except Exception:
            return None

    def dragEnterEvent(self, event: Any) -> None:
        mime = event.mimeData()
        if mime is not None and mime.hasUrls():
            event.acceptProposedAction()
            self._set_status("Drop a CSV, TSV, or Excel file to profile it")

    def dropEvent(self, event: Any) -> None:
        if not self._check_auth_gate():
            event.ignore()
            return
        mime = event.mimeData()
        if mime is None or not mime.hasUrls():
            return
        for url in mime.urls():
            path = url.toLocalFile()
            if path:
                if not self.current_project_id:
                    self.create_project()
                if self.current_project_id and self._profile_thread is None:
                    self._start_profiling(path)
                event.acceptProposedAction()
                return

    def open_dataset(self) -> None:
        if not self._check_auth_gate():
            return
        if not self.current_project_id:
            QMessageBox.information(
                self,
                "Choose a project first",
                "Create or select a project before importing a dataset.",
            )
            self.create_project()
            return
        if self._profile_thread is not None:
            self._set_status("A dataset is already being profiled…")
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open dataset",
            str(Path.home()),
            "Datasets (*.csv *.tsv *.xlsx *.xlsm *.xls);;CSV (*.csv);;TSV (*.tsv);;Excel (*.xlsx *.xlsm *.xls)",
        )
        if not path:
            return
        self._start_profiling(path)

    def _start_profiling(self, path: str) -> None:
        if not self._check_auth_gate():
            return
        if not self.current_project_id:
            return
        self._profiling_project_id = self.current_project_id
        self.profile_progress.setVisible(True)
        self._set_status("Profiling dataset locally…")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        thread = QThread(self)
        worker = ProfileWorker(
            path,
            max_size_mb=max(1, int(self.config.max_upload_size_mb)),
        )
        # A QObject with a parent cannot be moved to another thread.  The
        # worker must be parentless before moveToThread(); the Python
        # reference below keeps it alive until the thread finishes.
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._profile_finished)
        worker.failed.connect(self._profile_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_profile_thread)
        self._profile_thread = thread
        self._profile_worker = worker
        thread.start()

    def _clear_profile_thread(self) -> None:
        self._profile_thread = None
        self._profile_worker = None
        self._profiling_project_id = None
        self.profile_progress.setVisible(False)
        QApplication.restoreOverrideCursor()

    def _profile_finished(self, dataset: dict[str, Any]) -> None:
        project_id = self._profiling_project_id or self.current_project_id
        if not project_id:
            return
        try:
            project = self.store.attach_dataset(project_id, dataset)
        except WorkspaceError as exc:
            QMessageBox.warning(self, "Could not attach dataset", str(exc))
            return
        self._load_projects(select_id=str(project["id"]))
        self.current_project_id = str(project["id"])
        self._render_project(self.current_project_id)
        self.center_stack.setCurrentWidget(self.project_page)
        self._set_status(
            f"Profiled {dataset.get('filename', 'dataset')} · {_format_dataset_rows(dataset)} rows"
        )
        # Compile OKF Knowledge Dossiers
        okf_info = self.companion.ensure_okf_compiled(project)
        okf_count = len(okf_info.get("dossiers", [])) if okf_info else 6
        
        note = "\n\nNote: the preview is capped, so use the full backend profile for complete metrics." if dataset.get("truncated") else ""
        self._append_chat(
            "assistant",
            f"Dataset profiled\n\n"
            f"Profile ready for {dataset.get('filename', 'dataset')}. "
            f"I profiled {_format_dataset_rows(dataset)} rows and {dataset.get('column_count', 0):,} columns. "
            f"Missing values: {dataset.get('missing_percentage', 0):.1f}%.\n\n"
            f"{okf_count} knowledge dossiers compiled for this dataset "
            f"(data quality, problem type, preprocessing, model notes, pitfalls).\n\n"
            f"Ask me what to check first, which model fits, or how to clean the data."
            + note,
        )
        if hasattr(self, "_toggle_assistant_panel"):
            self._toggle_assistant_panel(True)

    def _profile_failed(self, message: str) -> None:
        self._set_status("Dataset profiling failed")
        QMessageBox.warning(self, "Could not read dataset", message)

    # ------------------------------------------------------------------
    # Project rendering
    # ------------------------------------------------------------------
    def _render_project(self, project_id: Optional[str]) -> None:
        if not project_id:
            return
        project = self._selected_project()
        if not project:
            return
        
        # Add to navigation history
        self._add_to_navigation_history(project_id)
        
        dataset = project.get("dataset") or {}
        if dataset:
            self.companion.ensure_okf_compiled(project)
        self.project_title.setText(str(project.get("name", "Untitled project")))
        description = str(project.get("description", "")).strip()
        self.project_description.setText(description or "No description yet.")
        self.project_status.setText(str(project.get("status", "active")))
        self._set_metric("rows", _format_dataset_rows(dataset))
        self._set_metric("columns", f"{int(dataset.get('column_count', 0)):,}")
        self._set_metric("missing", f"{float(dataset.get('missing_percentage', 0)):.1f}%")
        self._set_metric("duplicates", f"{float(dataset.get('duplicate_percentage', 0)):.1f}%")
        if dataset:
            self.dataset_title.setText(str(dataset.get("filename", "Dataset")))
            if hasattr(self, "dataset_status_pill"):
                self.dataset_status_pill.setText("Ready for analysis")
                self.dataset_status_pill.setStyleSheet(f"""
                    background: rgba(16, 185, 129, 0.12);
                    color: {DarkTheme.SUCCESS};
                    border: 1px solid rgba(16, 185, 129, 0.3);
                    border-radius: 10px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-weight: 700;
                    letter-spacing: 0.6px;
                """)
            self.dataset_meta.setText(
                f"{_format_bytes(dataset.get('file_size', 0))} · {dataset.get('file_type', '')}"
            )
            preview_note = (
                " · preview capped at 100,000 rows"
                if dataset.get("truncated")
                else ""
            )
            self.dataset_note.setText(
                f"{dataset.get('numerical_count', 0)} numerical · "
                f"{dataset.get('categorical_count', 0)} categorical · "
                f"{dataset.get('datetime_count', 0)} datetime{preview_note}"
            )
            self._populate_columns(dataset.get("columns", []))
            self.checklist_label.setText(
                "Next: confirm the target, inspect missingness, and ask the assistant for a grounded explanation."
            )
        else:
            self.dataset_title.setText("No dataset attached")
            if hasattr(self, "dataset_status_pill"):
                self.dataset_status_pill.setText("No dataset")
                self.dataset_status_pill.setStyleSheet(f"""
                    background: rgba(148, 151, 161, 0.12);
                    color: {DarkTheme.TEXT_MUTED};
                    border: 1px solid rgba(148, 151, 161, 0.28);
                    border-radius: 10px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-weight: 700;
                    letter-spacing: 0.6px;
                """)
            self.dataset_meta.setText("")
            self.dataset_note.setText("Import a CSV, TSV, or Excel file to see a deterministic profile.")
            self._populate_columns([])
            self.checklist_label.setText(
                "Create a project, import a dataset, then ask a question in the assistant panel."
            )
        self.center_stack.setCurrentWidget(self.project_page)
        self._set_status(f"Viewing project: {project.get('name')}")

    def _add_to_navigation_history(self, location: str) -> None:
        """Add a location to navigation history and update button states."""
        # If we're not at the end of history, truncate forward history
        if self._navigation_index < len(self._navigation_history) - 1:
            self._navigation_history = self._navigation_history[:self._navigation_index + 1]
        
        # Don't add duplicate consecutive entries
        if self._navigation_history and self._navigation_history[-1] == location:
            return
        
        self._navigation_history.append(location)
        self._navigation_index = len(self._navigation_history) - 1
        self._update_navigation_buttons()

    def _go_back(self) -> None:
        """Navigate back in history or return to Welcome page."""
        if self._navigation_index > 0:
            self._navigation_index -= 1
            location = self._navigation_history[self._navigation_index]
            if location == "welcome":
                self.center_stack.setCurrentWidget(self.welcome_page)
                self.current_project_id = None
                self._clear_selection()
            else:
                self._render_project_direct(location)
            self._update_navigation_buttons()
            self._set_status("Navigated back")
        elif hasattr(self, "center_stack") and self.center_stack.currentWidget() != self.welcome_page:
            self.center_stack.setCurrentWidget(self.welcome_page)
            self.current_project_id = None
            self._clear_selection()
            self._add_to_navigation_history("welcome")
            self._set_status("Navigated back to Welcome")
        else:
            self._set_status("Already at home view")

    def _go_forward(self) -> None:
        """Navigate forward in history or into active/recent project."""
        if self._navigation_index < len(self._navigation_history) - 1:
            self._navigation_index += 1
            location = self._navigation_history[self._navigation_index]
            if location == "welcome":
                self.center_stack.setCurrentWidget(self.welcome_page)
                self.current_project_id = None
                self._clear_selection()
            else:
                self._render_project_direct(location)
            self._update_navigation_buttons()
            self._set_status("Navigated forward")
        elif hasattr(self, "center_stack") and self.center_stack.currentWidget() == self.welcome_page:
            target_id = self.current_project_id
            if not target_id:
                projects = self.store.list_projects()
                if projects:
                    target_id = str(projects[0].get("id"))
            if target_id:
                self._render_project_direct(target_id)
                self._add_to_navigation_history(target_id)
                self._set_status("Navigated forward to project")
            else:
                self._set_status("No projects to navigate forward to")
        else:
            self._set_status("Already at latest view")

    def _render_project_direct(self, project_id: str) -> None:
        """Render a project without adding to history (for navigation)."""
        if not project_id:
            return
        project = self.store.get_project(project_id)
        if not project:
            return
        self.current_project_id = project_id
        if hasattr(self, "project_list"):
            self.project_list.blockSignals(True)
            for i in range(self.project_list.count()):
                item = self.project_list.item(i)
                if item and str(item.data(Qt.ItemDataRole.UserRole)) == str(project_id):
                    self.project_list.setCurrentItem(item)
                    break
            self.project_list.blockSignals(False)

        dataset = project.get("dataset") or {}
        self.project_title.setText(str(project.get("name", "Untitled project")))
        description = str(project.get("description", "")).strip()
        self.project_description.setText(description or "No description yet.")
        self.project_status.setText(str(project.get("status", "active")))
        self._set_metric("rows", _format_dataset_rows(dataset))
        self._set_metric("columns", f"{int(dataset.get('column_count', 0)):,}")
        self._set_metric("missing", f"{float(dataset.get('missing_percentage', 0)):.1f}%")
        self._set_metric("duplicates", f"{float(dataset.get('duplicate_percentage', 0)):.1f}%")
        if dataset:
            self.dataset_title.setText(str(dataset.get("filename", "Dataset")))
            if hasattr(self, "dataset_status_pill"):
                self.dataset_status_pill.setText("Ready for analysis")
                self.dataset_status_pill.setStyleSheet(f"""
                    background: rgba(16, 185, 129, 0.12);
                    color: {DarkTheme.SUCCESS};
                    border: 1px solid rgba(16, 185, 129, 0.3);
                    border-radius: 10px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-weight: 700;
                    letter-spacing: 0.6px;
                """)
            self.dataset_meta.setText(
                f"{_format_bytes(dataset.get('file_size', 0))} · {dataset.get('file_type', '')}"
            )
            preview_note = (
                " · preview capped at 100,000 rows"
                if dataset.get("truncated")
                else ""
            )
            self.dataset_note.setText(
                f"{dataset.get('numerical_count', 0)} numerical · "
                f"{dataset.get('categorical_count', 0)} categorical · "
                f"{dataset.get('datetime_count', 0)} datetime{preview_note}"
            )
            self._populate_columns(dataset.get("columns", []))
            self.checklist_label.setText(
                "Next: confirm the target, inspect missingness, and ask the assistant for a grounded explanation."
            )
        else:
            self.dataset_title.setText("No dataset attached")
            if hasattr(self, "dataset_status_pill"):
                self.dataset_status_pill.setText("No dataset")
                self.dataset_status_pill.setStyleSheet(f"""
                    background: rgba(148, 151, 161, 0.12);
                    color: {DarkTheme.TEXT_MUTED};
                    border: 1px solid rgba(148, 151, 161, 0.28);
                    border-radius: 10px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-weight: 700;
                    letter-spacing: 0.6px;
                """)
            self.dataset_meta.setText("")
            self.dataset_note.setText("Import a CSV, TSV, or Excel file to see a deterministic profile.")
            self._populate_columns([])
            self.checklist_label.setText(
                "Create a project, import a dataset, then ask a question in the assistant panel."
            )
        self.center_stack.setCurrentWidget(self.project_page)
        self._set_status(f"Viewing project: {project.get('name')}")

    def _update_navigation_buttons(self) -> None:
        """Update back/forward button states based on history and views."""
        on_welcome = (hasattr(self, "center_stack") and self.center_stack.currentWidget() == self.welcome_page)
        has_projects = bool(self.store.list_projects())
        can_go_back = (self._navigation_index > 0) or (not on_welcome)
        can_go_forward = (self._navigation_index < len(self._navigation_history) - 1) or (on_welcome and has_projects)
        self.ide_topbar.set_navigation_state(can_go_back, can_go_forward)

    def _set_metric(self, key: str, value: str) -> None:
        if key in self.metric_cards:
            self.metric_cards[key][1].setText(value)

    def _populate_columns(self, columns: list[dict[str, Any]]) -> None:
        self.project_table.setRowCount(len(columns))
        for row, column in enumerate(columns):
            name = str(column.get("name", ""))
            raw_type = str(column.get("inferred_type", "—")).upper()
            missing_pct = float(column.get("missing_percentage", 0))
            unique_cnt = int(column.get("unique_count", 0))
            samples = ", ".join(str(value) for value in column.get("sample_values", [])[:3]) or "—"

            if missing_pct == 0:
                missing_str = "0.0% (complete)"
            elif missing_pct < 10:
                missing_str = f"{missing_pct:.1f}% (minor gaps)"
            else:
                missing_str = f"{missing_pct:.1f}% (needs review)"

            item_name = QTableWidgetItem(name)
            item_type = QTableWidgetItem(f" {raw_type} ")
            item_missing = QTableWidgetItem(missing_str)
            item_unique = QTableWidgetItem(f"{unique_cnt:,}")
            item_samples = QTableWidgetItem(samples)

            if missing_pct > 15:
                item_missing.setForeground(QColor(DarkTheme.WARNING))
            elif missing_pct == 0:
                item_missing.setForeground(QColor(DarkTheme.SUCCESS))

            if "NUM" in raw_type or "FLOAT" in raw_type or "INT" in raw_type:
                item_type.setForeground(QColor(DarkTheme.INFO))
            elif "CAT" in raw_type or "STR" in raw_type:
                item_type.setForeground(QColor("#a78bfa"))
            elif "DATE" in raw_type or "TIME" in raw_type:
                item_type.setForeground(QColor(DarkTheme.WARNING))

            self.project_table.setItem(row, 0, item_name)
            self.project_table.setItem(row, 1, item_type)
            self.project_table.setItem(row, 2, item_missing)
            self.project_table.setItem(row, 3, item_unique)
            self.project_table.setItem(row, 4, item_samples)

        self.project_table.resizeRowsToContents()


    # ------------------------------------------------------------------
    # Assistant and session actions
    # ------------------------------------------------------------------
    def _run_local_review(self) -> None:
        """Run a deterministic, local decision-support review."""
        project = self._selected_project()
        dataset = (project or {}).get("dataset") or {}
        if not dataset:
            self._append_chat(
                "assistant",
                "I need a dataset before running a review. Open a CSV, TSV, or Excel file first.",
            )
            return
        columns = list(dataset.get("columns", []))
        high_missing = sorted(
            (column for column in columns if float(column.get("missing_percentage", 0)) >= 20),
            key=lambda column: float(column.get("missing_percentage", 0)),
            reverse=True,
        )
        duplicate_pct = float(dataset.get("duplicate_percentage", 0))
        lines = [
            f"Local review for {dataset.get('filename', 'dataset')}:",
            f"• {_format_dataset_rows(dataset)} rows and {dataset.get('column_count', 0):,} columns",
            f"• Missing cells: {dataset.get('missing_count', 0):,} ({dataset.get('missing_percentage', 0):.1f}%)",
            f"• Duplicate rows: {duplicate_pct:.1f}%",
        ]
        if high_missing:
            names = ", ".join(
                f"{column.get('name', '')} ({float(column.get('missing_percentage', 0)):.0f}%)"
                for column in high_missing[:3]
            )
            lines.append(f"• Review first: {names}")
        else:
            lines.append("• No column crosses the 20% missingness review threshold.")
        if duplicate_pct > 5:
            lines.append("• Check whether duplicate records are repeated events or accidental copies.")
        lines.append("Next: confirm the business target, then choose a transparent baseline and evaluation plan.")
        self._append_chat("assistant", "\n".join(lines))
        self.checklist_label.setText(
            "Local review complete. Confirm the target and document any exclusions before proceeding."
        )
        self._set_status("Local quality review complete")

    def _assistant_action(self, text: str) -> None:
        if text == "New session":
            self.new_session()
        elif text == "Open file":
            self.open_dataset()
        elif text == "Workspace guide":
            self._show_guide()
        elif text == "View changes":
            self._show_changes()

    def _show_welcome(self) -> None:
        """Show the empty-session view without clearing local projects."""
        self.center_stack.setCurrentWidget(self.welcome_page)
        self._add_to_navigation_history("welcome")

    # ------------------------------------------------------------------
    # GenData Extension
    # ------------------------------------------------------------------

    def _build_gendata_page(self) -> GenDataView:
        """Build the GenData split-screen extension page."""
        view = GenDataView()
        view.analyze_requested.connect(self._gendata_analyze_bridge)
        return view

    def _build_bi_studio_page(self) -> BIStudioView:
        """Build the on-device interactive BI Studio side-application."""
        view = BIStudioView()
        view.analyze_requested.connect(self._bi_studio_analyze_bridge)
        return view

    def _show_bi_studio(self) -> None:
        """Navigate to BI Studio and auto-load the active project's dataset."""
        project = self._selected_project() or {}
        dataset = project.get("dataset") or {}
        ds_path = dataset.get("path")
        if ds_path and Path(str(ds_path)).is_file():
            loaded_name = getattr(self.bi_studio_page._session, "name", None)
            if loaded_name != Path(str(ds_path)).name:
                self.bi_studio_page.load_file(ds_path)
        self.center_stack.setCurrentWidget(self.bi_studio_page)
        # Collapse the duplicate global assistant panel so BI Studio has full width.
        if hasattr(self, "assistant_panel") and self.assistant_panel.isVisible():
            self.assistant_panel.setVisible(False)
            if hasattr(self, "toggle_assistant_action"):
                self.toggle_assistant_action.setChecked(False)
        self._add_to_navigation_history("bi_studio")
        self._set_status("Local BI Studio · Interactive Graphs & DataFrame Editor")

    def _bi_studio_analyze_bridge(self, df) -> None:
        """Save the cleaned BI Studio DataFrame to a CSV and profile it in a project."""
        import os
        try:
            tmp_dir = os.path.join(self.config.data_directory, "_bi_studio_temp")
            os.makedirs(tmp_dir, exist_ok=True)
            tmp_path = os.path.join(tmp_dir, "bi_studio_clean.csv")
            df.to_csv(tmp_path, index=False)

            project = self.store.create_project("BI Studio Clean Data", "Cleaned in Local BI Studio")
            project_id = str(project["id"])
            self.current_project_id = project_id
            self._load_projects(select_id=project_id)
            self.center_stack.setCurrentWidget(self.project_page)
            self._add_to_navigation_history("project")
            self._start_profiling(tmp_path)
            self._set_status("Profiling cleaned BI Studio dataset in DataMentor AI...")
        except Exception as exc:
            QMessageBox.critical(self, "Bridge Error", f"Could not analyze dataset: {exc}")

    def _show_gendata(self) -> None:
        """Navigate to the GenData extension view."""
        self.center_stack.setCurrentWidget(self.gendata_page)
        self._add_to_navigation_history("gendata")
        self._set_status("GenData Studio · AI Synthetic Data Generator")

    def _gendata_analyze_bridge(self, df) -> None:
        """Bridge: take GenData DataFrame → create a temporary project → profile it."""
        import tempfile, os
        try:
            # Save to a temporary CSV
            tmp_dir = os.path.join(self.config.data_directory, "_gendata_temp")
            os.makedirs(tmp_dir, exist_ok=True)
            tmp_path = os.path.join(tmp_dir, "gendata_export.csv")
            df.to_csv(tmp_path, index=False)

            # Create a project from this file
            project_id = self.store.create_project("GenData Export", tmp_path)
            self.current_project_id = project_id
            self._load_projects(select_id=project_id)
            self._render_project(project_id)
            self.center_stack.setCurrentWidget(self.project_page)
            self._add_to_navigation_history("project")
            self._set_status("Analyzing GenData export in DataMentor AI...")
        except Exception as exc:
            QMessageBox.critical(self, "Bridge Error", f"Could not analyze dataset: {exc}")

    def new_session(self) -> None:
        """Start a new session."""
        self._chat_history.clear()
        self.chat_view.clear()
        self.assistant_prompt.clear()
        self.welcome_prompt.clear()
        
        # Clear current project selection
        self.current_project_id = None
        self._clear_selection()
        
        self.center_stack.setCurrentWidget(self.welcome_page)
        self._add_to_navigation_history("welcome")
        
        # Update session tab in chrome (removed - only session tab exists now)
        self._set_status("New local session")

    def clear_chat(self) -> None:
        self._chat_history.clear()
        self.chat_view.clear()
        self._set_status("Conversation cleared")
        if self._agent_available():
            self._clear_server_conversation()

    def _clear_server_conversation(self) -> None:
        """The agent remembers on the server, so clearing has to reach it too."""
        project = self._selected_project() or {}
        self._clear_thread = QThread(self)
        self._clear_worker = ClearHistoryWorker(self.api_client, str(project["server_project_id"]))
        self._clear_worker.moveToThread(self._clear_thread)
        self._clear_thread.started.connect(self._clear_worker.run)
        self._clear_worker.cleared.connect(self._on_server_conversation_cleared)
        self._clear_worker.cleared.connect(self._clear_thread.quit)
        self._clear_worker.cleared.connect(self._clear_worker.deleteLater)
        self._clear_thread.finished.connect(self._clear_history_thread_done)
        self._clear_thread.finished.connect(self._clear_thread.deleteLater)
        self._clear_thread.start()

    def _on_server_conversation_cleared(self, success: bool, message: str) -> None:
        self._set_status("Conversation cleared" if success else f"Local chat cleared · {message}")

    def _clear_history_thread_done(self) -> None:
        self._clear_thread = None
        self._clear_worker = None

    def _send_prompt(self, prompt: QPlainTextEdit) -> None:
        text = prompt.toPlainText().strip()
        if not text:
            return
        prompt.clear()
        if hasattr(self, "_toggle_assistant_panel"):
            self._toggle_assistant_panel(True)
        self._append_chat("user", text)
        self._chat_history.append({"role": "user", "content": text})

        if getattr(self.config, "smoke_test", False):
            self._append_chat("assistant", self._local_response(text))
            self._set_status("Assistant responded · built-in analysis rules")
            return

        self._pending_web_context = None
        if self._agent_available():
            self._send_remote_prompt(text)
        elif self._web_search_wanted(text):
            self._start_web_search(text)
        else:
            self._send_ollama_prompt(text)

    def _agent_available(self) -> bool:
        """The shared agent needs a signed-in server and a project it knows about.

        Without the server-side project id there is nothing to ground an answer
        in, so the local assistant answers instead rather than pretending.
        """
        if not self.is_server_connected or not self.api_client.token:
            return False
        project = self._selected_project() or {}
        return bool(project.get("server_project_id"))

    def _web_search_wanted(self, text: str) -> bool:
        """Live web grounding is opt-out via the Web toggle, skipped for dataset-local questions."""
        toggle = getattr(self, "web_toggle", None)
        if toggle is None or not toggle.isChecked():
            return False
        lowered = text.lower()
        dataset_markers = (
            "my data", "dataset", "column", "csv", "excel", "missing value",
            "model", "feature", "target", "profile", "review",
        )
        return not any(marker in lowered for marker in dataset_markers)

    def _start_web_search(self, text: str) -> None:
        self._pending_web_text = text
        self._set_status("Searching the live web for context...")
        self.chat_view.set_thinking(True)
        self._web_thread = QThread(self)
        self._web_worker = WebSearchWorker(text)
        self._web_worker.moveToThread(self._web_thread)
        self._web_thread.started.connect(self._web_worker.run)
        self._web_worker.search_finished.connect(self._on_web_search_finished)
        self._web_worker.search_finished.connect(self._web_thread.quit)
        self._web_worker.search_finished.connect(self._web_worker.deleteLater)
        self._web_thread.finished.connect(self._clear_web_thread)
        self._web_thread.finished.connect(self._web_thread.deleteLater)
        self._web_thread.start()

    def _on_web_search_finished(self, result: Optional[dict]) -> None:
        self.chat_view.set_thinking(False)
        self._pending_web_context = result if isinstance(result, dict) else None
        if self._pending_web_context:
            self._set_status(f"Web context ready · {self._pending_web_context.get('source', 'web')}")
        self._send_ollama_prompt(self._pending_web_text, self._pending_web_context)

    def _clear_web_thread(self) -> None:
        self._web_thread = None
        self._web_worker = None

    def _web_sources(self) -> tuple[Optional[list[str]], bool]:
        ctx = self._pending_web_context
        if not ctx or not ctx.get("summary"):
            return None, False
        title = str(ctx.get("title") or "live web")
        return [title, str(ctx.get("source", "web"))], True

    def _send_ollama_prompt(self, text: str, web_context: Optional[dict] = None) -> None:
        """Stream prompt reply from local Ollama in a background thread."""
        if self._ollama_thread is not None and self._ollama_thread.isRunning():
            self._append_chat("assistant", "The assistant is still responding. Please wait a moment.")
            return
        
        # Get dataset context
        project = self._selected_project()
        dataset = (project or {}).get("dataset") or {}
        history = list(self._chat_history[:-1][-6:])
        
        self._set_status("Consulting Ollama local LLM...")
        self.chat_view.begin_stream()
        self.chat_view.set_stream_status(f"Thinking ({self.settings.ollama_model})...")
        self._ollama_thread = QThread(self)
        self._ollama_worker = OllamaChatWorker(
            text,
            dataset,
            web_context,
            model=self.settings.ollama_model,
            history=history,
        )
        self._ollama_worker.moveToThread(self._ollama_thread)
        self._ollama_thread.started.connect(self._ollama_worker.run)
        self._ollama_worker.chat_token.connect(self._on_ollama_chat_token)
        self._ollama_worker.chat_received.connect(self._on_ollama_chat_success)
        self._ollama_worker.chat_failed.connect(self._on_ollama_chat_error)
        self._ollama_worker.chat_received.connect(self._ollama_thread.quit)
        self._ollama_worker.chat_failed.connect(self._ollama_thread.quit)
        self._ollama_worker.chat_received.connect(self._ollama_worker.deleteLater)
        self._ollama_worker.chat_failed.connect(self._ollama_worker.deleteLater)
        self._ollama_thread.finished.connect(self._clear_ollama_thread)
        self._ollama_thread.finished.connect(self._ollama_thread.deleteLater)
        self._ollama_thread.start()

    def _on_ollama_chat_token(self, text: str) -> None:
        self.chat_view.set_stream_status("")
        self.chat_view.append_stream(text)
    
    def _on_ollama_chat_success(self, response: str) -> None:
        """Handle successful streamed Ollama response with grounding badge."""
        self.chat_view.end_stream()
        self.chat_view.set_thinking(False)
        sources, web_grounded = self._web_sources()
        project = self._selected_project()
        dataset = (project or {}).get("dataset") or {}
        was_stripped = _LOCAL_NO_MODEL_NOTE in response
        if web_grounded:
            grounded = not was_stripped
            label = "Web sources"
        elif dataset and dataset.get("filename"):
            grounded = not was_stripped
            label = "Local dataset"
            sources = [str(dataset["filename"])]
        else:
            grounded = False
            label = "Local LLM"
        self._append_chat(
            "assistant",
            response,
            sources=sources,
            grounded=grounded,
            grounded_label=label,
        )
        self._pending_web_context = None
        self._set_status("Assistant responded · Ollama local LLM")
    
    def _on_ollama_chat_error(self, error: str) -> None:
        """Handle Ollama error - fall back to server or local."""
        LOGGER.warning("Ollama chat failed: %s", error)
        self.chat_view.end_stream()
        self.chat_view.set_thinking(False)
        
        # Try server if available
        if self._agent_available():
            self._set_status("Ollama unavailable, trying server...")
            self._send_remote_prompt(self._chat_history[-1]["content"])
        else:
            # Fall back to rule-based
            last_user_msg = self._chat_history[-1]["content"] if self._chat_history else ""
            answer = self._local_response(last_user_msg)
            sources, grounded = self._web_sources()
            ctx = self._pending_web_context
            if ctx and ctx.get("summary"):
                answer += f"\n\nLive web: {ctx.get('title', '')} — {ctx.get('summary', '')}"
            self._append_chat("assistant", answer, sources=sources, grounded=grounded,
                              grounded_label="Web sources")
            self._pending_web_context = None
            self._set_status("Assistant responded · built-in analysis rules")
    
    def _clear_ollama_thread(self) -> None:
        """Clean up Ollama thread."""
        self._ollama_thread = None
        self._ollama_worker = None

    def _send_remote_prompt(self, text: str) -> None:
        if self._chat_thread is not None and self._chat_thread.isRunning():
            self._append_chat("assistant", "The server assistant is still responding. Please wait a moment.")
            return
        project = self._selected_project()
        remote_project_id = (project or {}).get("server_project_id")
        if not remote_project_id:
            self._append_chat("assistant", self._local_response(text))
            self._set_status("Answered locally · this project is not on the server yet")
            return
        self._set_status("Consulting DataMentor server...")
        self.chat_view.begin_stream()
        project_id = str(remote_project_id)
        dataset_id = (project or {}).get("server_dataset_id")

        self._pending_remote_text = text
        self._chat_thread = QThread(self)
        self._chat_worker = RemoteChatWorker(self.api_client, project_id, text, dataset_id)
        self._chat_worker.moveToThread(self._chat_thread)
        self._chat_thread.started.connect(self._chat_worker.run)
        self._chat_worker.chat_status.connect(self._on_remote_chat_status)
        self._chat_worker.chat_token.connect(self._on_remote_chat_token)
        self._chat_worker.chat_received.connect(self._on_remote_chat_success)
        self._chat_worker.chat_failed.connect(self._on_remote_chat_error)
        self._chat_worker.chat_received.connect(self._chat_thread.quit)
        self._chat_worker.chat_failed.connect(self._chat_thread.quit)
        self._chat_worker.chat_received.connect(self._chat_worker.deleteLater)
        self._chat_worker.chat_failed.connect(self._chat_worker.deleteLater)
        self._chat_thread.finished.connect(self._clear_chat_thread)
        self._chat_thread.finished.connect(self._chat_thread.deleteLater)
        self._chat_thread.start()

    def _on_remote_chat_status(self, label: str) -> None:
        self.chat_view.set_stream_status(label)
        self._set_status(label)

    def _on_remote_chat_token(self, text: str) -> None:
        self.chat_view.append_stream(text)

    def _on_remote_chat_error(self, error: str) -> None:
        self._on_remote_chat_fallback(self._pending_remote_text, error)

    def _clear_chat_thread(self) -> None:
        self._chat_thread = None
        self._chat_worker = None
        self._pending_remote_text = ""

    def _on_remote_chat_success(self, payload: dict) -> None:
        self.chat_view.set_thinking(False)
        citations = payload.get("citations") or []
        sources = [str(c) for c in citations[:4]] if citations else None
        self._append_chat(
            "assistant",
            str(payload.get("message", "")),
            sources=sources,
            grounded=bool(payload.get("grounded")),
            attachment=payload.get("attachment"),
            chart=payload.get("chart"),
        )
        note = payload.get("chart_note")
        if note and not payload.get("chart"):
            self._append_chat("assistant", str(note))
        self._set_status("Assistant responded · server agent")

    def _on_export_requested(self, attachment: dict) -> None:
        """Save a file the agent generated, asking where to put it first."""
        if self._export_thread is not None and self._export_thread.isRunning():
            self._set_status("A download is already running.")
            return
        filename = str(attachment.get("filename") or "")
        if not filename:
            QMessageBox.warning(self, "Download unavailable", "This file has no name to save under.")
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Save exported file", filename)
        if not destination:
            return

        self._set_status(f"Downloading {filename}...")
        self._export_thread = QThread(self)
        self._export_worker = ExportDownloadWorker(self.api_client, filename, destination)
        self._export_worker.moveToThread(self._export_thread)
        self._export_thread.started.connect(self._export_worker.run)
        self._export_worker.saved.connect(self._on_export_saved)
        self._export_worker.failed.connect(self._on_export_failed)
        self._export_worker.saved.connect(self._export_thread.quit)
        self._export_worker.failed.connect(self._export_thread.quit)
        self._export_worker.saved.connect(self._export_worker.deleteLater)
        self._export_worker.failed.connect(self._export_worker.deleteLater)
        self._export_thread.finished.connect(self._clear_export_thread)
        self._export_thread.finished.connect(self._export_thread.deleteLater)
        self._export_thread.start()

    def _on_export_saved(self, destination: str) -> None:
        self._set_status(f"Saved {Path(destination).name}")

    def _on_export_failed(self, message: str) -> None:
        self._set_status("Download failed")
        QMessageBox.warning(self, "Download failed", message)

    def _clear_export_thread(self) -> None:
        self._export_thread = None
        self._export_worker = None

    def _on_remote_chat_fallback(self, original_text: str, err: str) -> None:
        self.chat_view.set_thinking(False)
        fallback = self._local_response(original_text)
        self._append_chat(
            "assistant",
            f"{fallback}\n\n[Answered from local rules — {err}]",
        )
        self._set_status(f"Server chat fallback: {err}")

    def _run_remote_analysis(self) -> None:
        project = self._selected_project()
        if not project:
            QMessageBox.information(self, "No project selected", "Please open or create a project first.")
            return
        dataset = project.get("dataset")
        if not dataset:
            QMessageBox.information(self, "No dataset attached", "Please open a CSV or Excel dataset first.")
            return
        if not self.is_server_connected or not self.api_client.token:
            reason = (
                "The backend server is offline or unreachable."
                if not self.is_server_connected
                else "You are not signed in to the backend server."
            )
            ans = QMessageBox.question(
                self,
                "Server action unavailable",
                f"{reason}\n\nWould you like to open Server Settings to configure or test the connection?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if ans == QMessageBox.StandardButton.Yes:
                self._show_server_settings()
            return

        dataset_path = dataset.get("path")
        if not dataset_path or not Path(dataset_path).is_file():
            QMessageBox.warning(self, "Dataset file missing", f"Could not locate dataset on disk: {dataset_path}")
            return

        self._set_status("Uploading dataset to server for decision analysis...")
        self.profile_progress.setVisible(True)
        thread = QThread(self)
        worker = RemoteAnalysisWorker(self.api_client, project, str(dataset_path))
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.submitted.connect(self._on_remote_analysis_submitted)
        worker.submitted.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_remote_analysis_thread)
        self._remote_analysis_thread = thread
        self._remote_analysis_worker = worker
        thread.start()

    def _on_remote_analysis_submitted(
        self, success: bool, message: str, mapping: dict[str, Any]
    ) -> None:
        if mapping and self.current_project_id:
            try:
                self.store.update_project(self.current_project_id, mapping)
                self._load_projects(select_id=self.current_project_id)
            except WorkspaceError as exc:
                self._set_status(f"Server analysis queued; local mapping failed: {exc}")
        self.profile_progress.setVisible(False)
        if success:
            self._set_status("Server decision analysis queued")
            self._append_chat(
                "assistant",
                "Server decision analysis queued:\n"
                "Dataset sent to the backend pipeline. Quality, target detection, preprocessing, "
                "recommendation, and sensitivity engines are processing asynchronously.",
            )
            self._set_status("Server analysis queued · refresh the result when ready")
        else:
            self._set_status("Server analysis failed to start")
            QMessageBox.warning(self, "Server Analysis Error", message)

    def _refresh_remote_analysis(self) -> None:
        project = self._selected_project()
        dataset_id = (project or {}).get("server_dataset_id")
        if not dataset_id or not self.api_client.token:
            QMessageBox.information(
                self,
                "No server result",
                "Run the server analysis first and make sure you are signed in to the backend.",
            )
            return
        if self._remote_result_thread is not None and self._remote_result_thread.isRunning():
            return
        self._set_status("Fetching server analysis result…")
        thread = QThread(self)
        worker = RemoteResultWorker(self.api_client, str(dataset_id))
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result_ready.connect(self._on_remote_result)
        worker.result_ready.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_remote_result_thread)
        self._remote_result_thread = thread
        self._remote_result_worker = worker
        thread.start()

    def _on_remote_result(self, success: bool, data: dict[str, Any], message: str) -> None:
        if not success:
            self._set_status("Server result not ready")
            self._append_chat("assistant", f"Server result unavailable: {message}")
            return
        target = data.get("target_column") or data.get("suggested_target") or "not confirmed"
        problem = data.get("problem_type") or "not classified"
        recommendations = data.get("recommendations") or []
        recommendation_text = ""
        if recommendations:
            first = recommendations[0]
            if isinstance(first, dict):
                name = first.get("name") or first.get("algorithm") or "a baseline"
            else:
                name = str(first)
            recommendation_text = f" Top recommendation: {name}."
        self._append_chat(
            "assistant",
            "Server analysis result\n"
            f"Target: {target}\n"
            f"Problem type: {problem}."
            f"{recommendation_text}",
        )
        self._set_status("Server analysis result loaded")

    def _clear_remote_result_thread(self) -> None:
        self._remote_result_thread = None
        self._remote_result_worker = None

    def _clear_remote_analysis_thread(self) -> None:
        self._remote_analysis_thread = None
        self._remote_analysis_worker = None
        self.profile_progress.setVisible(False)

    def _check_server_health(self) -> None:
        """Probe the server in background thread without blocking the GUI."""
        if self._health_thread is not None and self._health_thread.isRunning():
            return
        self._health_thread = QThread(self)
        self._health_worker = ServerHealthWorker(self.api_client)
        self._health_worker.moveToThread(self._health_thread)
        self._health_thread.started.connect(self._health_worker.run)
        self._health_worker.health_checked.connect(self._on_server_health_result)
        self._health_worker.health_checked.connect(self._health_thread.quit)
        self._health_worker.health_checked.connect(self._health_worker.deleteLater)
        self._health_thread.finished.connect(self._clear_health_thread)
        self._health_thread.finished.connect(self._health_thread.deleteLater)
        self._health_thread.start()

    def _clear_health_thread(self) -> None:
        self._health_thread = None
        self._health_worker = None

    def _on_server_health_result(self, healthy: bool, data: dict, msg: str) -> None:
        self.is_server_connected = healthy
        if healthy:
            ver = data.get("version", "1.0.0")
            if hasattr(self, "server_status_button"):
                self.server_status_button.setText("Server online")
                self.server_status_button.setStyleSheet(
                    f"color: {DarkTheme.SUCCESS}; font-size: 11px; padding: 3px 8px; "
                    f"border: 1px solid {DarkTheme.SUCCESS}; border-radius: 4px; background: {DarkTheme.INPUT};"
                )
            if hasattr(self, "server_status_label"):
                self.server_status_label.setText(f"Connected (v{ver})")
        else:
            if hasattr(self, "server_status_button"):
                self.server_status_button.setText("Local mode")
                self.server_status_button.setStyleSheet(
                    f"color: {DarkTheme.WARNING}; font-size: 11px; padding: 3px 8px; "
                    f"border: 1px solid {DarkTheme.BORDER}; border-radius: 4px; background: {DarkTheme.INPUT};"
                )
            if hasattr(self, "server_status_label"):
                self.server_status_label.setText("Offline")

    def _show_server_settings(self) -> None:
        dialog = ServerSettingsDialog(self.api_client, self.api_client.base_url, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_url = dialog.server_url()
            if new_url:
                normalized = new_url.rstrip("/")
                self._apply_settings(replace(self.settings, server_url=normalized))

    def _set_theme_mode(self, mode: str) -> None:
        self._apply_settings(replace(self.settings, theme=mode))

    def _show_terminal(self) -> None:
        from app.terminal_dialog import TerminalDialog

        if self._terminal_dialog is None:
            self._terminal_dialog = TerminalDialog(self)
        self._terminal_dialog.show()
        self._terminal_dialog.raise_()
        self._terminal_dialog.activateWindow()

    def _show_editor(self) -> None:
        from app.editor_dialog import CodeEditorDialog

        if self._editor_dialog is None:
            self._editor_dialog = CodeEditorDialog(self)
        self._editor_dialog.show()
        self._editor_dialog.raise_()
        self._editor_dialog.activateWindow()

    def _show_git_status(self) -> None:
        from app.git_dialog import GitStatusDialog

        if self._git_dialog is None:
            repo_root = Path(__file__).resolve().parents[2]
            self._git_dialog = GitStatusDialog(repo_root, self)
        self._git_dialog.show()
        self._git_dialog.raise_()
        self._git_dialog.activateWindow()

    def _clear_terminal(self) -> None:
        if self._terminal_dialog is not None:
            self._terminal_dialog.clear_output()

    def _select_all(self) -> None:
        if hasattr(self, "assistant_prompt") and self.assistant_prompt.hasFocus():
            self.assistant_prompt.selectAll()
        elif hasattr(self, "project_table") and self.project_table.hasFocus():
            self.project_table.selectAll()
        elif hasattr(self, "project_search"):
            self.project_search.selectAll()

    def _clear_selection(self) -> None:
        if hasattr(self, "project_list"):
            self.project_list.clearSelection()
            self.project_list.setCurrentItem(None)
        if hasattr(self, "project_table"):
            self.project_table.clearSelection()

    def _show_settings(self, section: str = "profile") -> None:
        """Open the in-app Account & Settings page inside the center stack."""
        if not isinstance(section, str):
            section = "profile"
        page = self.settings_page
        page.load_settings(self.settings)
        user = self.current_user or {}
        page.set_identity(
            self.is_user_authenticated,
            self.user_email,
            str(user.get("full_name", "")),
        )
        projects = self.store.list_projects()
        datasets = sum(1 for project in projects if project.get("dataset"))
        page.set_workspace_stats(len(projects), datasets)
        page.set_connection(
            self.is_server_connected,
            "Connected" if self.is_server_connected else "Not connected · local mode",
        )
        page.select_section(section)
        self.center_stack.setCurrentWidget(page)

    def _apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings.normalized()
        if hasattr(self, "theme_actions"):
            for mode, action in self.theme_actions.items():
                action.setChecked(mode == self.settings.theme)
        try:
            self.settings_store.save(self.settings)
        except SettingsError as exc:
            QMessageBox.warning(self, "Could not save settings", str(exc))
            return
        previous_server = self.api_client.base_url
        self._apply_settings_to_config(self.settings)
        self.api_client.base_url = self.settings.server_url
        self.api_client.timeout = self.settings.server_timeout
        if previous_server != self.settings.server_url:
            self.api_client.set_token(None)
        app = QApplication.instance()
        if app is not None:
            install_ui_font(app)
            apply_theme(app, self.settings.theme, self.settings.accent_color)
            app.setStyleSheet(self._stylesheet_for_settings())
        self.setStyleSheet(self._stylesheet_for_settings())
        self._refresh_theme_widgets()
        if hasattr(self, "settings_page"):
            self.settings_page.load_settings(self.settings)
        if hasattr(self, "web_toggle"):
            self.web_toggle.setChecked(self.settings.web_grounding)
        self._load_projects(select_id=self.current_project_id)
        self._update_recent_projects(self.store.list_projects())
        if self.settings.auto_connect_server:
            self._check_server_health()
        else:
            self.is_server_connected = False
            self._on_server_health_result(False, {}, "Automatic connection disabled")
        self._set_status("Settings saved")


    def _append_chat(
        self,
        role: str,
        content: str,
        sources: Optional[list[str]] = None,
        grounded: bool = False,
        attachment: Optional[dict] = None,
        chart: Optional[dict] = None,
        grounded_label: str = "Project data used",
    ) -> None:
        grounded = grounded or (role == "assistant" and "Sources: live web search" in content)
        self.chat_view.add_message(role, content, sources=sources, grounded=grounded,
                                   attachment=attachment, chart=chart, grounded_label=grounded_label)

    def _on_suggested_inquiry(self, text: str) -> None:
        """Run a suggested inquiry clicked in the empty chat state."""
        self.assistant_prompt.setPlainText(text)
        self._send_prompt(self.assistant_prompt)


    def _local_response(self, text: str) -> str:
        """Answer from the rule engine using this project profile and dossiers.

        The rule engine writes HTML; every other answer source is already plain
        text, so the conversion happens here and nowhere else.
        """
        project = self._selected_project()
        return _html_to_plain(self.companion.generate_response(text, project, self._chat_history))

    # ------------------------------------------------------------------
    # Layout, dialogs, and authentication compatibility
    # ------------------------------------------------------------------
    def _toggle_left_panel(self, checked: bool) -> None:
        self.left_panel.setVisible(checked)
        if hasattr(self, "toggle_left_action") and self.toggle_left_action.isChecked() != checked:
            self.toggle_left_action.blockSignals(True)
            self.toggle_left_action.setChecked(checked)
            self.toggle_left_action.blockSignals(False)
        if hasattr(self, "ide_topbar") and hasattr(self.ide_topbar, "sidebar_button"):
            from app.theme.icons import make_icon
            icon_color = DarkTheme.TEXT if checked else DarkTheme.TEXT_MUTED
            self.ide_topbar.sidebar_button.setIcon(make_icon("sidebar", icon_color, 16))
            self.ide_topbar.sidebar_button.setToolTip("Hide Projects Sidebar (Ctrl+B)" if checked else "Show Projects Sidebar (Ctrl+B)")
        if checked:
            sizes = self.splitter.sizes()
            right_w = sizes[2] if len(sizes) > 2 else 370
            center_w = max(520, sum(sizes) - 250 - right_w)
            self.splitter.setSizes([250, center_w, right_w])

    def _toggle_assistant_panel(self, checked: bool) -> None:
        self.assistant_panel.setVisible(checked)
        if hasattr(self, "toggle_assistant_action") and self.toggle_assistant_action.isChecked() != checked:
            self.toggle_assistant_action.blockSignals(True)
            self.toggle_assistant_action.setChecked(checked)
            self.toggle_assistant_action.blockSignals(False)
        if hasattr(self, "ide_topbar"):
            self.ide_topbar.agent_button.setChecked(checked)
        if checked:
            sizes = self.splitter.sizes()
            left_w = sizes[0] if len(sizes) > 0 else 250
            center_w = max(520, sum(sizes) - left_w - 370)
            self.splitter.setSizes([left_w, center_w, 370])

    def _reset_layout(self) -> None:
        self.left_panel.setVisible(True)
        self.assistant_panel.setVisible(True)
        self.toggle_left_action.setChecked(True)
        self.toggle_assistant_action.setChecked(True)
        self.splitter.setSizes([250, 820, 370])
        self._set_status("Layout reset")

    def toggle_fullscreen(self) -> None:
        """Toggle between full screen and normal/maximized window state."""
        if self.isFullScreen():
            self.showMaximized()
            self._set_status("Exited full screen (Press F11 for full screen)")
        else:
            self.showFullScreen()
            self._set_status("Full screen mode (Press F11 to exit)")

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About DataMentor AI",
            f"<b>{self.config.app_name}</b> {self.config.app_version}<br><br>"
            "A native PyQt6 workspace for exploring datasets and making transparent data-science decisions.<br><br>"
            "The current client works offline. It does not train machine-learning models.",
        )

    def _show_guide(self) -> None:
        QMessageBox.information(
            self,
            "Workspace guide",
            "1. Create a project.\n2. Import a CSV, TSV, or Excel file.\n"
            "3. Review rows, columns, missingness, and inferred types.\n"
            "4. Ask the local assistant for a grounded explanation.\n\n"
            "Everything is saved in your local DataMentor workspace.",
        )

    def _show_changes(self) -> None:
        project = self._selected_project()
        if not project:
            self._append_chat("assistant", "There are no local changes yet. Create a project or import a dataset to begin.")
            return
        dataset = project.get("dataset")
        if not dataset:
            self._append_chat("assistant", f"Project {project.get('name', '')} has no dataset attached yet.")
        else:
            self._append_chat("assistant", f"Last local change: profiled {dataset.get('filename', 'dataset')}.")

    def _show_data_folder(self) -> None:
        path = Path(self.config.data_directory)
        try:
            path.mkdir(parents=True, exist_ok=True)
            # Use the platform file manager only when the user explicitly asks.
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices

            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                QMessageBox.information(self, "Local data folder", str(path))
        except Exception:
            QMessageBox.information(self, "Local data folder", str(path))

    def _set_status(self, message: str) -> None:
        if hasattr(self, "statusBar") and self.statusBar() is not None:
            self.statusBar().showMessage(message, 5000)

    def closeEvent(self, event: Any) -> None:
        for attr in (
            "_health_thread",
            "_chat_thread",
            "_remote_analysis_thread",
            "_remote_result_thread",
            "_settings_test_thread",
        ):
            thread = getattr(self, attr, None)
            if thread is None or not thread.isRunning():
                continue
            try:
                thread.quit()
                if not thread.wait(500):
                    worker = getattr(self, attr.replace("_thread", "_worker"), None)
                    if worker is not None:
                        _retain_background_job(thread, worker)
            except RuntimeError:
                LOGGER.exception("Could not stop background thread %s cleanly", attr)
        self._health_thread = None
        self._chat_thread = None
        self._remote_analysis_thread = None
        self._remote_result_thread = None
        self._settings_test_thread = None
        if self._profile_thread is not None:
            thread = self._profile_thread
            worker = self._profile_worker
            try:
                if worker is not None:
                    worker.cancel()
                thread.requestInterruption()
                thread.quit()
                finished = thread.wait(1000)
                if not finished and worker is not None:
                    _retain_background_job(thread, worker)
                    self._profile_thread = None
                    self._profile_worker = None
                    self._profiling_project_id = None
                self.profile_progress.setVisible(False)
                QApplication.restoreOverrideCursor()
            except RuntimeError:
                LOGGER.exception("Could not stop the profiling thread cleanly")
        try:
            self.store.flush()  # persist any pending state safely
        except Exception:
            LOGGER.exception("Could not persist workspace during shutdown")
        super().closeEvent(event)



def _format_dataset_rows(dataset: dict[str, Any]) -> str:
    value = int(dataset.get("profiled_row_count", dataset.get("row_count", 0)) or 0)
    return f"{value:,}{'+' if dataset.get('truncated') else ''}"


def _format_bytes(value: Any) -> str:
    try:
        size = float(value)
    except (TypeError, ValueError):
        return "—"
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


__all__ = ["CreateProjectDialog", "MainWindow", "ProfileWorker", "PromptEdit"]
