"""Hardware-accelerated interactive chart canvas powered by pyqtgraph.

Supports click-to-mark bars, histogram bins, line markers, and scatter points,
plus optional box/region selection on scatter plots. Every mark resolves to the
exact underlying DataFrame row indices.
"""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.services.bi_studio.chart_data import ChartData
from app.services.bi_studio.mutator import SelectionContext
from app.theme.dark_theme import DarkTheme


def _is_light_theme() -> bool:
    return QColor(DarkTheme.BACKGROUND).lightness() > 128


class _CompactAxisItem(pg.AxisItem):
    """Y-axis formatting large numbers as 250K / 1.2M instead of 250000."""

    def tickStrings(self, values, scale, spacing):  # type: ignore[override]
        return [_format_compact(v * scale) for v in values]


def _format_compact(val: float) -> str:
    abs_v = abs(val)
    if abs_v >= 1_000_000_000:
        return f"{val / 1_000_000_000:.1f}".rstrip("0").rstrip(".") + "B"
    if abs_v >= 1_000_000:
        return f"{val / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if abs_v >= 1_000:
        return f"{val / 1_000:.1f}".rstrip("0").rstrip(".") + "K"
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.1f}"


def _theme_tokens() -> dict[str, object]:
    if _is_light_theme():
        return {
            "bg": DarkTheme.CARD,
            "axis_line": "#cbd5e1",
            "axis_text": "#475569",
            "grid_alpha": 0.16,
            "bar_top": QColor("#4f46e5"),
            "bar_bottom": QColor(129, 140, 248, 205),
            "bar_edge": "#4338ca",
            "bar_dim": QColor(99, 102, 241, 118),
            "line_color": QColor("#0284c7"),
            "line_fill": QColor(2, 132, 199, 44),
            "scatter_color": QColor(79, 70, 229, 215),
            "marked_top": QColor("#f59e0b"),
            "marked_bottom": QColor("#d97706"),
            "marked_edge": QColor("#92400e"),
            "marked_text": "#b45309",
            "chip_bg": "rgba(245, 158, 11, 0.14)",
            "chip_fg": "#b45309",
            "halo": DarkTheme.CARD,
        }
    return {
        "bg": "#111520",
        "axis_line": "#2d3548",
        "axis_text": "#94a3b8",
        "grid_alpha": 0.18,
        "bar_top": QColor("#818cf8"),
        "bar_bottom": QColor(79, 70, 229, 185),
        "bar_edge": "#6366f1",
        "bar_dim": QColor(99, 102, 241, 105),
        "line_color": QColor("#38bdf8"),
        "line_fill": QColor(56, 189, 248, 52),
        "scatter_color": QColor(56, 189, 248, 220),
        "marked_top": QColor("#fbbf24"),
        "marked_bottom": QColor("#d97706"),
        "marked_edge": QColor("#fef3c7"),
        "marked_text": "#fcd34d",
        "chip_bg": "rgba(245, 158, 11, 0.18)",
        "chip_fg": "#fcd34d",
        "halo": "#111520",
    }


class InteractiveChartCanvas(QWidget):
    """Interactive pyqtgraph widget with click-to-mark and range selection."""

    selection_changed = pyqtSignal(object)  # SelectionContext

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data: ChartData | None = None
        self._marked_points: set[int] = set()
        self._region: pg.LinearRegionItem | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        header = QHBoxLayout()
        self._title_label = QLabel("Load a dataset to draw an interactive chart")
        header.addWidget(self._title_label, 1)

        self._hover_label = QLabel("Click bars/points to mark them for the chatbot")
        header.addWidget(self._hover_label)

        self._region_btn = QPushButton("Box Select X")
        self._region_btn.setCheckable(True)
        self._region_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._region_btn.toggled.connect(self._toggle_region_select)
        header.addWidget(self._region_btn)
        layout.addLayout(header)

        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget(axisItems={"left": _CompactAxisItem(orientation="left")})
        plot_item = self.plot.getPlotItem()
        plot_item.setMenuEnabled(False)
        plot_item.hideButtons()
        plot_item.setContentsMargins(6, 10, 12, 6)
        self.plot.scene().sigMouseClicked.connect(self._on_mouse_clicked)
        layout.addWidget(self.plot, 1)

        self.apply_theme()

    def apply_theme(self) -> None:
        """Restyle canvas chrome, plot surface, axes, and active marks for the current theme."""
        t = _theme_tokens()
        self._title_label.setStyleSheet(
            f"color: {DarkTheme.TEXT}; font-size: 13px; font-weight: 700; border: none;"
        )
        self._hover_label.setStyleSheet(
            f"color: {DarkTheme.TEXT_MUTED}; font-size: 11px; border: none;"
        )
        self._region_btn.setStyleSheet(f"""
            QPushButton {{
                background: {DarkTheme.CARD}; color: {DarkTheme.TEXT_MUTED};
                border: 1px solid {DarkTheme.BORDER}; border-radius: 6px;
                padding: 3px 9px; font-size: 11px; font-weight: 600;
            }}
            QPushButton:hover {{ border-color: {DarkTheme.ACCENT}; color: {DarkTheme.TEXT}; }}
            QPushButton:checked {{
                background: {t['chip_bg']}; color: {t['chip_fg']};
                border-color: #d97706;
            }}
        """)
        self.plot.setBackground(str(t["bg"]))
        self.plot.showGrid(x=False, y=True, alpha=float(t["grid_alpha"]))
        for axis_name in ("left", "bottom"):
            axis = self.plot.getPlotItem().getAxis(axis_name)
            axis.setPen(pg.mkPen(str(t["axis_line"]), width=1))
            axis.setTextPen(pg.mkPen(str(t["axis_text"])))
            axis.setStyle(tickLength=-4, tickTextOffset=6)
            font = QFont()
            font.setPixelSize(11)
            axis.setTickFont(font)
        self._redraw(keep_region=self._region is not None)

    def render_chart(self, data: ChartData, *, preserve_mark: bool = False) -> None:
        self._data = data
        if not preserve_mark:
            self._marked_points.clear()
        self._region_btn.setChecked(False)
        self._region = None

        self._title_label.setText(data.title)
        self._region_btn.setVisible(data.kind in ("scatter", "histogram", "bar", "line") and bool(data.x_values))

        self._redraw()
        if data.warning:
            self._hover_label.setText(data.warning)
        elif data.truncated:
            self._hover_label.setText(f"Showing {len(data.x_values):,} points (sampled for speed) · click to mark")
        else:
            self._hover_label.setText("Click bars/points to mark them · use Box Select X for a range")

        if not preserve_mark:
            self._emit_selection()

    def clear_selection(self) -> None:
        self._marked_points.clear()
        if self._region is not None:
            self._region_btn.setChecked(False)
        self._redraw()
        self._emit_selection()

    def current_selection(self) -> SelectionContext:
        if not self._data or not self._marked_points:
            return SelectionContext()
        ordered = sorted(p for p in self._marked_points if 0 <= p < len(self._data.point_row_indices))
        labels: list[str] = []
        row_indices: list[int] = []
        for idx in ordered:
            labels.append(self._data.labels[idx])
            row_indices.extend(self._data.point_row_indices[idx])
        return SelectionContext(
            chart_kind=self._data.kind,
            x_col=self._data.x_col,
            y_col=self._data.y_col,
            aggregate=self._data.aggregate,
            point_labels=labels,
            row_indices=row_indices,
        )

    def _emit_selection(self) -> None:
        self.selection_changed.emit(self.current_selection())

    def _toggle_region_select(self, enabled: bool) -> None:
        if not self._data or not self._data.x_values:
            return
        if enabled:
            xs = self._data.x_values
            lo, hi = float(min(xs)), float(max(xs))
            span = max(hi - lo, 1.0)
            self._region = pg.LinearRegionItem(
                values=[lo + span * 0.25, lo + span * 0.75],
                brush=pg.mkBrush(245, 158, 11, 45),
                pen=pg.mkPen("#f59e0b", width=1.5),
            )
            self._region.sigRegionChangeFinished.connect(self._apply_region_selection)
            self.plot.addItem(self._region)
            self._apply_region_selection()
        elif self._region is not None:
            self.plot.removeItem(self._region)
            self._region = None

    def _apply_region_selection(self) -> None:
        if not self._data or self._region is None:
            return
        lo, hi = self._region.getRegion()
        self._marked_points = {
            i for i, x in enumerate(self._data.x_values) if lo <= x <= hi
        }
        self._redraw(keep_region=True)
        self._emit_selection()

    def _redraw(self, *, keep_region: bool = False) -> None:
        saved_region = self._region if keep_region else None
        self.plot.clear()
        data = self._data
        if not data or not data.x_values:
            return

        t = _theme_tokens()
        has_mark = bool(self._marked_points)
        xs = np.asarray(data.x_values, dtype=float)
        ys = np.asarray(data.y_values, dtype=float)
        bottom = self.plot.getPlotItem().getAxis("bottom")
        left = self.plot.getPlotItem().getAxis("left")
        label_color = str(t["axis_text"])
        left.setLabel(data.y_col if data.kind == "scatter" else data.aggregate, color=label_color)
        bottom.setLabel(data.x_col, color=label_color)
        halo_color = str(t["halo"])
        marked_top = t["marked_top"]
        marked_bottom = t["marked_bottom"]
        marked_edge = t["marked_edge"]
        bar_top = t["bar_top"]
        bar_bottom = t["bar_bottom"]
        bar_dim = t["bar_dim"]

        if data.kind in ("bar", "histogram"):
            max_lbl = 9 if len(data.labels) >= 7 else 13
            ticks = [
                (float(i), lbl if len(lbl) <= max_lbl else lbl[: max_lbl - 1].rstrip() + "…")
                for i, lbl in enumerate(data.labels)
            ]
            # Keep tick labels readable when there are many categories.
            if len(ticks) > 16:
                step = max(1, len(ticks) // 12)
                ticks = ticks[::step]
            bottom.setTicks([ticks])
            brushes: list[QBrush] = []
            pens = []
            for i in range(len(xs)):
                h = float(ys[i])
                if i in self._marked_points:
                    grad = QLinearGradient(0.0, 0.0, 0.0, h if abs(h) > 1e-6 else 1.0)
                    grad.setColorAt(0.0, marked_bottom)  # type: ignore[arg-type]
                    grad.setColorAt(1.0, marked_top)  # type: ignore[arg-type]
                    brushes.append(QBrush(grad))
                    pens.append(pg.mkPen(marked_edge, width=1.5))
                elif has_mark:
                    brushes.append(pg.mkBrush(bar_dim))
                    pens.append(pg.mkPen(None))
                else:
                    grad = QLinearGradient(0.0, 0.0, 0.0, h if abs(h) > 1e-6 else 1.0)
                    grad.setColorAt(0.0, bar_bottom)  # type: ignore[arg-type]
                    grad.setColorAt(1.0, bar_top)  # type: ignore[arg-type]
                    brushes.append(QBrush(grad))
                    pens.append(pg.mkPen(None))
            bar = pg.BarGraphItem(x=xs, height=ys, width=0.66, brushes=brushes, pens=pens)
            bar.setZValue(10)
            self.plot.addItem(bar)

            # Floating value labels when the bar count stays clean & legible
            if len(xs) <= 16:
                val_font = QFont()
                val_font.setPixelSize(10)
                val_font.setBold(True)
                for i in range(len(xs)):
                    y_val = float(ys[i])
                    is_marked = i in self._marked_points
                    txt_color = str(t["marked_text"]) if is_marked else label_color
                    item = pg.TextItem(
                        text=_format_compact(y_val),
                        color=txt_color,
                        anchor=(0.5, 1.15 if y_val >= 0 else -0.15),
                    )
                    item.setFont(val_font)
                    item.setPos(float(xs[i]), y_val)
                    item.setZValue(15)
                    self.plot.addItem(item)

            if len(ys) > 0:
                y_min = float(np.min(ys))
                y_max = float(np.max(ys))
                vb = self.plot.getPlotItem().vb
                vb.setXRange(-0.6, max(float(len(xs)) - 0.4, 0.6), padding=0.0)
                if y_min >= 0:
                    vb.setYRange(0.0, max(y_max * 1.18, 1.0), padding=0.0)
                else:
                    pad = max((y_max - y_min) * 0.16, 1.0)
                    vb.setYRange(y_min - pad, y_max + pad, padding=0.0)
        elif data.kind == "line":
            max_lbl = 9 if len(data.labels) >= 7 else 13
            ticks = [
                (float(i), lbl if len(lbl) <= max_lbl else lbl[: max_lbl - 1].rstrip() + "…")
                for i, lbl in enumerate(data.labels)
            ]
            if len(ticks) > 16:
                step = max(1, len(ticks) // 12)
                ticks = ticks[::step]
            bottom.setTicks([ticks])
            line_color = t["line_color"]
            line_fill = t["line_fill"]
            curve = self.plot.plot(
                xs,
                ys,
                pen=pg.mkPen(line_color, width=2.8),
                fillLevel=0.0,
                brush=pg.mkBrush(line_fill),
            )
            curve.setZValue(10)
            brushes = [
                pg.mkBrush(marked_top if i in self._marked_points else line_color)
                for i in range(len(xs))
            ]
            sizes = [13 if i in self._marked_points else 9 for i in range(len(xs))]
            scatter_pens = [
                pg.mkPen(marked_edge if i in self._marked_points else halo_color, width=2.0 if i in self._marked_points else 1.8)
                for i in range(len(xs))
            ]
            scatter = pg.ScatterPlotItem(x=xs, y=ys, brush=brushes, size=sizes, pen=scatter_pens)
            scatter.setZValue(12)
            self.plot.addItem(scatter)

            if len(xs) <= 12:
                val_font = QFont()
                val_font.setPixelSize(10)
                val_font.setBold(True)
                for i in range(len(xs)):
                    y_val = float(ys[i])
                    is_marked = i in self._marked_points
                    item = pg.TextItem(
                        text=_format_compact(y_val),
                        color=str(t["marked_text"]) if is_marked else label_color,
                        anchor=(0.5, 1.35),
                    )
                    item.setFont(val_font)
                    item.setPos(float(xs[i]), y_val)
                    item.setZValue(15)
                    self.plot.addItem(item)

            if len(ys) > 0:
                y_min = float(np.min(ys))
                y_max = float(np.max(ys))
                vb = self.plot.getPlotItem().vb
                pad = max((y_max - y_min) * 0.25, abs(y_max) * 0.12, 1.0)
                vb.setXRange(-0.4, max(float(len(xs)) - 0.6, 0.6), padding=0.0)
                vb.setYRange(0.0 if y_min >= 0 and y_min < y_max * 0.5 else y_min - pad, y_max + pad, padding=0.0)
        else:  # scatter
            bottom.setTicks(None)
            scatter_color = t["scatter_color"]
            brushes = [
                pg.mkBrush(marked_top if i in self._marked_points else (bar_dim if has_mark else scatter_color))
                for i in range(len(xs))
            ]
            sizes = [13 if i in self._marked_points else 9 for i in range(len(xs))]
            scatter_pens = [
                pg.mkPen(marked_edge if i in self._marked_points else halo_color, width=2.0 if i in self._marked_points else 1.2)
                for i in range(len(xs))
            ]
            scatter = pg.ScatterPlotItem(x=xs, y=ys, brush=brushes, size=sizes, pen=scatter_pens)
            scatter.setZValue(12)
            self.plot.addItem(scatter)
            if len(xs) > 0 and len(ys) > 0:
                x_min, x_max = float(np.min(xs)), float(np.max(xs))
                y_min, y_max = float(np.min(ys)), float(np.max(ys))
                x_pad = max((x_max - x_min) * 0.08, 1.0)
                y_pad = max((y_max - y_min) * 0.12, 1.0)
                vb = self.plot.getPlotItem().vb
                vb.setXRange(x_min - x_pad, x_max + x_pad, padding=0.0)
                vb.setYRange(y_min - y_pad, y_max + y_pad, padding=0.0)

        if saved_region is not None:
            self._region = saved_region
            self.plot.addItem(saved_region)

    def _on_mouse_clicked(self, event) -> None:
        if not self._data or not self._data.x_values or event.button() != Qt.MouseButton.LeftButton:
            return
        if self._region is not None:
            return
        vb = self.plot.getPlotItem().vb
        if not self.plot.sceneBoundingRect().contains(event.scenePos()):
            return
        pos = vb.mapSceneToView(event.scenePos())
        vx, vy = float(pos.x()), float(pos.y())

        data = self._data
        idx: int | None = None
        if data.kind in ("bar", "histogram", "line"):
            nearest = int(round(vx))
            if 0 <= nearest < len(data.x_values) and abs(vx - nearest) <= 0.45:
                idx = nearest
        else:
            # Normalized nearest-point pick in current viewport coordinates.
            (xmin, xmax), (ymin, ymax) = vb.viewRange()
            xr = max(xmax - xmin, 1e-9)
            yr = max(ymax - ymin, 1e-9)
            xs = np.asarray(data.x_values, dtype=float)
            ys = np.asarray(data.y_values, dtype=float)
            dist = np.hypot((xs - vx) / xr, (ys - vy) / yr)
            best = int(np.argmin(dist))
            if float(dist[best]) <= 0.06:
                idx = best

        if idx is None:
            return
        if idx in self._marked_points:
            self._marked_points.remove(idx)
        else:
            self._marked_points.add(idx)
        self._hover_label.setText(f"Marked: {data.point_descriptions[idx]}")
        self._redraw()
        self._emit_selection()
