from __future__ import annotations

import pytest

from app.core.exceptions import ChartBuildError
from app.engines.charts.fields import FieldIndex
from app.engines.charts.schemas import Aggregate, ChartKind, ChartSpec, ColumnInfo, FilterOp
from app.engines.charts.spec_builder import (
    apply_edit,
    build_spec,
    filters_from_selection,
    looks_like_a_chart_edit,
    parse_request,
    understanding_of,
    wants_a_chart,
)


@pytest.fixture
def index() -> FieldIndex:
    return FieldIndex(
        [
            ColumnInfo(
                name="Order Date",
                semantic_type="datetime",
                dtype="datetime64[ns]",
                values=["2023-01-05", "2024-06-01", "2025-02-11"],
            ),
            ColumnInfo(name="Region", semantic_type="categorical", dtype="object",
                       values=["North", "South", "East", "West"]),
            ColumnInfo(name="Sales", semantic_type="numerical", dtype="float64",
                       values=["1200", "900", "450"]),
            ColumnInfo(name="Units", semantic_type="numerical", dtype="int64",
                       values=["3", "7", "12"]),
        ]
    )


def test_wants_a_chart_separates_requests_from_questions():
    assert wants_a_chart("show me total sales by region as a bar chart")
    assert wants_a_chart("plot sales over time")
    assert wants_a_chart("draw sales by region")
    assert not wants_a_chart("what is a bar chart?")
    assert not wants_a_chart("explain how a random forest works")
    assert not wants_a_chart("why is my data imbalanced")


def test_a_bare_measure_and_grouping_is_still_a_request():
    # Beginners type the noun phrase with no verb at all.
    assert wants_a_chart("total sales by region")
    assert wants_a_chart("average units per channel")
    assert wants_a_chart("what are the total sales by region?")
    assert not wants_a_chart("the region column has four spellings of west")
    assert not wants_a_chart("thanks")


def test_only_chart_sentences_count_as_edits():
    assert looks_like_a_chart_edit("now exclude the 2024-2025 readings")
    assert looks_like_a_chart_edit("make it a pie chart")
    assert looks_like_a_chart_edit("put North back")
    assert looks_like_a_chart_edit("show sales by channel instead")
    assert not looks_like_a_chart_edit("what is overfitting?")
    assert not looks_like_a_chart_edit("how do I handle missing values")
    assert not looks_like_a_chart_edit("thanks, that helped")


def test_reads_a_grouped_total(index: FieldIndex):
    parsed = parse_request("show me total sales by region as a bar chart", index)
    spec = build_spec(parsed, index)
    assert spec.kind is ChartKind.BAR
    assert spec.x.name == "Region"
    assert spec.y is not None and spec.y.name == "Sales"
    assert spec.aggregate is Aggregate.SUM
    assert spec.title == "Total Sales by Region"


def test_reads_a_trend_over_time(index: FieldIndex):
    parsed = parse_request("plot sales over time", index)
    spec = build_spec(parsed, index)
    assert spec.kind is ChartKind.LINE
    assert spec.x.name == "Order Date"
    assert spec.y is not None and spec.y.name == "Sales"
    assert spec.sort == "x"


def test_counting_needs_no_measure_column(index: FieldIndex):
    parsed = parse_request("how many orders per region", index)
    spec = build_spec(parsed, index)
    assert spec.aggregate is Aggregate.COUNT
    assert spec.y is None
    assert spec.x.name == "Region"


def test_average_and_pie(index: FieldIndex):
    spec = build_spec(parse_request("average sales by region as a pie chart", index), index)
    assert spec.kind is ChartKind.PIE
    assert spec.aggregate is Aggregate.MEAN


def test_top_n_is_a_limit_not_a_maximum(index: FieldIndex):
    parsed = parse_request("show the top 3 regions by total sales", index)
    spec = build_spec(parsed, index)
    assert spec.limit == 3
    assert spec.sort == "value_desc"
    assert spec.aggregate is Aggregate.SUM


def test_scatter_uses_two_number_columns(index: FieldIndex):
    spec = build_spec(parse_request("scatter plot of units against sales", index), index)
    assert spec.kind is ChartKind.SCATTER
    assert spec.aggregate is Aggregate.NONE
    assert {spec.x.name, spec.y.name} == {"Units", "Sales"}


def test_exclude_year_range_becomes_a_date_window(index: FieldIndex):
    parsed = parse_request("show total sales by year, but exclude the 2024-2025 readings", index)
    spec = build_spec(parsed, index)
    assert len(spec.filters) == 1
    chart_filter = spec.filters[0]
    assert chart_filter.op is FilterOp.NOT_BETWEEN
    assert chart_filter.field.name == "Order Date"
    assert (chart_filter.lower, chart_filter.upper) == ("2024-01-01", "2025-12-31")
    assert chart_filter.label == "Excludes 2024-01-01 to 2025-12-31"


def test_exclude_named_values(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region, remove North and South", index), index)
    assert spec.filters[0].op is FilterOp.NOT_IN
    assert spec.filters[0].values == ["North", "South"]
    # The x column prefix is dropped because the chip already sits under that axis.
    assert spec.filters[0].label == "Excludes North, South"


def test_include_only(index: FieldIndex):
    spec = build_spec(parse_request("only show East and West in the sales by region chart", index), index)
    assert spec.filters[0].op is FilterOp.IN
    assert sorted(spec.filters[0].values) == ["East", "West"]


def test_numeric_comparison(index: FieldIndex):
    spec = build_spec(parse_request("chart sales by region for values greater than 1000", index), index)
    assert spec.filters[0].op is FilterOp.GT
    assert spec.filters[0].lower == "1000"
    assert spec.filters[0].field.name == "Sales"


def test_over_time_is_not_a_comparison(index: FieldIndex):
    spec = build_spec(parse_request("plot sales over time by region", index), index)
    assert spec.filters == []


def test_unknown_value_is_reported_not_guessed(index: FieldIndex):
    parsed = parse_request("total sales by region, exclude the purple ones", index)
    spec = build_spec(parsed, index)
    assert spec.filters == []
    assert parsed.unresolved
    note = understanding_of(spec, "sales.csv")
    assert "nothing in the source file is changed" in note.lower()


def test_edit_changes_chart_type(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region", index), index)
    edited, changes = apply_edit(spec, parse_request("make it a line chart", index, has_chart=True), index)
    assert edited.kind is ChartKind.LINE
    assert any("line" in change for change in changes)


def test_edit_adds_then_removes_a_filter(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region", index), index)
    edited, changes = apply_edit(spec, parse_request("now exclude North", index, has_chart=True), index)
    assert [item.values for item in edited.filters] == [["North"]]

    restored, changes = apply_edit(edited, parse_request("put North back", index, has_chart=True), index)
    assert restored.filters == []
    assert any("North" in change for change in changes)


def test_edit_clears_every_filter(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region, remove North and South", index), index)
    edited, changes = apply_edit(spec, parse_request("clear all filters", index, has_chart=True), index)
    assert edited.filters == []
    assert changes


def test_edit_that_changes_nothing_says_so(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region", index), index)
    edited, changes = apply_edit(spec, parse_request("thanks!", index, has_chart=True), index)
    assert edited == spec
    assert changes == ["Nothing in that message changed the chart."]


def test_selection_becomes_one_filter(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region", index), index)
    chart_filter = filters_from_selection(
        spec, [("north|north", "North", None), ("south|south", "South", None)], "exclude"
    )
    assert chart_filter is not None
    assert chart_filter.op is FilterOp.NOT_IN
    assert chart_filter.values == ["North", "South"]
    assert chart_filter.origin == "chart"
    assert chart_filter.label == "Excludes North, South"


def test_selection_can_narrow_instead(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region", index), index)
    chart_filter = filters_from_selection(spec, [("east|east", "East", None)], "include")
    assert chart_filter.op is FilterOp.IN
    assert chart_filter.label == "Only East"


def test_empty_dataset_refuses_to_guess():
    empty = FieldIndex([])
    with pytest.raises(ChartBuildError) as excinfo:
        build_spec(parse_request("show me a chart", empty), empty)
    assert "no readable columns" in str(excinfo.value.detail)


def test_understanding_names_the_source_and_the_promise(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region, remove North", index), index)
    text = understanding_of(spec, "sales.csv")
    assert "sum of Sales by Region" in text
    assert "Excludes North" in text
    assert "sales.csv" in text
    assert "Nothing in the source file is changed." in text


def test_defaults_pick_a_sensible_axis_when_nothing_is_named(index: FieldIndex):
    spec = build_spec(parse_request("draw me a chart of this data", index), index)
    assert isinstance(spec, ChartSpec)
    # The smallest grouping column beats a date column: four bars read better than
    # a line through every timestamp in the file.
    assert spec.kind is ChartKind.BAR
    assert spec.x.name == "Region"
    assert spec.y is not None and spec.y.name == "Sales"


def test_single_year_exclusion_becomes_a_date_window(index: FieldIndex):
    spec = build_spec(parse_request("total sales by year, exclude 2024", index), index)
    chart_filter = spec.filters[0]
    assert chart_filter.op is FilterOp.NOT_BETWEEN
    assert (chart_filter.lower, chart_filter.upper) == ("2024-01-01", "2024-12-31")


def test_naming_the_column_removes_its_filter(index: FieldIndex):
    spec = build_spec(parse_request("total sales by region, remove North", index), index)
    edited, changes = apply_edit(spec, parse_request("remove the filter on Region", index, has_chart=True), index)
    assert edited.filters == []
    assert changes == ["Stopped hiding North."]


def test_a_misread_phrase_is_reported_not_turned_into_a_filter(index: FieldIndex):
    parsed = parse_request("total sales by region, exclude the rows where region is north", index)
    spec = build_spec(parsed, index)
    assert spec.filters == []
    assert parsed.unresolved


@pytest.fixture
def churn_index() -> FieldIndex:
    return FieldIndex(
        [
            ColumnInfo(name="CustomerID", semantic_type="categorical", dtype="object",
                       values=["c1", "c2", "c3"]),
            ColumnInfo(name="Churn", semantic_type="boolean", dtype="object",
                       values=["Yes", "No"]),
            ColumnInfo(name="TotalCharges", semantic_type="numerical", dtype="float64",
                       values=["1200", "900", "450"]),
        ],
        target="Churn",
    )


def test_target_counts_group_by_the_outcome_not_the_first_column(churn_index: FieldIndex):
    spec = build_spec(parse_request("show the target column counts as a bar chart", churn_index), churn_index)

    assert spec.x.name == "Churn"
    assert spec.aggregate is Aggregate.COUNT
    assert spec.title == "Count of records by Churn"


def test_without_a_known_target_an_identifier_is_not_the_grouping():
    index = FieldIndex(
        [
            ColumnInfo(name="CustomerID", semantic_type="categorical", dtype="object", values=["c1"]),
            ColumnInfo(name="Churn", semantic_type="boolean", dtype="object", values=["Yes", "No"]),
        ]
    )
    spec = build_spec(parse_request("show the target column counts as a bar chart", index), index)

    assert spec.x.name == "Churn"


def test_an_identifier_the_reader_named_outright_is_still_plotted(churn_index: FieldIndex):
    spec = build_spec(parse_request("count of rows by CustomerID", churn_index), churn_index)

    assert spec.x.name == "CustomerID"


def test_split_by_target_splits_on_the_outcome(churn_index: FieldIndex):
    parsed = parse_request("total TotalCharges by CustomerID split by target", churn_index)
    spec = build_spec(parsed, churn_index)

    assert spec.series is not None
    assert spec.series.name == "Churn"
