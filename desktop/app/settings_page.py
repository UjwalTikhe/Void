"""In-app Account & Settings page for the DataMentor desktop client.

A full-page settings experience shown inside the main window's center stack
(same slot as the welcome and project pages).  Every control applies live:
changing the theme, accent color, or font size emits ``settings_changed``
with a complete :class:`AppSettings` that the main window persists and
applies immediately.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.settings_store import AppSettings
from app.theme.dark_theme import DarkTheme
from app.theme.icons import make_avatar_pixmap, make_icon
from app.theme.theme_manager import mode_label

ACCENT_SWATCHES = (
    "#ff5a36",
    "#4e6bf5",
    "#10b981",
    "#f59e0b",
    "#ec4899",
    "#38bdf8",
    "#8b5cf6",
)

THEME_CHOICES = (
    ("dark", "Dark", "Deep-focus obsidian theme for long analysis sessions."),
    ("light", "Light", "Bright, high-contrast daylight theme."),
    ("system", "System", "Automatically follow the operating system theme."),
)

SECTIONS = ("profile", "appearance", "server", "workspace", "assistant", "about")

SECTION_TITLES = {
    "profile": "Profile",
    "appearance": "Appearance",
    "server": "Server",
    "workspace": "Workspace",
    "assistant": "Assistant",
    "about": "About",
}


class SettingsPage(QWidget):
    """Account hub and preferences page rendered inside the center stack."""

    settings_changed = pyqtSignal(object)
    sign_in_requested = pyqtSignal()
    sign_out_requested = pyqtSignal()
    open_data_folder_requested = pyqtSignal()
    test_connection_requested = pyqtSignal(str, float)
    back_requested = pyqtSignal()

    def __init__(
        self,
        data_directory: str | Path,
        app_version: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("settingsPage")
        self._data_directory = Path(data_directory)
        self._app_version = app_version or "0.1.0"
        self._settings = AppSettings()
        self._loading = True
        self._signed_in = False
        self._identity_email = ""
        self._identity_name = ""

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_nav_column())
        root.addWidget(self._build_detail_column(), 1)

        self.load_settings(self._settings)
        self._loading = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def load_settings(self, settings: AppSettings) -> None:
        """Populate every control from ``settings`` without emitting changes."""
        self._loading = True
        try:
            self._settings = settings.normalized()
            mode = self._settings.theme
            button = getattr(self, "_theme_buttons", {}).get(mode)
            if button is not None:
                button.setChecked(True)
            self._update_theme_hint(mode)
            self._select_accent(self._settings.accent_color)
            self.font_size.setValue(self._settings.font_size)
            self.compact_mode.setChecked(self._settings.compact_mode)
            self.server_url.setText(self._settings.server_url)
            self.server_timeout.setValue(self._settings.server_timeout)
            self.auto_connect.setChecked(self._settings.auto_connect_server)
            self.confirm_delete.setChecked(self._settings.confirm_delete)
            self.show_recent_projects.setChecked(self._settings.show_recent_projects)
            self.open_data_folder.setChecked(self._settings.open_data_folder_on_start)
            self.web_grounding.setChecked(self._settings.web_grounding)
            self.ollama_model.setText(self._settings.ollama_model)
        finally:
            self._loading = False

    def current_settings(self) -> AppSettings:
        return AppSettings(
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
            web_grounding=self.web_grounding.isChecked(),
            ollama_model=self.ollama_model.text().strip(),
        ).normalized()

    def set_identity(self, signed_in: bool, email: str = "", name: str = "") -> None:
        self._signed_in = bool(signed_in)
        self._identity_email = email or ""
        self._identity_name = name or ""
        self._refresh_profile_card()

    def set_workspace_stats(self, projects: int, datasets: int) -> None:
        self.stat_projects.setText(str(projects))
        self.stat_datasets.setText(str(datasets))

    def set_connection(self, connected: bool, detail: str) -> None:
        self.connection_status.setText(detail)
        self.connection_status.setObjectName("settingsStatusOk" if connected else "settingsStatusBad")
        self._repolish(self.connection_status)

    def select_section(self, name: str) -> None:
        if name not in SECTIONS:
            name = "profile"
        self.nav.setCurrentRow(SECTIONS.index(name))

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build_nav_column(self) -> QWidget:
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.setContentsMargins(18, 16, 10, 16)
        layout.setSpacing(10)

        self.back_button = QPushButton(make_icon("arrow-left", DarkTheme.TEXT_MUTED, 15), " Back to app")
        self.back_button.setObjectName("ghostButton")
        self.back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_button.clicked.connect(self.back_requested.emit)
        layout.addWidget(self.back_button)

        nav_label = QLabel("SETTINGS")
        nav_label.setObjectName("sectionLabel")
        layout.addWidget(nav_label)

        self.nav = QListWidget()
        self.nav.setObjectName("settingsNav")
        self.nav.setFixedWidth(180)
        self.nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for key in SECTIONS:
            QListWidgetItem(SECTION_TITLES[key], self.nav)
        self.nav.setCurrentRow(0)
        self.nav.currentRowChanged.connect(self._on_nav_changed)
        layout.addWidget(self.nav)
        layout.addStretch()

        version = QLabel(f"DataMentor AI · v{self._app_version}")
        version.setObjectName("hintLabel")
        layout.addWidget(version)
        return column

    def _build_detail_column(self) -> QWidget:
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.setContentsMargins(14, 16, 26, 16)
        layout.setSpacing(12)

        self.detail_title = QLabel("Profile")
        self.detail_title.setObjectName("heroTitle")
        layout.addWidget(self.detail_title)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._profile_section())
        self.stack.addWidget(self._appearance_section())
        self.stack.addWidget(self._server_section())
        self.stack.addWidget(self._workspace_section())
        self.stack.addWidget(self._assistant_section())
        self.stack.addWidget(self._about_section())
        layout.addWidget(self.stack, 1)
        return column

    def _on_nav_changed(self, row: int) -> None:
        if 0 <= row < self.stack.count():
            self.stack.setCurrentIndex(row)
            self.detail_title.setText(SECTION_TITLES[SECTIONS[row]])

    def _scrollable(self, content: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(content)
        return area

    def _card(self, title: str, subtitle: str = "") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("settingsCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        label = QLabel(title)
        label.setObjectName("settingsCardTitle")
        layout.addWidget(label)
        if subtitle:
            hint = QLabel(subtitle)
            hint.setObjectName("hintLabel")
            hint.setWordWrap(True)
            layout.addWidget(hint)
        return card, layout

    def _section_scaffold(self) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)
        return page, layout

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        """Re-apply QSS after an objectName change."""
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)

    # ---- Profile -------------------------------------------------------
    def _profile_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        card = QFrame()
        card.setObjectName("settingsCard")
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(16)

        self.profile_avatar = QLabel()
        self.profile_avatar.setFixedSize(64, 64)
        card_layout.addWidget(self.profile_avatar, 0, Qt.AlignmentFlag.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(4)
        self.profile_name = QLabel("Guest workspace")
        self.profile_name.setObjectName("heroTitle")
        info.addWidget(self.profile_name)
        self.profile_email = QLabel("Not signed in")
        self.profile_email.setObjectName("hintLabel")
        self.profile_email.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.addWidget(self.profile_email)
        self.profile_pill = QLabel("OFFLINE")
        self.profile_pill.setObjectName("statusPill")
        self.profile_pill.setFixedWidth(120)
        self.profile_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.addWidget(self.profile_pill, 0, Qt.AlignmentFlag.AlignLeft)
        card_layout.addLayout(info, 1)

        actions = QVBoxLayout()
        actions.setSpacing(8)
        self.sign_in_button = QPushButton("Sign in")
        self.sign_in_button.setObjectName("primaryButton")
        self.sign_in_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sign_in_button.clicked.connect(self.sign_in_requested.emit)
        actions.addWidget(self.sign_in_button)
        self.sign_out_button = QPushButton("Sign out")
        self.sign_out_button.setObjectName("ghostButton")
        self.sign_out_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sign_out_button.clicked.connect(self.sign_out_requested.emit)
        actions.addWidget(self.sign_out_button)
        actions.addStretch()
        card_layout.addLayout(actions)

        layout.addWidget(card)

        note = QLabel(
            "Signing in happens in your browser against the DataMentor backend. "
            "Dataset uploads stay locked until you are signed in."
        )
        note.setObjectName("hintLabel")
        note.setWordWrap(True)
        layout.addWidget(note)

        stats_card, stats_layout = self._card("Workspace overview")
        stats_row = QHBoxLayout()
        stats_row.setSpacing(24)
        self.stat_projects = QLabel("0")
        self.stat_datasets = QLabel("0")
        self.stat_theme = QLabel("Dark")
        for value, caption in (
            (self.stat_projects, "Projects"),
            (self.stat_datasets, "Datasets"),
            (self.stat_theme, "Theme"),
        ):
            cell = QVBoxLayout()
            cell.setSpacing(2)
            value.setObjectName("metricValue")
            caption_label = QLabel(caption)
            caption_label.setObjectName("metricLabel")
            cell.addWidget(value)
            cell.addWidget(caption_label)
            stats_row.addLayout(cell)
        stats_row.addStretch()
        stats_layout.addLayout(stats_row)
        layout.addWidget(stats_card)

        layout.addStretch()
        self._refresh_profile_card()
        return self._scrollable(page)

    def _refresh_profile_card(self) -> None:
        if self._signed_in:
            display_name = self._identity_name or self._identity_email.split("@")[0] or "User"
            self.profile_name.setText(display_name)
            self.profile_email.setText(self._identity_email or "Signed in")
            self.profile_pill.setText("SIGNED IN")
            self.profile_pill.setStyleSheet(
                f"color: {DarkTheme.SUCCESS}; border: 1px solid {DarkTheme.SUCCESS};"
            )
            self.profile_avatar.setPixmap(make_avatar_pixmap(self._identity_email or display_name, 64))
            self.sign_in_button.setVisible(False)
            self.sign_out_button.setVisible(True)
        else:
            self.profile_name.setText("Guest workspace")
            self.profile_email.setText("Sign in to upload datasets")
            self.profile_pill.setText("NOT SIGNED IN")
            self.profile_pill.setStyleSheet(
                f"color: {DarkTheme.WARNING}; border: 1px solid {DarkTheme.WARNING};"
            )
            self.profile_avatar.setPixmap(make_avatar_pixmap("?", 64, background="#3a3a43"))
            self.sign_in_button.setVisible(True)
            self.sign_out_button.setVisible(False)

    # ---- Appearance ----------------------------------------------------
    def _appearance_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        theme_card, theme_layout = self._card("Theme mode", "Switch between dark and light mode instantly.")
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_buttons: dict[str, QPushButton] = {}
        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        for mode, title, description in THEME_CHOICES:
            button = QPushButton(title)
            button.setObjectName("themeCard")
            button.setCheckable(True)
            button.setMinimumHeight(64)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(description)
            button.clicked.connect(lambda _=False, m=mode: self._on_theme_clicked(m))
            self._theme_group.addButton(button)
            self._theme_buttons[mode] = button
            cards_row.addWidget(button)
        theme_layout.addLayout(cards_row)
        self.theme_hint = QLabel("")
        self.theme_hint.setObjectName("hintLabel")
        self.theme_hint.setWordWrap(True)
        theme_layout.addWidget(self.theme_hint)
        layout.addWidget(theme_card)

        accent_card, accent_layout = self._card("Accent color", "Used for buttons, highlights, and focus rings.")
        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(8)
        self._swatch_group = QButtonGroup(self)
        self._swatch_group.setExclusive(True)
        self._swatches: dict[str, QPushButton] = {}
        for color in ACCENT_SWATCHES:
            swatch = QPushButton()
            swatch.setObjectName("swatchButton")
            swatch.setCheckable(True)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip(color.upper())
            swatch.setStyleSheet(
                f"QPushButton#swatchButton {{ background: {color}; }}"
            )
            swatch.clicked.connect(lambda _=False, c=color: self._on_accent_clicked(c))
            self._swatch_group.addButton(swatch)
            self._swatches[color.lower()] = swatch
            swatch_row.addWidget(swatch)
        self.custom_accent = QPushButton("Custom…")
        self.custom_accent.setObjectName("ghostButton")
        self.custom_accent.setCursor(Qt.CursorShape.PointingHandCursor)
        self.custom_accent.clicked.connect(self._on_custom_accent)
        swatch_row.addWidget(self.custom_accent)
        swatch_row.addStretch()
        accent_layout.addLayout(swatch_row)
        layout.addWidget(accent_card)

        type_card, type_layout = self._card("Typography & density")
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        self.font_size = QSpinBox()
        self.font_size.setRange(10, 18)
        self.font_size.setSuffix(" px")
        self.font_size.setToolTip("Base interface text size")
        self.font_size.valueChanged.connect(self._emit_change)
        form.addRow("Text size", self.font_size)
        self.compact_mode = QCheckBox("Use compact spacing")
        self.compact_mode.toggled.connect(self._emit_change)
        form.addRow("", self.compact_mode)
        type_layout.addLayout(form)
        layout.addWidget(type_card)

        layout.addStretch()
        return self._scrollable(page)

    def _on_theme_clicked(self, mode: str) -> None:
        self._update_theme_hint(mode)
        self._emit_change()

    def _update_theme_hint(self, mode: str) -> None:
        descriptions = {mode: description for mode, _title, description in THEME_CHOICES}
        self.theme_hint.setText(descriptions.get(mode, ""))
        if hasattr(self, "stat_theme"):
            self.stat_theme.setText(mode_label(mode))

    def _selected_theme(self) -> str:
        for mode, button in self._theme_buttons.items():
            if button.isChecked():
                return mode
        return self._settings.theme

    def _select_accent(self, color: str) -> None:
        self._accent_color = (color or ACCENT_SWATCHES[0]).lower()
        swatch = self._swatches.get(self._accent_color)
        if swatch is not None:
            swatch.setChecked(True)
        else:
            for button in self._swatches.values():
                button.setChecked(False)

    def _on_accent_clicked(self, color: str) -> None:
        self._accent_color = color
        self._emit_change()

    def _on_custom_accent(self) -> None:
        color = QColorDialog.getColor(QColor(self._accent_color), self, "Choose accent color")
        if color.isValid():
            self._accent_color = color.name().lower()
            for button in self._swatches.values():
                button.setChecked(False)
            self._emit_change()

    # ---- Server --------------------------------------------------------
    def _server_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        card, card_layout = self._card(
            "Backend connection",
            "Local-first mode stays fully usable offline. Sign-in and server analysis need this URL.",
        )
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        self.server_url = QLineEdit()
        self.server_url.setPlaceholderText("http://127.0.0.1:8000")
        self.server_url.editingFinished.connect(self._emit_change)
        form.addRow("Server URL", self.server_url)
        self.server_timeout = QDoubleSpinBox()
        self.server_timeout.setRange(1.0, 60.0)
        self.server_timeout.setSingleStep(0.5)
        self.server_timeout.setSuffix(" s")
        self.server_timeout.editingFinished.connect(self._emit_change)
        form.addRow("Request timeout", self.server_timeout)
        self.auto_connect = QCheckBox("Check the server when the app starts")
        self.auto_connect.toggled.connect(self._emit_change)
        form.addRow("", self.auto_connect)
        card_layout.addLayout(form)

        status_row = QHBoxLayout()
        self.test_button = QPushButton("Test connection")
        self.test_button.setObjectName("ghostButton")
        self.test_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_button.clicked.connect(self._on_test_clicked)
        status_row.addWidget(self.test_button)
        self.connection_status = QLabel("Not tested")
        self.connection_status.setObjectName("hintLabel")
        self.connection_status.setWordWrap(True)
        status_row.addWidget(self.connection_status, 1)
        card_layout.addLayout(status_row)
        layout.addWidget(card)

        layout.addStretch()
        return self._scrollable(page)

    def _on_test_clicked(self) -> None:
        url = self.server_url.text().strip().rstrip("/")
        if not url:
            self.set_connection(False, "Enter a server URL first")
            return
        self.set_connection(False, "Checking…")
        self.connection_status.setObjectName("hintLabel")
        self._repolish(self.connection_status)
        self.test_connection_requested.emit(url, float(self.server_timeout.value()))

    # ---- Workspace -----------------------------------------------------
    def _workspace_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        behavior_card, behavior_layout = self._card("Workspace behavior")
        self.confirm_delete = QCheckBox("Ask before deleting a project")
        self.confirm_delete.toggled.connect(self._emit_change)
        self.show_recent_projects = QCheckBox("Show recent projects on the welcome page")
        self.show_recent_projects.toggled.connect(self._emit_change)
        self.open_data_folder = QCheckBox("Open the data folder when the app starts")
        self.open_data_folder.toggled.connect(self._emit_change)
        for box in (self.confirm_delete, self.show_recent_projects, self.open_data_folder):
            behavior_layout.addWidget(box)
        layout.addWidget(behavior_card)

        data_card, data_layout = self._card("Local data", "Projects and preferences are stored locally on this device.")
        path_label = QLabel(str(self._data_directory))
        path_label.setObjectName("hintLabel")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        data_layout.addWidget(path_label)
        open_button = QPushButton("Open data folder")
        open_button.setObjectName("ghostButton")
        open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        open_button.clicked.connect(self.open_data_folder_requested.emit)
        data_layout.addWidget(open_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(data_card)

        layout.addStretch()
        return self._scrollable(page)

    # ---- Assistant -----------------------------------------------------
    def _assistant_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        grounding_card, grounding_layout = self._card(
            "Answer grounding",
            "Web grounding searches live sources for general questions and shows citation chips in the chat.",
        )
        self.web_grounding = QCheckBox("Ground general questions with live web search")
        self.web_grounding.toggled.connect(self._emit_change)
        grounding_layout.addWidget(self.web_grounding)
        layout.addWidget(grounding_card)

        model_card, model_layout = self._card(
            "Local language model",
            "The assistant answers through Ollama running on this device (http://127.0.0.1:11434).",
        )
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        self.ollama_model = QLineEdit()
        self.ollama_model.setPlaceholderText("llama3.2")
        self.ollama_model.setToolTip("Model name passed to the local Ollama /api/chat endpoint")
        self.ollama_model.editingFinished.connect(self._emit_change)
        form.addRow("Ollama model", self.ollama_model)
        model_layout.addLayout(form)
        layout.addWidget(model_card)

        layout.addStretch()
        return self._scrollable(page)

    # ---- About ---------------------------------------------------------
    def _about_section(self) -> QWidget:
        page, layout = self._section_scaffold()

        card, card_layout = self._card("DataMentor AI", f"Version {self._app_version}")
        body = QLabel(
            "A native PyQt6 workspace for exploring datasets and making transparent "
            "data-science decisions.\n\n"
            "DataMentor stops at recommendation and explanation — it never trains models "
            "on your data and never reports accuracy numbers it cannot stand behind.\n\n"
            "Everything you import stays on this device unless you explicitly run a server analysis."
        )
        body.setObjectName("hintLabel")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card_layout.addWidget(body)
        layout.addWidget(card)

        layout.addStretch()
        return self._scrollable(page)

    # ------------------------------------------------------------------
    # Change emission
    # ------------------------------------------------------------------
    def _emit_change(self, *_args: object) -> None:
        if self._loading:
            return
        settings = self.current_settings()
        self._settings = settings
        self._update_theme_hint(settings.theme)
        self.settings_changed.emit(settings)


__all__ = ["SettingsPage", "SECTIONS", "ACCENT_SWATCHES"]
