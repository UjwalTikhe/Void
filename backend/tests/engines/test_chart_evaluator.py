from __future__ import annotations

import pandas as pd
import pytest

from app.core.exceptions import ChartBuildError
from app.engines.charts.evaluator import (
    MAX_POINTS,
    EvaluatedChart,
    columns_from_frame,
    distinct_values,
    evaluate,
    explanation_of,
)
from app.engines.charts.schemas import (
    Aggregate,
    ChartField,
    ChartFilter,
    ChartKind,
    ChartSpec,
    FilterOp,
)


def field(name: str, semantic: str = "categorical") -> ChartField:
    return ChartField(name=name, column=name, semantic_type=semantic)


@pytest.fixture
def frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Order Date": pd.to_datetime(
                ["2023-01-05", "2024-06-01", "2024-07-15", "2025-02-11", "2025-03-02"]
            ),
            "Region": ["North", "South", "North", "West", "west"],
            "Channel": ["Online", "Retail", "Retail", "Retail", "Online"],
            "Sales": [1200.0, 900.0, 300.0, 450.0, 100.0],
            "Units": [3, 7, 2, 12, 1],
        }
    )


def totals_by_region(**overrides) -> ChartSpec:
    spec = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.SUM,
        sort="value_desc",
    )
    return spec.model_copy(update=overrides)


def test_groups_and_totals_are_exact(frame: pd.DataFrame):
    result = evaluate(totals_by_region(), frame)
    assert [(point.x, point.y) for point in result.points] == [
        ("North", 1500.0),
        ("South", 900.0),
        ("West", 550.0),
    ]
    assert result.row_count == 5
    assert result.group_count == 3
    assert result.truncated is False


def test_spelling_differences_fold_into_one_group(frame: pd.DataFrame):
    result = evaluate(totals_by_region(sort="x"), frame)
    assert [point.x for point in result.points] == ["North", "South", "West"]
    assert [point.x_raw for point in result.points] == ["north", "south", "west"]


def test_the_source_frame_is_never_edited(frame: pd.DataFrame):
    before = frame.copy(deep=True)
    spec = totals_by_region(
        filters=[
            ChartFilter(field=field("Region"), op=FilterOp.NOT_IN, values=["North"], label="Excludes North")
        ]
    )
    evaluate(spec, frame)
    pd.testing.assert_frame_equal(frame, before)


def test_excluding_values_only_hides_them_from_the_view(frame: pd.DataFrame):
    spec = totals_by_region(
        filters=[
            ChartFilter(field=field("Region"), op=FilterOp.NOT_IN, values=["north"], label="Excludes North")
        ]
    )
    result = evaluate(spec, frame)
    assert [point.x for point in result.points] == ["South", "West"]
    assert result.row_count == 3


def test_a_date_window_excludes_whole_years(frame: pd.DataFrame):
    spec = ChartSpec(
        kind=ChartKind.LINE,
        x=field("Order Date", "datetime"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.SUM,
        sort="x",
        filters=[
            ChartFilter(
                field=field("Order Date", "datetime"),
                op=FilterOp.NOT_BETWEEN,
                lower="2024-01-01",
                upper="2025-12-31",
                label="Excludes 2024-01-01 to 2025-12-31",
            )
        ],
    )
    result = evaluate(spec, frame)
    assert [(point.x, point.y) for point in result.points] == [("2023-01-05", 1200.0)]


def test_counting_rows_needs_no_measure(frame: pd.DataFrame):
    spec = ChartSpec(kind=ChartKind.BAR, x=field("Region"), aggregate=Aggregate.COUNT, sort="value_desc")
    result = evaluate(spec, frame)
    assert [(point.x, point.y) for point in result.points] == [
        ("North", 2.0),
        ("West", 2.0),
        ("South", 1.0),
    ]


def test_a_thousand_is_read_through_the_comma(frame: pd.DataFrame):
    spec = totals_by_region(
        filters=[
            ChartFilter(
                field=field("Sales", "numerical"),
                op=FilterOp.GT,
                lower="1,000",
                label="Sales: Above 1,000",
            )
        ]
    )
    result = evaluate(spec, frame)
    assert [(point.x, point.y) for point in result.points] == [("North", 1200.0)]


def test_an_unreadable_bound_says_so_instead_of_guessing(frame: pd.DataFrame):
    spec = totals_by_region(
        filters=[
            ChartFilter(
                field=field("Sales", "numerical"), op=FilterOp.GT, lower="enormous", label="Above enormous"
            )
        ]
    )
    with pytest.raises(ChartBuildError) as excinfo:
        evaluate(spec, frame)
    assert "could not read 'enormous'" in str(excinfo.value.detail)


def test_a_column_that_disappeared_is_reported(frame: pd.DataFrame):
    spec = totals_by_region(x=field("Territory"))
    with pytest.raises(ChartBuildError) as excinfo:
        evaluate(spec, frame)
    assert "Territory" in str(excinfo.value.detail)


def test_filters_that_hide_everything_explain_themselves(frame: pd.DataFrame):
    spec = totals_by_region(
        filters=[
            ChartFilter(field=field("Region"), op=FilterOp.NOT_IN,
                        values=["North", "South", "West"], label="Excludes everything")
        ]
    )
    result = evaluate(spec, frame)
    assert result.points == []
    assert result.row_count == 0
    assert result.warning is not None and "nothing to draw" in result.warning


def test_series_split_names_every_group(frame: pd.DataFrame):
    spec = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.SUM,
        series=field("Channel"),
        sort="x",
    )
    result = evaluate(spec, frame)
    assert result.series_names == ["Online", "Retail"]
    assert {point.series for point in result.points} == {"Online", "Retail"}
    online_north = next(p for p in result.points if p.x == "North" and p.series == "Online")
    assert online_north.y == 1200.0
    assert online_north.id != next(p for p in result.points if p.x == "North" and p.series == "Retail").id


def test_scatter_keeps_one_point_per_row():
    duplicate_rows = pd.DataFrame({"Units": [3, 3], "Sales": [10.0, 10.0]})
    spec = ChartSpec(
        kind=ChartKind.SCATTER,
        x=field("Units", "numerical"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.NONE,
        sort="none",
    )
    result = evaluate(spec, duplicate_rows)
    assert len(result.points) == 2
    assert len({point.id for point in result.points}) == 2
    assert all(isinstance(point.x, float) for point in result.points)


def test_limit_keeps_the_ranked_end(frame: pd.DataFrame):
    spec = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region"),
        aggregate=Aggregate.COUNT,
        sort="value_asc",
        limit=1,
    )
    result = evaluate(spec, frame)
    assert [(point.x, point.y) for point in result.points] == [("South", 1.0)]


def test_a_huge_grouping_is_truncated_with_a_warning():
    wide = pd.DataFrame({"Region": [f"place {i}" for i in range(MAX_POINTS + 100)], "Sales": 1.0})
    spec = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.SUM,
        sort="x",
    )
    result = evaluate(spec, wide)
    assert len(result.points) == MAX_POINTS
    assert result.truncated is True
    assert result.group_count == MAX_POINTS + 100
    assert result.warning is not None and "top 10" in result.warning


def test_negative_values_are_not_drawn_as_a_pie():
    losses = pd.DataFrame({"Region": ["North", "South"], "Sales": [10.0, -4.0]})
    spec = ChartSpec(
        kind=ChartKind.PIE,
        x=field("Region"),
        y=field("Sales", "numerical"),
        aggregate=Aggregate.SUM,
        sort="value_desc",
    )
    result = evaluate(spec, losses)
    assert result.warning is not None and "bar chart instead" in result.warning


def test_explanation_names_the_largest_and_keeps_the_promise(frame: pd.DataFrame):
    spec = totals_by_region(
        filters=[
            ChartFilter(field=field("Channel"), op=FilterOp.NOT_IN, values=["Retail"], label="Excludes Retail")
        ]
    )
    result = evaluate(spec, frame)
    text = explanation_of(spec, result)
    assert "The largest is North" in text
    assert "still present in the file" in text


def test_explanation_of_an_empty_chart_is_short():
    assert explanation_of(totals_by_region(), EvaluatedChart()) == "There is nothing to draw yet."


def test_column_types_prefer_the_stored_profile(frame: pd.DataFrame):
    resolved = columns_from_frame(frame, profiles={"Units": "categorical"})
    assert resolved["Units"] == "categorical"
    assert resolved["Sales"] == "numerical"
    assert resolved["Order Date"] == "datetime"
    assert resolved["Region"] == "categorical"


def test_dates_written_as_text_are_still_dates():
    text_dates = pd.DataFrame({"When": ["2024-01-01", "2024-02-01", "2024-03-01"]})
    assert columns_from_frame(text_dates)["When"] == "datetime"


def test_distinct_values_keep_the_file_spelling_and_drop_repeats():
    messy = pd.DataFrame({"Region": ["North", "north", "South ", "South", None, "East"]})
    assert distinct_values(messy, "Region") == ["North", "South", "East"]


def test_distinct_values_respect_the_limit():
    many = pd.DataFrame({"Region": [f"r{i}" for i in range(200)]})
    assert len(distinct_values(many, "Region", limit=10)) == 10
