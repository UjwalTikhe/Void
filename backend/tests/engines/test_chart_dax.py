from __future__ import annotations

import pytest

from app.core.exceptions import ChartBuildError
from app.engines.charts.dax import build_dax, measure_alias, qualified, rows_to_points
from app.engines.charts.schemas import (
    Aggregate,
    ChartField,
    ChartFilter,
    ChartKind,
    ChartSpec,
    FilterOp,
)


def field(name: str, semantic: str = "categorical", table: str | None = "Sales") -> ChartField:
    return ChartField(name=name, column=name, table=table, semantic_type=semantic)


def total_by_region(**overrides) -> ChartSpec:
    spec = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region"),
        y=field("Amount", "numerical"),
        aggregate=Aggregate.SUM,
        sort="value_desc",
    )
    return spec.model_copy(update=overrides)


def test_a_grouped_total_is_one_readable_query():
    dax = build_dax(total_by_region())
    assert dax.startswith("EVALUATE\nTOPN(500,")
    assert "'Sales'[Region]" in dax
    assert '"Total Amount", SUM(\'Sales\'[Amount])' in dax
    # value_desc means the biggest group first.
    assert dax.rstrip().endswith(", 1)")


def test_the_measure_name_follows_the_aggregate():
    assert measure_alias(total_by_region(aggregate=Aggregate.MEAN)) == "Average Amount"
    assert measure_alias(total_by_region(aggregate=Aggregate.MAX)) == "Maximum Amount"
    assert measure_alias(total_by_region(y=None, aggregate=Aggregate.COUNT)) == "Row count"


def test_counting_uses_countrows():
    dax = build_dax(
        ChartSpec(kind=ChartKind.BAR, x=field("Region"), aggregate=Aggregate.COUNT, sort="value_desc")
    )
    assert '"Row count", COUNTROWS(\'Sales\')' in dax


def test_excluded_values_become_a_filtered_table():
    spec = total_by_region(
        filters=[
            ChartFilter(
                field=field("Region"),
                op=FilterOp.NOT_IN,
                values=["North", "South"],
                label="Excludes North, South",
            )
        ]
    )
    dax = build_dax(spec)
    assert 'FILTER(ALL(\'Sales\'), NOT(\'Sales\'[Region] IN {"North", "South"}))' in dax


def test_a_year_window_uses_date_literals():
    spec = ChartSpec(
        kind=ChartKind.LINE,
        x=field("Order Date", "datetime"),
        y=field("Amount", "numerical"),
        aggregate=Aggregate.SUM,
        sort="x",
        filters=[
            ChartFilter(
                field=field("Order Date", "datetime"),
                op=FilterOp.NOT_BETWEEN,
                lower="2024-01-01",
                upper="2025-12-31",
                label="Excludes 2024 to 2025",
            )
        ],
    )
    dax = build_dax(spec)
    assert (
        "NOT('Sales'[Order Date] >= DATE(2024, 1, 1) "
        "&& 'Sales'[Order Date] <= DATE(2025, 12, 31))" in dax
    )
    # A time series runs forwards through the dates, not by the size of the total.
    assert dax.endswith("ORDER BY 'Sales'[Order Date]")


def test_numbers_are_not_quoted_and_commas_are_read():
    spec = total_by_region(
        filters=[
            ChartFilter(field=field("Amount", "numerical"), op=FilterOp.GT, lower="1,000", label="Above 1,000")
        ]
    )
    assert "'Sales'[Amount] > 1000" in build_dax(spec)


def test_quotes_in_names_and_values_are_escaped():
    awkward = ChartSpec(
        kind=ChartKind.BAR,
        x=field("Region", table="Bob's Sales"),
        y=field("Amount", "numerical", table="Bob's Sales"),
        aggregate=Aggregate.SUM,
        sort="value_desc",
        filters=[
            ChartFilter(
                field=field("Region", table="Bob's Sales"),
                op=FilterOp.NOT_IN,
                values=['He said "no"'],
                label="Excludes one region",
            )
        ],
    )
    dax = build_dax(awkward)
    assert "'Bob''s Sales'[Amount]" in dax
    assert '"He said ""no"""' in dax


def test_a_column_power_bi_cannot_reference_is_refused():
    with pytest.raises(ChartBuildError) as excinfo:
        qualified(field("Amount [2024]"))
    assert "Rename it in the dataset" in str(excinfo.value.detail)


def test_a_column_without_a_table_is_refused():
    with pytest.raises(ChartBuildError) as excinfo:
        qualified(field("Amount", table=None))
    assert "could not tell which table" in str(excinfo.value.detail)


def test_a_top_n_request_limits_the_query():
    dax = build_dax(total_by_region(limit=3))
    assert dax.startswith("EVALUATE\nTOPN(3,")


def test_ascending_rank_flips_the_topn_direction():
    dax = build_dax(total_by_region(sort="value_asc"))
    assert dax.rstrip().endswith(", 0)")


def test_a_scatter_query_returns_both_columns_and_no_measure():
    spec = ChartSpec(
        kind=ChartKind.SCATTER,
        x=field("Units", "numerical"),
        y=field("Amount", "numerical"),
        aggregate=Aggregate.NONE,
        sort="none",
    )
    dax = build_dax(spec)
    assert "'Sales'[Units]" in dax
    assert "'Sales'[Amount]" in dax
    assert "SUM(" not in dax
    assert dax.endswith("ORDER BY 'Sales'[Units]")


def test_rows_come_back_whatever_keys_power_bi_used():
    spec = total_by_region()
    points = rows_to_points(
        spec,
        [
            {"Sales[Region]": "North", "[Total Amount]": 1500.0},
            {"Sales[Region]": "South", "Sales[Total Amount]": 900.5},
        ],
    )
    assert [point.x for point in points] == ["North", "South"]
    assert [point.y for point in points] == [1500.0, 900.5]
    assert [point.x_raw for point in points] == ["north", "south"]


def test_dates_are_keyed_by_day_so_a_marked_point_matches():
    spec = ChartSpec(
        kind=ChartKind.LINE,
        x=field("Order Date", "datetime"),
        y=field("Amount", "numerical"),
        aggregate=Aggregate.SUM,
        sort="x",
    )
    points = rows_to_points(spec, [{"Sales[Order Date]": "2024-06-01T00:00:00", "[Total Amount]": 12.0}])
    assert points[0].x_raw == "2024-06-01"
    assert points[0].id == "2024-06-01"
    assert points[0].x == "2024-06-01"
    assert points[0].label == "2024-06-01"


def test_a_series_column_shares_the_point_id():
    spec = total_by_region(series=field("Channel"))
    points = rows_to_points(
        spec,
        [
            {"Sales[Region]": "North", "Sales[Channel]": "Online", "[Total Amount]": 10.0},
            {"Sales[Region]": "North", "Sales[Channel]": "Retail", "[Total Amount]": 4.0},
        ],
    )
    assert [point.id for point in points] == ["online|north", "retail|north"]
    assert points[0].series == "Online"
    assert points[0].label == "North (Online)"


def test_rows_without_the_x_column_are_skipped():
    assert rows_to_points(total_by_region(), [{"[Total Amount]": 5.0}]) == []
