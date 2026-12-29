from __future__ import annotations

import pandas as pd

from app.engines.bi_studio.service import (
    BIChartRequest,
    BISelection,
    BIStudioSession,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Region": ["North", "North", "South", "West", "West", "West"],
            "Sales": [100.0, 200.0, 150.0, 300.0, 9999.0, None],
            "Units": [2, 4, 3, 5, 1, 2],
        }
    )


def test_chart_returns_exact_row_indices_for_marked_bars():
    session = BIStudioSession("d1", "sales.csv", _sample_df())
    chart = session.chart(
        BIChartRequest(kind="bar", x_col="Region", y_col="Sales", aggregate="sum", sort="value_desc")
    )
    west = next(p for p in chart.points if p.label == "West")
    assert west.row_indices == [3, 4, 5]
    assert chart.title == "sum(Sales) by Region"


def test_marked_remove_cap_fill_and_undo_redo_cycle():
    session = BIStudioSession("d1", "sales.csv", _sample_df())

    # Mark extreme outlier row #4 and delete it.
    sel = BISelection(chart_kind="scatter", x_col="Units", y_col="Sales", point_labels=["row #4"], row_indices=[4])
    res_del = session.mutate("remove these marked rows", sel)
    assert res_del.ok and res_del.changed
    assert res_del.state.row_count == 5

    # Undo restores row #4.
    res_undo = session.undo()
    assert res_undo.ok and res_undo.state.row_count == 6
    assert res_undo.state.can_redo is True

    # Redo removes row #4 again.
    res_redo = session.redo()
    assert res_redo.ok and res_redo.state.row_count == 5

    # Fill missing Sales with median.
    res_fill = session.mutate("fill missing with median")
    assert res_fill.ok and res_fill.changed
    assert res_fill.state.missing_percentage == 0.0

    # Reset restores original 6 rows.
    res_reset = session.reset()
    assert res_reset.ok and res_reset.state.row_count == 6


def test_keep_only_set_replace_rename_and_drop_column():
    session = BIStudioSession("d1", "sales.csv", _sample_df())
    sel = BISelection(chart_kind="bar", x_col="Region", point_labels=["North"], row_indices=[0, 1])

    r_set = session.mutate("set Units to 10 for marked", sel)
    assert r_set.ok and r_set.changed
    assert session.df.loc[0, "Units"] == 10
    assert session.df.loc[2, "Units"] == 3

    r_rep = session.mutate("replace 'North' with 'Northern' in Region")
    assert r_rep.ok and r_rep.changed
    assert (session.df["Region"] == "Northern").sum() == 2

    r_ren = session.mutate("rename Units to Qty")
    assert r_ren.ok and "Qty" in r_ren.state.columns

    r_keep = session.mutate("keep only marked", sel)
    assert r_keep.ok and r_keep.state.row_count == 2

    r_drop = session.mutate("drop column Qty")
    assert r_drop.ok and "Qty" not in r_drop.state.columns


def test_cap_outliers_iqr_and_inspect():
    session = BIStudioSession("d1", "sales.csv", _sample_df())
    sel = BISelection(chart_kind="scatter", x_col="Units", y_col="Sales", point_labels=["row #4"], row_indices=[4])
    r_info = session.mutate("inspect marked", sel)
    assert r_info.ok and not r_info.changed
    assert "9999" in r_info.summary

    r_cap = session.mutate("cap outliers", sel)
    assert r_cap.ok and r_cap.changed
    assert float(session.df.loc[4, "Sales"]) < 9999.0
