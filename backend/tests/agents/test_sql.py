from __future__ import annotations

import pytest

from app.agents.exports import export_directory, safe_stem, save_export
from app.agents.sql import run_sql


@pytest.fixture
def csv(tmp_path):
    path = tmp_path / "sales.csv"
    path.write_text(
        "region,channel,sales\nNorth,Online,100\nNorth,Retail,50\nSouth,Online,200\n",
        encoding="utf-8",
    )
    return str(path)


async def test_a_query_returns_real_rows_from_the_file(csv):
    outcome = await run_sql(
        "select region, sum(sales) as total from data group by region order by total desc", csv
    )

    assert outcome.ok
    assert outcome.columns == ["region", "total"]
    assert outcome.rows == [{"region": "South", "total": 200}, {"region": "North", "total": 150}]


async def test_the_file_stem_works_as_a_table_name_too(csv):
    outcome = await run_sql("select count(*) as n from sales", csv)

    assert outcome.ok
    assert outcome.rows[0]["n"] == 3


async def test_a_placeholder_table_name_still_runs_on_the_real_file(csv):
    query = "SELECT region, COUNT(*) AS n FROM your_data GROUP BY region ORDER BY region"

    outcome = await run_sql(query, csv)

    assert outcome.ok
    assert outcome.rows == [{"region": "North", "n": 2}, {"region": "South", "n": 1}]
    assert outcome.query == query.replace("your_data", "data")
    assert "your_data" in outcome.note
    assert '"data"' in outcome.note


async def test_the_real_table_name_needs_no_correction(csv):
    query = "select count(*) as n from data"

    outcome = await run_sql(query, csv)

    assert outcome.ok
    assert outcome.note == ""
    assert outcome.query == query


async def test_a_common_table_expression_is_not_rewritten(csv):
    query = "with t as (select 1 as n) select n from t"

    outcome = await run_sql(query, csv)

    assert outcome.ok
    assert outcome.rows == [{"n": 1}]
    assert outcome.note == ""


async def test_two_unknown_tables_are_reported_not_guessed(csv):
    outcome = await run_sql(
        "select * from your_data a join other_table b on a.region = b.region", csv
    )

    assert not outcome.ok
    assert 'The only table a query can read here is "data"' in outcome.error
    assert "LINE 1" not in outcome.error
    assert "^^^" not in outcome.error
    assert "CatalogException" not in outcome.error


async def test_a_write_is_refused_before_it_reaches_the_engine(csv):
    outcome = await run_sql("delete from data where region = 'North'", csv)

    assert not outcome.ok
    assert "only reads data" in outcome.error


async def test_a_second_statement_is_refused(csv):
    outcome = await run_sql("select 1; drop table data", csv)

    assert not outcome.ok
    assert "one query at a time" in outcome.error


async def test_a_query_cannot_read_another_file(csv, tmp_path):
    secret = tmp_path / "private.csv"
    secret.write_text("token\nabc123\n", encoding="utf-8")
    query = f"select * from read_csv_auto('{secret}')"

    outcome = await run_sql(query, csv)

    assert not outcome.ok
    assert "abc123" not in (outcome.error or "")
    # A table function is not a table name, so it must not be rewritten.
    assert outcome.query == query


async def test_a_query_cannot_write_a_file(csv, tmp_path):
    target = tmp_path / "written.csv"

    outcome = await run_sql(f"copy (select * from data) to '{target}'", csv)

    assert not outcome.ok
    assert not target.exists()


async def test_a_bad_column_is_explained_not_raised(csv):
    outcome = await run_sql("select nope from data", csv)

    assert not outcome.ok
    assert "nope" in outcome.error
    assert "preview" in outcome.error
    assert "Binder Error" not in outcome.error
    assert "LINE 1" not in outcome.error


async def test_a_long_result_is_capped_and_says_so(csv):
    outcome = await run_sql("select * from data", csv, max_rows=2)

    assert outcome.ok
    assert outcome.row_count == 2
    assert outcome.truncated is True


async def test_an_export_keeps_every_row(csv):
    outcome = await run_sql("select * from data", csv, max_rows=1000)

    assert outcome.row_count == 3
    assert outcome.truncated is False


async def test_a_runaway_query_is_stopped(csv):
    outcome = await run_sql(
        "select count(*) from range(100000000) a, range(100000000) b", csv, timeout=2
    )

    assert not outcome.ok
    assert outcome.timed_out is True
    assert "2 seconds" in outcome.error


def test_an_export_is_written_under_its_owner(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    rows = [{"region": "North", "total": 150}]

    path = save_export(rows, ["region", "total"], "csv", "u1", "Sales by region")

    assert path.parent == export_directory("u1")
    assert path.read_text(encoding="utf-8").splitlines()[0] == "region,total"
    assert path.name.startswith("sales-by-region-")


def test_an_export_name_cannot_escape_its_folder():
    assert safe_stem("../../etc/passwd") == "etc-passwd"
    assert safe_stem("") == "query-result"