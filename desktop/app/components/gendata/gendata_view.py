"""GenData Extension — Main Split-Screen View.

Combines the AI Chat Panel (left) and Spreadsheet Grid (right) into a
single QSplitter-based view, matching the Quadratic AI layout.

The chat panel is data-aware: when the spreadsheet has data, users can
ask analytical questions about it (like Quadratic AI).
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.theme.dark_theme import DarkTheme
from app.components.gendata.chat_panel import GenDataChatPanel
from app.components.gendata.sheet_grid import GenDataSheetGrid
from app.services.gendata.generators import GenerationResult


class GenDataView(QWidget):
    """Full GenData extension view — left chat + right spreadsheet.

    Signals
    -------
    analyze_requested(pd.DataFrame)
        Emitted when the user clicks "Analyze in DataMentor AI".
    """

    analyze_requested = pyqtSignal(object)  # pd.DataFrame

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar
        header = QWidget()
        header.setFixedHeight(44)
        header.setStyleSheet(f"""
            background: {DarkTheme.TOP_BAR};
            border-bottom: 1px solid {DarkTheme.BORDER};
        """)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(16, 0, 16, 0)

        title_icon = QLabel("📊")
        title_icon.setFixedWidth(24)
        h_layout.addWidget(title_icon)

        title = QLabel("GenData — AI Synthetic Data Generator")
        title.setStyleSheet(f"""
            color: {DarkTheme.TEXT};
            font-size: 14px;
            font-weight: 700;
            letter-spacing: 0.3px;
        """)
        h_layout.addWidget(title)

        # Eyebrow pill
        pill = QLabel("EXTENSION")
        pill.setObjectName("eyebrowPill")
        h_layout.addWidget(pill)

        h_layout.addStretch()

        # Data status indicator
        self._status_label = QLabel("No data")
        self._status_label.setStyleSheet(f"""
            color: {DarkTheme.TEXT_DIM};
            font-size: 11px;
            padding-right: 8px;
        """)
        h_layout.addWidget(self._status_label)

        layout.addWidget(header)

        # Main splitter: Chat (left) | Spreadsheet (right)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setStyleSheet(f"""
            QSplitter {{
                background: {DarkTheme.BACKGROUND};
            }}
            QSplitter::handle {{
                background: {DarkTheme.BORDER};
                width: 1px;
            }}
            QSplitter::handle:hover {{
                background: {DarkTheme.ACCENT};
            }}
        """)

        # Left: Chat panel
        self.chat_panel = GenDataChatPanel()
        self.splitter.addWidget(self.chat_panel)

        # Right: Spreadsheet
        self.sheet_grid = GenDataSheetGrid()
        self.splitter.addWidget(self.sheet_grid)

        # Set split ratio ~30% chat, ~70% sheet
        self.splitter.setSizes([320, 750])
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)

        layout.addWidget(self.splitter, stretch=1)

    def _connect_signals(self):
        # When chat generates data -> load into spreadsheet + update chat context
        self.chat_panel.data_generated.connect(self._on_data_generated)

        # When user clicks "Analyze in DataMentor AI" -> emit upward
        self.sheet_grid.analyze_requested.connect(self.analyze_requested.emit)

        # When spreadsheet data changes (import, edit, etc.) -> update chat context
        self.sheet_grid.toolbar.import_clicked.connect(self._sync_data_to_chat)
        self.sheet_grid.toolbar.clear_clicked.connect(self._sync_data_to_chat)
        self.sheet_grid.toolbar.new_clicked.connect(self._sync_data_to_chat)

    def _on_data_generated(self, result: GenerationResult):
        """Populate the spreadsheet grid with the generated data."""
        self.sheet_grid.load_dataframe(result.df)
        self._sync_data_to_chat()

    def _sync_data_to_chat(self):
        """Push the current spreadsheet DataFrame to the chat panel for analysis."""
        from PyQt6.QtCore import QTimer
        # Small delay to let the grid finish updating
        QTimer.singleShot(100, self._do_sync)

    def _do_sync(self):
        df = self.sheet_grid.get_dataframe()
        self.chat_panel.set_dataframe(df)
        if df is not None and not df.empty:
            self._status_label.setText(f"{len(df)} rows × {len(df.columns)} cols")
            self._status_label.setStyleSheet(f"color: {DarkTheme.SUCCESS}; font-size: 11px; padding-right: 8px;")
        else:
            self._status_label.setText("No data")
            self._status_label.setStyleSheet(f"color: {DarkTheme.TEXT_DIM}; font-size: 11px; padding-right: 8px;")
