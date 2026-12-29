from __future__ import annotations

import pandas as pd
from PyQt6.QtWidgets import QApplication

from app.components.bi_studio.bi_studio_view import BIStudioView
from app.services.bi_studio.chart_data import ChartRequest, build_chart_data
from app.services.bi_studio.mutator import DataFrameSession, SelectionContext

_APP: QApplication | None = None


def _app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Region": ["North", "North", "South", "West", "West"],
            "Sales": [100.0, 200.0, 150.0, 300.0, 9999.0],
            "Units": [2, 4, 3, 5, 1],
        }
    )


def test_chart_data_maps_exact_row_indices_for_bar_scatter_and_histogram():
    df = _df()
    bar = build_chart_data(df, ChartRequest(kind="bar", x_col="Region", y_col="Sales", aggregate="sum", sort="value_desc"))
    west_idx = bar.labels.index("West")
    assert bar.point_row_indices[west_idx] == [3, 4]

    scatter = build_chart_data(df, ChartRequest(kind="scatter", x_col="Units", y_col="Sales"))
    assert len(scatter.x_values) == 5
    assert scatter.point_row_indices[4] == [4]

    hist = build_chart_data(df, ChartRequest(kind="histogram", x_col="Sales", limit=5))
    assert sum(len(g) for g in hist.point_row_indices) == 5


def test_dataframe_session_remove_cap_transform_and_undo_redo():
    session = DataFrameSession(_df(), "sales.csv")
    sel = SelectionContext(chart_kind="scatter", x_col="Units", y_col="Sales", point_labels=["row #4"], row_indices=[4])

    r_cap = session.apply_command("cap outliers", sel)
    assert r_cap.ok and r_cap.changed
    assert float(session.df.loc[4, "Sales"]) < 9999.0

    r_undo = session.apply_command("undo")
    assert r_undo.ok and float(session.df.loc[4, "Sales"]) == 9999.0

    r_del = session.apply_command("remove marked rows", sel)
    assert r_del.ok and len(session.df) == 4

    r_mul = session.apply_command("multiply Sales by 2")
    assert r_mul.ok and float(session.df.loc[0, "Sales"]) == 200.0

    r_reset = session.apply_command("reset to original")
    assert r_reset.ok and len(session.df) == 5


def test_bi_studio_view_loads_renders_and_mutates_live():
    app = _app()
    view = BIStudioView()
    view.load_dataframe(_df(), "sales.csv")
    app.processEvents()

    assert view._kpi_rows.text() == "5"
    assert view.canvas._data is not None

    # Simulate marking row group for West via selection context.
    west_idx = view.canvas._data.labels.index("West")
    view.canvas._marked_points = {west_idx}
    view.canvas._emit_selection()
    assert len(view._selection.row_indices) == 2

    res = view._run_command("remove marked rows")
    assert res is not None and res.changed
    assert view._kpi_rows.text() == "3"
    assert view.undo_btn.isEnabled()

    view._on_undo()
    assert view._kpi_rows.text() == "5"


def test_bi_studio_apply_theme_switches_light_and_dark_charts():
    from PyQt6.QtGui import QColor

    from app.theme.theme_manager import apply_theme

    app = _app()
    view = BIStudioView()
    view.load_dataframe(_df(), "sales.csv")
    app.processEvents()

    # Light mode: white plot canvas and high-contrast amber selection chip.
    apply_theme(app, "light")
    view.apply_theme()
    for kind in ("bar", "line", "scatter"):
        view.kind_combo.setCurrentText(kind)
        view.canvas._marked_points = {0}
        view.canvas._redraw()
        app.processEvents()
        bg = view.canvas.plot.backgroundBrush().color()
        assert QColor(bg).lightness() > 240
    assert "#b45309" in view._selection_chip.styleSheet()

    # Dark mode: deep slate plot canvas and bright amber selection chip.
    apply_theme(app, "dark")
    view.apply_theme()
    view.kind_combo.setCurrentText("bar")
    app.processEvents()
    bg_dark = view.canvas.plot.backgroundBrush().color()
    assert QColor(bg_dark).lightness() < 40
    assert "#fcd34d" in view._selection_chip.styleSheet()
