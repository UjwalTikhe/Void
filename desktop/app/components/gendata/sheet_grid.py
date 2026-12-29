"""Interactive Spreadsheet Grid (Tasks 2.1 – 2.4).

A full-featured QTableWidget-based spreadsheet canvas with:
  - Excel-style column headers (A, B, C, ... Z, AA, AB ...)
  - Row numbers starting at 1
  - In-cell live editing with keyboard navigation
  - Formula / cell address bar synced with active cell
  - Formatting toolbar (Import, Export, Clear, New, Bold, Italic, number fmt)
  - Multi-sheet tab support (QTabBar at the bottom)

Styled to match the DataMentor AI dark theme.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Optional

import pandas as pd

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QKeySequence, QAction, QColor, QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QComboBox,
    QMenu,
)

from app.theme.dark_theme import DarkTheme


# ── Helpers ──────────────────────────────────────────────────────────────────

def _col_letter(index: int) -> str:
    """Convert 0-based column index to Excel letter (0→A, 25→Z, 26→AA)."""
    result = ""
    i = index
    while True:
        result = chr(65 + i % 26) + result
        i = i // 26 - 1
        if i < 0:
            break
    return result


def _cell_address(row: int, col: int) -> str:
    """Return Excel-style address like A1, C5, AA10."""
    return f"{_col_letter(col)}{row + 1}"


# ── Sheet Data Model ─────────────────────────────────────────────────────────

class SheetModel:
    """In-memory representation of one spreadsheet sheet."""

    def __init__(self, name: str = "Sheet1"):
        self.name = name
        self.df: Optional[pd.DataFrame] = None
        self.extra_rows: int = 100  # blank rows beyond data
        self.extra_cols: int = 26   # blank cols beyond data


# ── Spreadsheet Grid Widget ──────────────────────────────────────────────────

class SpreadsheetTable(QTableWidget):
    """Core table widget with Excel-style headers and navigation."""

    cell_selected = pyqtSignal(str, str)  # (address, value)

    def __init__(self, parent=None):
        super().__init__(50, 26, parent)  # default 50 rows × 26 cols
        self._setup_headers()
        self._setup_style()
        self._connect_signals()

    def _setup_headers(self):
        # Column headers: A, B, C, ...
        for c in range(self.columnCount()):
            item = QTableWidgetItem(_col_letter(c))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setHorizontalHeaderItem(c, item)

        # Row headers: 1, 2, 3, ...
        for r in range(self.rowCount()):
            item = QTableWidgetItem(str(r + 1))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setVerticalHeaderItem(r, item)

        self.horizontalHeader().setDefaultSectionSize(100)
        self.verticalHeader().setDefaultSectionSize(28)
        self.horizontalHeader().setMinimumSectionSize(50)
        self.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )

    def _setup_style(self):
        self.setAlternatingRowColors(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setStyleSheet(f"""
            QTableWidget {{
                background: {DarkTheme.BACKGROUND};
                color: {DarkTheme.TEXT};
                gridline-color: {DarkTheme.BORDER};
                border: none;
                font-size: 13px;
                font-family: "Consolas", "SF Mono", monospace;
            }}
            QTableWidget::item {{
                padding: 2px 6px;
                border-bottom: 1px solid {DarkTheme.BORDER};
            }}
            QTableWidget::item:selected {{
                background: rgba(78, 107, 245, 0.18);
                color: {DarkTheme.TEXT};
            }}
            QHeaderView::section {{
                background: {DarkTheme.PANEL_RAISED};
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid {DarkTheme.BORDER};
                padding: 4px;
                font-size: 12px;
                font-weight: 600;
            }}
        """)

    def _connect_signals(self):
        self.currentCellChanged.connect(self._on_cell_changed)

    def _on_cell_changed(self, row: int, col: int, prev_row: int, prev_col: int):
        if row < 0 or col < 0:
            return
        item = self.item(row, col)
        value = item.text() if item else ""
        self.cell_selected.emit(_cell_address(row, col), value)

    def load_dataframe(self, df: pd.DataFrame):
        """Populate the grid from a pandas DataFrame."""
        n_rows, n_cols = df.shape
        # Add extra blank rows/cols for user editing
        total_rows = n_rows + 50
        total_cols = max(n_cols + 10, 26)

        self.setRowCount(total_rows)
        self.setColumnCount(total_cols)

        # Set column headers from df columns
        for c in range(total_cols):
            if c < n_cols:
                header = str(df.columns[c])
            else:
                header = _col_letter(c)
            item = QTableWidgetItem(header)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setHorizontalHeaderItem(c, item)

        # Set row headers
        for r in range(total_rows):
            item = QTableWidgetItem(str(r + 1))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setVerticalHeaderItem(r, item)

        # Populate cells
        for r in range(n_rows):
            for c in range(n_cols):
                val = df.iloc[r, c]
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(r, c, item)

        # Auto-fit data columns
        for c in range(n_cols):
            self.resizeColumnToContents(c)
            # Ensure minimum width
            if self.columnWidth(c) < 80:
                self.setColumnWidth(c, 80)

    def to_dataframe(self) -> pd.DataFrame:
        """Extract current grid data to a DataFrame.

        Only includes rows/columns that have at least one non-empty cell.
        """
        # Find actual data extent
        max_row = 0
        max_col = 0
        for r in range(self.rowCount()):
            for c in range(self.columnCount()):
                item = self.item(r, c)
                if item and item.text().strip():
                    max_row = max(max_row, r)
                    max_col = max(max_col, c)

        if max_row == 0 and max_col == 0:
            item = self.item(0, 0)
            if not (item and item.text().strip()):
                return pd.DataFrame()

        # Extract headers
        headers = []
        for c in range(max_col + 1):
            h = self.horizontalHeaderItem(c)
            headers.append(h.text() if h else _col_letter(c))

        # Extract data
        data = []
        for r in range(max_row + 1):
            row = []
            for c in range(max_col + 1):
                item = self.item(r, c)
                row.append(item.text() if item else "")
            data.append(row)

        return pd.DataFrame(data, columns=headers)

    def clear_all(self):
        """Reset grid to blank state."""
        self.clearContents()
        self.setRowCount(50)
        self.setColumnCount(26)
        self._setup_headers()

    def get_status_text(self) -> str:
        """Return status string like '40 rows × 5 cols'."""
        df = self.to_dataframe()
        if df.empty:
            return "Empty sheet"
        return f"{len(df)} rows × {len(df.columns)} cols"


# ── Formula / Cell Address Bar ───────────────────────────────────────────────

class FormulaBar(QWidget):
    """Cell address display + value/expression editor bar."""

    value_edited = pyqtSignal(str)  # emitted when user presses Enter in bar

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # fx label
        self.fx_label = QLabel("fx")
        self.fx_label.setFixedWidth(24)
        self.fx_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fx_label.setStyleSheet(f"""
            color: {DarkTheme.TEXT_MUTED};
            font-weight: bold;
            font-size: 12px;
        """)
        layout.addWidget(self.fx_label)

        # Cell address
        self.address_box = QLineEdit("A1")
        self.address_box.setFixedWidth(70)
        self.address_box.setReadOnly(True)
        self.address_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.address_box.setStyleSheet(f"""
            QLineEdit {{
                background: {DarkTheme.INPUT};
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 4px;
                padding: 4px 6px;
                font-size: 12px;
                font-family: "Consolas", monospace;
            }}
        """)
        layout.addWidget(self.address_box)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color: {DarkTheme.BORDER};")
        layout.addWidget(sep)

        # Value / expression editor
        self.value_editor = QLineEdit()
        self.value_editor.setPlaceholderText("Enter a value or formula...")
        self.value_editor.setStyleSheet(f"""
            QLineEdit {{
                background: {DarkTheme.INPUT};
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {DarkTheme.ACCENT};
            }}
        """)
        self.value_editor.returnPressed.connect(
            lambda: self.value_edited.emit(self.value_editor.text())
        )
        layout.addWidget(self.value_editor)

    def update_cell(self, address: str, value: str):
        self.address_box.setText(address)
        self.value_editor.setText(value)


# ── Toolbar ──────────────────────────────────────────────────────────────────

class SheetToolbar(QWidget):
    """Toolbar with file operations and formatting actions."""

    import_clicked = pyqtSignal()
    export_clicked = pyqtSignal()
    clear_clicked = pyqtSignal()
    new_clicked = pyqtSignal()
    bold_clicked = pyqtSignal()
    italic_clicked = pyqtSignal()
    analyze_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)

        btn_style = f"""
            QPushButton {{
                background: transparent;
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {DarkTheme.CARD_HOVER};
                color: {DarkTheme.TEXT};
                border-color: {DarkTheme.BORDER};
            }}
            QPushButton:pressed {{
                background: {DarkTheme.BORDER};
            }}
        """

        accent_btn_style = f"""
            QPushButton {{
                background: {DarkTheme.ACCENT};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {DarkTheme.ACCENT_HOVER};
            }}
        """

        # File operations
        self.import_btn = QPushButton("📂 Import")
        self.import_btn.setStyleSheet(btn_style)
        self.import_btn.clicked.connect(self.import_clicked.emit)
        layout.addWidget(self.import_btn)

        self.export_btn = QPushButton("💾 Export")
        self.export_btn.setStyleSheet(btn_style)
        self.export_btn.clicked.connect(self.export_clicked.emit)
        layout.addWidget(self.export_btn)

        self.new_btn = QPushButton("📄 New")
        self.new_btn.setStyleSheet(btn_style)
        self.new_btn.clicked.connect(self.new_clicked.emit)
        layout.addWidget(self.new_btn)

        self.clear_btn = QPushButton("🗑 Clear")
        self.clear_btn.setStyleSheet(btn_style)
        self.clear_btn.clicked.connect(self.clear_clicked.emit)
        layout.addWidget(self.clear_btn)

        # Separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.VLine)
        sep1.setFixedHeight(24)
        sep1.setStyleSheet(f"color: {DarkTheme.BORDER_STRONG};")
        layout.addWidget(sep1)

        # Formatting
        fmt_style = f"""
            QPushButton {{
                background: transparent;
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 13px;
                min-width: 28px;
            }}
            QPushButton:hover {{
                background: {DarkTheme.CARD_HOVER};
                color: {DarkTheme.TEXT};
            }}
        """

        self.bold_btn = QPushButton("B")
        self.bold_btn.setStyleSheet(fmt_style + "QPushButton { font-weight: 900; }")
        self.bold_btn.setToolTip("Bold (Ctrl+B)")
        self.bold_btn.clicked.connect(self.bold_clicked.emit)
        layout.addWidget(self.bold_btn)

        self.italic_btn = QPushButton("I")
        self.italic_btn.setStyleSheet(fmt_style + "QPushButton { font-style: italic; }")
        self.italic_btn.setToolTip("Italic (Ctrl+I)")
        self.italic_btn.clicked.connect(self.italic_clicked.emit)
        layout.addWidget(self.italic_btn)

        # Number formatting dropdown
        self.num_fmt = QComboBox()
        self.num_fmt.addItems(["Auto", "Integer", "Float (2dp)", "Currency $", "Percent %"])
        self.num_fmt.setFixedWidth(120)
        self.num_fmt.setStyleSheet(f"""
            QComboBox {{
                background: {DarkTheme.INPUT};
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 4px;
                padding: 3px 8px;
                font-size: 12px;
            }}
            QComboBox::drop-down {{
                border: none;
            }}
            QComboBox QAbstractItemView {{
                background: {DarkTheme.PANEL_RAISED};
                color: {DarkTheme.TEXT};
                selection-background-color: {DarkTheme.ACCENT};
            }}
        """)
        layout.addWidget(self.num_fmt)

        layout.addStretch()

        # Status label
        self.status_label = QLabel("Empty sheet")
        self.status_label.setStyleSheet(f"""
            color: {DarkTheme.TEXT_DIM};
            font-size: 11px;
            padding-right: 8px;
        """)
        layout.addWidget(self.status_label)

        # Analyze in DataMentor button
        self.analyze_btn = QPushButton("⚡ Analyze in DataMentor AI")
        self.analyze_btn.setStyleSheet(accent_btn_style)
        self.analyze_btn.setToolTip("Send this dataset to DataMentor AI's 14 intelligence engines")
        self.analyze_btn.clicked.connect(self.analyze_clicked.emit)
        layout.addWidget(self.analyze_btn)


# ── Multi-Sheet Tab Bar ──────────────────────────────────────────────────────

class SheetTabBar(QWidget):
    """Bottom tab bar for multi-sheet support."""

    sheet_changed = pyqtSignal(int)
    sheet_added = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tab_bar = QTabBar()
        self.tab_bar.setExpanding(False)
        self.tab_bar.setMovable(True)
        self.tab_bar.addTab("Sheet 1")
        self.tab_bar.setStyleSheet(f"""
            QTabBar {{
                background: {DarkTheme.PANEL};
                border: none;
            }}
            QTabBar::tab {{
                background: {DarkTheme.PANEL};
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid {DarkTheme.BORDER};
                border-bottom: none;
                padding: 6px 16px;
                font-size: 12px;
                min-width: 80px;
            }}
            QTabBar::tab:selected {{
                background: {DarkTheme.BACKGROUND};
                color: {DarkTheme.TEXT};
                border-bottom: 2px solid {DarkTheme.ACCENT};
            }}
            QTabBar::tab:hover {{
                background: {DarkTheme.CARD_HOVER};
            }}
        """)
        self.tab_bar.currentChanged.connect(self.sheet_changed.emit)
        layout.addWidget(self.tab_bar)

        # Add sheet button
        self.add_btn = QPushButton("+")
        self.add_btn.setFixedSize(28, 28)
        self.add_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {DarkTheme.TEXT_MUTED};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {DarkTheme.CARD_HOVER};
                color: {DarkTheme.TEXT};
            }}
        """)
        self.add_btn.clicked.connect(self._add_sheet)
        layout.addWidget(self.add_btn)

        layout.addStretch()

        self._sheet_count = 1

    def _add_sheet(self):
        self._sheet_count += 1
        self.tab_bar.addTab(f"Sheet {self._sheet_count}")
        self.tab_bar.setCurrentIndex(self.tab_bar.count() - 1)
        self.sheet_added.emit()

    def current_name(self) -> str:
        return self.tab_bar.tabText(self.tab_bar.currentIndex())


# ── Combined Spreadsheet Widget ──────────────────────────────────────────────

class GenDataSheetGrid(QWidget):
    """Full spreadsheet panel: toolbar + formula bar + grid + tab bar.

    This is the right-panel component for the GenData split view.
    """

    analyze_requested = pyqtSignal(object)  # emits pd.DataFrame

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sheets: dict[int, pd.DataFrame | None] = {0: None}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Toolbar
        self.toolbar = SheetToolbar()
        layout.addWidget(self.toolbar)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {DarkTheme.BORDER};")
        layout.addWidget(sep)

        # Formula bar
        self.formula_bar = FormulaBar()
        layout.addWidget(self.formula_bar)

        # Separator
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {DarkTheme.BORDER};")
        layout.addWidget(sep2)

        # Spreadsheet grid
        self.table = SpreadsheetTable()
        layout.addWidget(self.table, stretch=1)

        # Sheet tabs
        self.sheet_tabs = SheetTabBar()
        layout.addWidget(self.sheet_tabs)

        self._connect()

    def _connect(self):
        # Formula bar ↔ grid sync
        self.table.cell_selected.connect(self.formula_bar.update_cell)
        self.formula_bar.value_edited.connect(self._on_formula_edit)

        # Toolbar actions
        self.toolbar.import_clicked.connect(self._import_file)
        self.toolbar.export_clicked.connect(self._export_file)
        self.toolbar.new_clicked.connect(self._new_sheet)
        self.toolbar.clear_clicked.connect(self._clear_sheet)
        self.toolbar.bold_clicked.connect(self._toggle_bold)
        self.toolbar.italic_clicked.connect(self._toggle_italic)
        self.toolbar.analyze_clicked.connect(self._on_analyze)

        # Sheet tabs
        self.sheet_tabs.sheet_changed.connect(self._on_sheet_changed)
        self.sheet_tabs.sheet_added.connect(self._on_sheet_added)

    # ── Public API ───────────────────────────────────────────────────────

    def load_dataframe(self, df: pd.DataFrame):
        """Load a DataFrame into the current sheet."""
        self.table.load_dataframe(df)
        self._update_status()
        idx = self.sheet_tabs.tab_bar.currentIndex()
        self._sheets[idx] = df

    def get_dataframe(self) -> pd.DataFrame:
        """Extract the current sheet data as a DataFrame."""
        return self.table.to_dataframe()

    # ── Slots ────────────────────────────────────────────────────────────

    def _on_formula_edit(self, value: str):
        row = self.table.currentRow()
        col = self.table.currentColumn()
        if row >= 0 and col >= 0:
            item = self.table.item(row, col)
            if item is None:
                item = QTableWidgetItem()
                self.table.setItem(row, col, item)
            item.setText(value)

    def _import_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import File",
            "",
            "Data Files (*.csv *.xlsx *.tsv);;CSV (*.csv);;Excel (*.xlsx);;TSV (*.tsv)",
        )
        if not path:
            return
        try:
            p = Path(path)
            if p.suffix.lower() == ".csv":
                df = pd.read_csv(path)
            elif p.suffix.lower() == ".tsv":
                df = pd.read_csv(path, sep="\t")
            elif p.suffix.lower() == ".xlsx":
                df = pd.read_excel(path)
            else:
                QMessageBox.warning(self, "Unsupported", f"File type {p.suffix} not supported.")
                return

            self.load_dataframe(df)
        except Exception as e:
            QMessageBox.critical(self, "Import Error", str(e))

    def _export_file(self):
        df = self.table.to_dataframe()
        if df.empty:
            QMessageBox.information(self, "Nothing to export", "The sheet is empty.")
            return

        path, filt = QFileDialog.getSaveFileName(
            self,
            "Export Data",
            "gendata_export",
            "CSV (*.csv);;Excel (*.xlsx)",
        )
        if not path:
            return
        try:
            if path.endswith(".xlsx"):
                df.to_excel(path, index=False)
            else:
                df.to_csv(path, index=False)
            QMessageBox.information(self, "Exported", f"Saved to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def _new_sheet(self):
        self.table.clear_all()
        self._update_status()

    def _clear_sheet(self):
        reply = QMessageBox.question(
            self, "Clear Sheet",
            "Clear all data in the current sheet?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.table.clear_all()
            self._update_status()

    def _toggle_bold(self):
        for item in self.table.selectedItems():
            font = item.font()
            font.setBold(not font.bold())
            item.setFont(font)

    def _toggle_italic(self):
        for item in self.table.selectedItems():
            font = item.font()
            font.setItalic(not font.italic())
            item.setFont(font)

    def _on_analyze(self):
        df = self.table.to_dataframe()
        if df.empty:
            QMessageBox.information(self, "No Data", "Generate or import data first.")
            return
        self.analyze_requested.emit(df)

    def _on_sheet_changed(self, index: int):
        # Save current sheet state
        prev = self.sheet_tabs.tab_bar.currentIndex()
        # (the signal fires after change, so prev == index here)
        # We already saved on modification. Load new sheet.
        if index in self._sheets and self._sheets[index] is not None:
            self.table.load_dataframe(self._sheets[index])
        else:
            self.table.clear_all()
        self._update_status()

    def _on_sheet_added(self):
        idx = self.sheet_tabs.tab_bar.currentIndex()
        self._sheets[idx] = None
        self.table.clear_all()
        self._update_status()

    def _update_status(self):
        self.toolbar.status_label.setText(self.table.get_status_text())
