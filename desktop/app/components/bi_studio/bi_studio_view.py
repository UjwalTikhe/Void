"""Local On-Device Interactive BI Studio (replaces cloud Power BI dependency).

Features:
- Instant native pyqtgraph visualizations (Bar, Line, Scatter, Histogram, Table)
- Click-to-mark bars/bins/points or X-range Box Select
- Marked selection automatically passed to the built-in BI Chat panel
- Natural-language DataFrame mutations execute in <5 ms with full Undo/Redo
- Live chart redraw + live table preview + Save Clean CSV + Analyze in DataMentor AI
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.components.bi_studio.chart_canvas import InteractiveChartCanvas
from app.services.bi_studio.chart_data import ChartRequest, build_chart_data
from app.services.bi_studio.mutator import DataFrameSession, MutationResult, SelectionContext
from app.theme.dark_theme import DarkTheme

_MAX_TABLE_ROWS = 150


class BIStudioView(QWidget):
    """Side-application BI Studio with interactive marking and DataFrame editing."""

    analyze_requested = pyqtSignal(object)  # pd.DataFrame

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Skip QGraphicsOpacityEffect page fade so pyqtgraph never paints a black slab on Windows.
        self.setProperty("skipFade", True)
        self._session: DataFrameSession | None = None
        self._selection = SelectionContext()
        self._chat_lines: list[tuple[str, str]] = []
        self._chat_bubbles: list[tuple[str, QLabel]] = []
        self._kpi_boxes: list[QFrame] = []
        self._kpi_titles: list[QLabel] = []
        self._kpi_values: list[QLabel] = []
        self._ctrl_labels: list[QLabel] = []
        self._quick_btns: list[QPushButton] = []
        self._setup_ui()

    def _is_light_theme(self) -> bool:
        return QColor(DarkTheme.BACKGROUND).lightness() > 128

    def _bubble_style(self, role: str) -> str:
        is_light = self._is_light_theme()
        if role == "user":
            bg = "rgba(79, 70, 229, 0.10)" if is_light else "rgba(78, 107, 245, 0.16)"
            bd = "rgba(79, 70, 229, 0.30)" if is_light else "rgba(78, 107, 245, 0.35)"
            return f"""
                QLabel {{
                    background: {bg}; color: {DarkTheme.TEXT};
                    border: 1px solid {bd}; border-radius: 8px;
                    padding: 7px 9px; font-size: 11px;
                }}
            """
        return f"""
            QLabel {{
                background: {DarkTheme.CARD}; color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER}; border-radius: 8px;
                padding: 7px 9px; font-size: 11px;
            }}
        """

    def apply_theme(self) -> None:
        """Restyle BI Studio chrome, table, KPIs, chat panel, and chart canvas live."""
        is_light = self._is_light_theme()
        amber_fg = "#b45309" if is_light else "#fcd34d"
        amber_bg = "rgba(245, 158, 11, 0.12)" if is_light else "rgba(245, 158, 11, 0.10)"
        amber_bd = "rgba(217, 119, 6, 0.35)" if is_light else "rgba(245, 158, 11, 0.35)"
        alt_row = "#f8fafc" if is_light else "#181c26"

        self._header.setStyleSheet(
            f"QWidget#biHeader {{ background: {DarkTheme.TOP_BAR}; border-bottom: 1px solid {DarkTheme.BORDER}; }}"
        )
        self._title_lbl.setStyleSheet(
            f"color: {DarkTheme.TEXT}; font-size: 14px; font-weight: 700; border: none;"
        )
        self._file_label.setStyleSheet(
            f"color: {DarkTheme.TEXT_MUTED}; font-size: 11px; margin-left: 8px; border: none;"
        )
        for btn in (self.open_btn, self.undo_btn, self.redo_btn, self.reset_btn, self.export_btn, self._clear_mark_btn, *self._quick_btns):
            btn.setStyleSheet(self._btn_style())
        for btn in (self.analyze_btn, self._send_btn):
            btn.setStyleSheet(self._btn_style(accent=True))

        self._kpi_bar.setStyleSheet(
            f"QFrame#biKpiBar {{ background: {DarkTheme.BACKGROUND}; border-bottom: 1px solid {DarkTheme.BORDER}; }}"
        )
        for box in self._kpi_boxes:
            box.setStyleSheet(
                f"QFrame#biKpiBox {{ background: {DarkTheme.CARD}; border: 1px solid {DarkTheme.BORDER}; border-radius: 8px; }}"
            )
        for t_lbl in self._kpi_titles:
            t_lbl.setStyleSheet(
                f"color: {DarkTheme.TEXT_DIM}; font-size: 9px; font-weight: 700; border: none;"
            )
        for v_lbl in self._kpi_values:
            v_lbl.setStyleSheet(
                f"color: {DarkTheme.TEXT}; font-size: 13px; font-weight: 700; border: none;"
            )

        self._main_split.setStyleSheet(
            f"QSplitter {{ background: {DarkTheme.BACKGROUND}; }} "
            f"QSplitter::handle {{ background: {DarkTheme.BORDER}; width: 1px; }}"
        )
        for lbl in self._ctrl_labels:
            lbl.setStyleSheet(
                f"color: {DarkTheme.TEXT_MUTED}; font-size: 11px; font-weight: 600; border: none;"
            )

        self.table.setStyleSheet(f"""
            QTableWidget {{
                background: {DarkTheme.CARD}; alternate-background-color: {alt_row};
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER}; border-radius: 6px;
                gridline-color: {DarkTheme.BORDER}; font-size: 11px;
            }}
            QHeaderView::section {{
                background: {DarkTheme.TOP_BAR}; color: {DarkTheme.TEXT_MUTED};
                padding: 5px 7px; border: none; border-bottom: 1px solid {DarkTheme.BORDER};
                font-weight: 600;
            }}
        """)

        self._right_panel.setStyleSheet(
            f"QFrame#biRightPanel {{ background: {DarkTheme.CARD}; border-left: 1px solid {DarkTheme.BORDER}; }}"
        )
        self._chat_title.setStyleSheet(
            f"color: {DarkTheme.TEXT}; font-size: 13px; font-weight: 700; border: none;"
        )
        self._selection_chip.setStyleSheet(f"""
            QLabel {{
                background: {amber_bg};
                border: 1px solid {amber_bd};
                border-radius: 8px; padding: 7px 9px;
                color: {amber_fg}; font-size: 11px; font-weight: 600;
            }}
        """)
        self._chat_scroll.setStyleSheet(
            f"background: {DarkTheme.BACKGROUND}; border: 1px solid {DarkTheme.BORDER}; border-radius: 8px;"
        )
        self._chat_container.setStyleSheet(f"background: {DarkTheme.BACKGROUND}; border: none;")
        self.cmd_input.setStyleSheet(f"""
            QLineEdit {{
                background: {DarkTheme.INPUT}; color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER}; border-radius: 6px;
                padding: 8px 10px; font-size: 12px;
            }}
            QLineEdit:focus {{ border-color: {DarkTheme.ACCENT}; }}
        """)
        for role, bubble in self._chat_bubbles:
            bubble.setStyleSheet(self._bubble_style(role))
        self.canvas.apply_theme()

    def _btn_style(self, accent: bool = False) -> str:
        if accent:
            return f"""
                QPushButton {{
                    background: {DarkTheme.ACCENT}; color: #ffffff;
                    border: none; border-radius: 6px; padding: 6px 12px;
                    font-size: 12px; font-weight: 600;
                }}
                QPushButton:hover {{ background: {DarkTheme.ACCENT_HOVER}; }}
                QPushButton:disabled {{ background: {DarkTheme.CARD}; color: {DarkTheme.TEXT_DIM}; }}
            """
        return f"""
            QPushButton {{
                background: {DarkTheme.CARD}; color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER}; border-radius: 6px;
                padding: 5px 10px; font-size: 11px; font-weight: 600;
            }}
            QPushButton:hover {{ border-color: {DarkTheme.ACCENT}; }}
            QPushButton:disabled {{ color: {DarkTheme.TEXT_DIM}; }}
        """

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header bar
        self._header = QWidget()
        self._header.setObjectName("biHeader")
        self._header.setFixedHeight(48)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(8)

        self._title_lbl = QLabel("📈  Local BI Studio")
        hl.addWidget(self._title_lbl)

        pill = QLabel("ON-DEVICE")
        pill.setObjectName("eyebrowPill")
        hl.addWidget(pill)

        self._file_label = QLabel("No dataset loaded")
        self._file_label.setMaximumWidth(220)
        self._file_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        hl.addWidget(self._file_label, 1)

        self.open_btn = QPushButton("Open File")
        self.open_btn.clicked.connect(self._open_file_dialog)
        hl.addWidget(self.open_btn)

        self.undo_btn = QPushButton("Undo")
        self.undo_btn.setEnabled(False)
        self.undo_btn.clicked.connect(self._on_undo)
        hl.addWidget(self.undo_btn)

        self.redo_btn = QPushButton("Redo")
        self.redo_btn.setEnabled(False)
        self.redo_btn.clicked.connect(self._on_redo)
        hl.addWidget(self.redo_btn)

        self.reset_btn = QPushButton("Reset")
        self.reset_btn.setEnabled(False)
        self.reset_btn.clicked.connect(self._on_reset)
        hl.addWidget(self.reset_btn)

        self.export_btn = QPushButton("Save CSV")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_export)
        hl.addWidget(self.export_btn)

        self.analyze_btn = QPushButton("Analyze")
        self.analyze_btn.setEnabled(False)
        self.analyze_btn.clicked.connect(self._on_analyze)
        hl.addWidget(self.analyze_btn)

        root.addWidget(self._header)

        # KPI strip
        self._kpi_bar = QFrame()
        self._kpi_bar.setObjectName("biKpiBar")
        kl = QHBoxLayout(self._kpi_bar)
        kl.setContentsMargins(16, 8, 16, 8)
        kl.setSpacing(12)
        self._kpi_rows = self._make_kpi("ROWS", "—", kl)
        self._kpi_cols = self._make_kpi("COLUMNS", "—", kl)
        self._kpi_miss = self._make_kpi("MISSING", "—", kl)
        self._kpi_dups = self._make_kpi("DUPLICATES", "—", kl)
        self._kpi_marked = self._make_kpi("MARKED", "0", kl)
        self._kpi_undo = self._make_kpi("EDITS", "0", kl)
        kl.addStretch()
        root.addWidget(self._kpi_bar)

        # Main split: Left (Controls + Chart + Table) | Right (Marked-Point Chat)
        self._main_split = QSplitter(Qt.Orientation.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(14, 10, 14, 10)
        left_layout.setSpacing(8)

        # Chart controls toolbar
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        self.kind_combo = QComboBox()
        self.kind_combo.addItems(["bar", "line", "scatter", "histogram"])
        self.x_combo = QComboBox()
        self.y_combo = QComboBox()
        self.agg_combo = QComboBox()
        self.agg_combo.addItems(["count", "sum", "mean", "median", "min", "max"])
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["value_desc", "value_asc", "x"])
        self.limit_combo = QComboBox()
        self.limit_combo.addItems(["15", "25", "50", "All"])

        for label_txt, combo in (
            ("Chart", self.kind_combo),
            ("X", self.x_combo),
            ("Y", self.y_combo),
            ("Agg", self.agg_combo),
            ("Sort", self.sort_combo),
            ("Top", self.limit_combo),
        ):
            lbl = QLabel(label_txt)
            self._ctrl_labels.append(lbl)
            ctrl.addWidget(lbl)
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(9 if combo is self.sort_combo else 5)
            if combo is self.sort_combo:
                combo.setMinimumWidth(98)
            ctrl.addWidget(combo, 1 if combo in (self.x_combo, self.y_combo) else 0)
            combo.currentIndexChanged.connect(self._refresh_chart)

        self._clear_mark_btn = QPushButton("Clear")
        self._clear_mark_btn.setMinimumWidth(58)
        self._clear_mark_btn.clicked.connect(lambda: self.canvas.clear_selection())
        ctrl.addWidget(self._clear_mark_btn)
        left_layout.addLayout(ctrl)

        # Vertical split: Interactive Chart (top) | Live Table (bottom)
        vert_split = QSplitter(Qt.Orientation.Vertical)
        self.canvas = InteractiveChartCanvas()
        self.canvas.selection_changed.connect(self._on_selection_changed)
        vert_split.addWidget(self.canvas)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.horizontalHeader().setStretchLastSection(True)
        vert_split.addWidget(self.table)
        vert_split.setSizes([420, 190])
        left_layout.addWidget(vert_split, 1)
        self._main_split.addWidget(left_widget)

        # Right panel: Interactive Marked-Selection Chatbot
        self._right_panel = QFrame()
        self._right_panel.setObjectName("biRightPanel")
        self._right_panel.setMinimumWidth(300)
        self._right_panel.setMaximumWidth(420)
        rl = QVBoxLayout(self._right_panel)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(8)

        self._chat_title = QLabel("BI Data-Edit Assistant")
        rl.addWidget(self._chat_title)

        self._selection_chip = QLabel("No points marked on chart")
        self._selection_chip.setWordWrap(True)
        rl.addWidget(self._selection_chip)

        # Quick action chips
        chips_row1 = QHBoxLayout()
        chips_row2 = QHBoxLayout()
        quick_actions = (
            ("Remove marked", "remove marked rows", chips_row1),
            ("Keep marked", "keep only marked rows", chips_row1),
            ("Cap IQR", "cap outliers to iqr", chips_row2),
            ("Fill median", "fill missing with median", chips_row2),
            ("Inspect", "inspect marked", chips_row2),
        )
        for text, cmd, target_row in quick_actions:
            btn = QPushButton(text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, c=cmd: self._run_command(c))
            self._quick_btns.append(btn)
            target_row.addWidget(btn)
        rl.addLayout(chips_row1)
        rl.addLayout(chips_row2)

        # Transcript scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._chat_container = QWidget()
        self._chat_layout = QVBoxLayout(self._chat_container)
        self._chat_layout.setContentsMargins(10, 10, 10, 10)
        self._chat_layout.setSpacing(8)
        self._chat_layout.addStretch(1)
        scroll.setWidget(self._chat_container)
        self._chat_scroll = scroll
        rl.addWidget(scroll, 1)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("e.g. remove marked rows, set Sales to 0, cap outliers…")
        self.cmd_input.returnPressed.connect(self._on_submit_input)
        input_row.addWidget(self.cmd_input, 1)

        self._send_btn = QPushButton("Apply")
        self._send_btn.clicked.connect(self._on_submit_input)
        input_row.addWidget(self._send_btn)
        rl.addLayout(input_row)

        self._main_split.addWidget(self._right_panel)
        self._main_split.setSizes([780, 340])
        root.addWidget(self._main_split, 1)

        self.apply_theme()
        self._append_chat(
            "assistant",
            "Open a CSV/Excel file (or switch here with an active project). Click any bar, bin, or scatter point to mark it, then tell me how to change the DataFrame.",
        )

    def _make_kpi(self, title: str, value: str, parent_layout: QHBoxLayout) -> QLabel:
        box = QFrame()
        box.setObjectName("biKpiBox")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(12, 5, 12, 5)
        bl.setSpacing(1)
        t = QLabel(title)
        v = QLabel(value)
        bl.addWidget(t)
        bl.addWidget(v)
        self._kpi_boxes.append(box)
        self._kpi_titles.append(t)
        self._kpi_values.append(v)
        parent_layout.addWidget(box)
        return v

    # --------------------------------------------------------- data loading

    def load_dataframe(self, df: pd.DataFrame, name: str = "dataset") -> None:
        self._session = DataFrameSession(df, name=name)
        self._selection = SelectionContext()
        self._file_label.setText(f"{name}")
        self._populate_column_combos(reset=True)
        self._update_kpis_and_buttons()
        self._refresh_chart()
        self._refresh_table()
        self._append_chat("assistant", f"Loaded **{name}** (**{len(df):,} rows × {len(df.columns)} cols**). Original file stays untouched — all edits support Undo/Redo.")

    def load_file(self, path: str | Path) -> bool:
        p = Path(path)
        if not p.is_file():
            return False
        try:
            suffix = p.suffix.lower()
            if suffix == ".tsv":
                df = pd.read_csv(p, sep="\t")
            elif suffix in (".xlsx", ".xlsm", ".xls"):
                df = pd.read_excel(p)
            else:
                df = pd.read_csv(p)
        except Exception as exc:
            QMessageBox.warning(self, "BI Studio", f"Could not load file:\n{exc}")
            return False
        self.load_dataframe(df, name=p.name)
        return True

    def _open_file_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Dataset in BI Studio",
            "",
            "Data Files (*.csv *.tsv *.xlsx *.xlsm *.xls);;All Files (*)",
        )
        if path:
            self.load_file(path)

    def _populate_column_combos(self, *, reset: bool = False) -> None:
        if not self._session:
            return
        cols = list(self._session.df.columns)
        prev_x = self.x_combo.currentText()
        prev_y = self.y_combo.currentText()
        self.x_combo.blockSignals(True)
        self.y_combo.blockSignals(True)
        self.x_combo.clear()
        self.y_combo.clear()
        self.x_combo.addItems(cols)
        self.y_combo.addItem("(count)")
        self.y_combo.addItems(cols)

        if not reset and prev_x in cols:
            self.x_combo.setCurrentText(prev_x)
        else:
            cat_cols = [c for c in cols if not pd.api.types.is_numeric_dtype(self._session.df[c])]
            if cat_cols:
                self.x_combo.setCurrentText(cat_cols[0])
        if not reset and prev_y in cols:
            self.y_combo.setCurrentText(prev_y)
        else:
            num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(self._session.df[c])]
            if num_cols:
                self.y_combo.setCurrentText(num_cols[0])
                self.agg_combo.setCurrentText("sum")
        self.x_combo.blockSignals(False)
        self.y_combo.blockSignals(False)

    # --------------------------------------------------------- rendering

    def _current_request(self) -> ChartRequest:
        raw_limit = self.limit_combo.currentText()
        limit = None if raw_limit == "All" else int(raw_limit)
        y_raw = self.y_combo.currentText()
        y_col = None if y_raw in ("", "(count)") else y_raw
        return ChartRequest(
            kind=self.kind_combo.currentText(),  # type: ignore[arg-type]
            x_col=self.x_combo.currentText(),
            y_col=y_col,
            aggregate=self.agg_combo.currentText(),  # type: ignore[arg-type]
            sort=self.sort_combo.currentText(),  # type: ignore[arg-type]
            limit=limit,
        )

    def _refresh_chart(self) -> None:
        if not self._session:
            return
        data = build_chart_data(self._session.df, self._current_request())
        self.canvas.render_chart(data)

    def _refresh_table(self) -> None:
        if not self._session:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return
        df = self._session.df.head(_MAX_TABLE_ROWS)
        self.table.setRowCount(len(df))
        self.table.setColumnCount(len(df.columns))
        self.table.setHorizontalHeaderLabels([str(c) for c in df.columns])
        hdr = self.table.horizontalHeader()
        if len(df.columns) <= 8:
            hdr.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        else:
            hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            hdr.setStretchLastSection(True)
        for r_idx, row in enumerate(df.itertuples(index=False, name=None)):
            for c_idx, val in enumerate(row):
                txt = "" if pd.isna(val) else str(val)
                self.table.setItem(r_idx, c_idx, QTableWidgetItem(txt))

    def _update_kpis_and_buttons(self) -> None:
        if not self._session:
            return
        df = self._session.df
        total_cells = max(1, len(df) * len(df.columns))
        miss_pct = float(df.isna().sum().sum()) / total_cells * 100.0
        dups = int(df.duplicated().sum())
        self._kpi_rows.setText(f"{len(df):,}")
        self._kpi_cols.setText(f"{len(df.columns)}")
        self._kpi_miss.setText(f"{miss_pct:.1f}%")
        self._kpi_dups.setText(f"{dups:,}")
        self._kpi_marked.setText(f"{len(self._selection.row_indices):,}")
        self._kpi_undo.setText(f"{self._session.undo_count}")
        self.undo_btn.setEnabled(self._session.can_undo)
        self.redo_btn.setEnabled(self._session.can_redo)
        self.reset_btn.setEnabled(self._session.can_undo)
        self.export_btn.setEnabled(True)
        self.analyze_btn.setEnabled(True)

    # --------------------------------------------------------- interactions

    def _on_selection_changed(self, selection: SelectionContext) -> None:
        self._selection = selection
        self._selection_chip.setText(selection.summary() if selection.has_selection else "No points marked on chart")
        self._kpi_marked.setText(f"{len(selection.row_indices):,}")

    def _on_submit_input(self) -> None:
        text = self.cmd_input.text().strip()
        if not text:
            return
        self.cmd_input.clear()
        self._run_command(text)

    def _run_command(self, text: str) -> Optional[MutationResult]:
        if not self._session:
            self._append_chat("assistant", "Load a dataset first before running commands.")
            return None
        prefix = f" [Marked: {self._selection.summary()}]" if self._selection.has_selection else ""
        self._append_chat("user", text + prefix)
        res = self._session.apply_command(text, self._selection)
        self._after_mutation(res)
        return res

    def _after_mutation(self, res: MutationResult) -> None:
        self._append_chat("assistant", res.summary)
        if res.changed:
            self._populate_column_combos(reset=False)
            self._refresh_chart()
            self._refresh_table()
        self._update_kpis_and_buttons()

    def _on_undo(self) -> None:
        if self._session:
            self._after_mutation(self._session.undo())

    def _on_redo(self) -> None:
        if self._session:
            self._after_mutation(self._session.redo())

    def _on_reset(self) -> None:
        if self._session:
            self._after_mutation(self._session.reset())

    def _on_export(self) -> None:
        if not self._session:
            return
        default_name = f"{Path(self._session.name).stem}_clean.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Save Clean CSV", default_name, "CSV Files (*.csv)")
        if not path:
            return
        try:
            self._session.df.to_csv(path, index=False)
            self._append_chat("assistant", f"Saved clean dataset (**{len(self._session.df):,} rows**) to `{Path(path).name}`.")
        except Exception as exc:
            QMessageBox.warning(self, "Save Failed", f"Could not save CSV:\n{exc}")

    def _on_analyze(self) -> None:
        if self._session:
            self.analyze_requested.emit(self._session.df.copy())

    def _append_chat(self, role: str, text: str) -> None:
        self._chat_lines.append((role, text))
        lbl = QLabel(text)
        lbl.setTextFormat(Qt.TextFormat.MarkdownText)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lbl.setStyleSheet(self._bubble_style(role))
        self._chat_bubbles.append((role, lbl))
        self._chat_layout.insertWidget(self._chat_layout.count() - 1, lbl)
        sb = self._chat_scroll.verticalScrollBar()
        sb.setValue(sb.maximum())
