from __future__ import annotations

from datetime import datetime, timezone

import pytest
from mongomock_motor import AsyncMongoMockClient

from app.agents import AgentContext, ToolCall, ToolRouter, build_registry, chart_from_result
from app.db.repositories.analysis_repository import AnalysisRepository, AnalysisResultModel
from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.engines.analysis.service import DecisionAnalysisService
from app.engines.search import SearchService
from app.engines.search.schemas import SearchResponse, SearchResult

CSV = (
    "region,sales,month\n"
    "north,10,2024-01-01\n"
    "south,20,2024-02-01\n"
    "north,30,2024-03-01\n"
    "south,,2024-04-01\n"
)


@pytest.fixture
def db():
    return AsyncMongoMockClient()["agents_tools_test"]


@pytest.fixture
async def dataset(db, tmp_path):
    path = tmp_path / "sales.csv"
    path.write_text(CSV, encoding="utf-8")
    return await DatasetRepository(db).create(
        DatasetModel(
            project_id="p1",
            user_id="u1",
            filename="sales.csv",
            original_filename="sales.csv",
            file_size=path.stat().st_size,
            file_type="csv",
            mime_type="text/csv",
            storage_path=str(path),
            dataset_hash="h",
        )
    )


@pytest.fixture
def registry():
    return build_registry()


@pytest.fixture
def ctx(db, dataset):
    return AgentContext(db=db, user_id="u1", project_id="p1", dataset_id=str(dataset.id))


def search_response(results: list[SearchResult]) -> SearchResponse:
    return SearchResponse(
        query="pandas groupby",
        results=results,
        total_results=len(results),
        search_time=0.1,
        timestamp=datetime.now(timezone.utc),
    )


def test_the_registry_holds_the_seven_real_tools(registry):
    assert set(registry.names) == {
        "read_dataset_preview",
        "profile_dataset",
        "run_quality_check",
        "recommend_models",
        "build_chart",
        "web_search",
        "run_python",
        "run_sql",
        "export_table",
    }
    assert all(spec.routes for spec in registry.specs())


async def test_preview_returns_rows_from_the_file(registry, ctx):
    result = await registry.run(
        ToolCall(name="read_dataset_preview", arguments={"rows": 2}), ctx
    )
    assert result.ok
    assert result.data["shape"] == [4, 3]
    assert result.data["rows"][0]["region"] == "north"
    assert len(result.data["rows"]) == 2
    assert "4 rows and 3 columns" in result.summary


async def test_preview_hands_back_every_row_when_more_are_asked_for(registry, ctx):
    result = await registry.run(
        ToolCall(name="read_dataset_preview", arguments={"rows": 20}), ctx
    )
    assert len(result.data["rows"]) == 4


async def test_the_preview_summary_shows_the_rows_it_promises(registry, ctx):
    result = await registry.run(
        ToolCall(name="read_dataset_preview", arguments={"rows": 2}), ctx
    )
    # Only the summary reaches the model, so the rows have to be in it.
    assert "region,sales,month\nnorth,10.0,2024-01-01\nsouth,20.0,2024-02-01" in result.summary
    assert "attached table" not in result.summary


async def test_profile_is_computed_when_none_is_stored(registry, ctx):
    result = await registry.run(ToolCall(name="profile_dataset"), ctx)
    assert result.ok
    assert result.data["row_count"] == 4
    assert result.data["column_count"] == 3
    assert result.data["missing_cells_percentage"] > 0
    assert {column["name"] for column in result.data["columns"]} == {"region", "sales", "month"}


async def test_the_profile_summary_names_the_real_columns(registry, ctx):
    result = await registry.run(ToolCall(name="profile_dataset"), ctx)
    named = result.summary.split("Columns: ", 1)[1]
    assert [part.split(" (")[0] for part in named.rstrip(".").split(", ")] == [
        "region", "sales", "month"
    ]


async def test_quality_check_scores_the_real_file(registry, ctx):
    result = await registry.run(ToolCall(name="run_quality_check"), ctx)
    assert result.ok
    assert 0 <= result.data["overall_score"] <= 100
    assert "Quality score" in result.summary
    assert isinstance(result.data["issues"], list)


async def test_recommend_runs_the_analysis_when_none_exists(registry, ctx):
    result = await registry.run(
        ToolCall(name="recommend_models", arguments={"goal": "predict sales"}), ctx
    )
    assert result.ok, result.error
    assert result.data["recommendations"]
    assert "No model has been trained" in result.summary
    stored = await AnalysisRepository(ctx.db).find_by_dataset(ctx.dataset_id)
    assert stored is not None and stored.status == "completed"


async def test_recommend_reuses_a_completed_analysis(registry, ctx, monkeypatch):
    analyses = AnalysisRepository(ctx.db)
    first = await DecisionAnalysisService(ctx.db).run(
        dataset_id=ctx.dataset_id, project_id="p1", user_id="u1", requirement="predict sales"
    )

    async def must_not_run(*args, **kwargs):
        raise AssertionError("the pipeline ran again instead of reusing the stored analysis")

    monkeypatch.setattr(DecisionAnalysisService, "run", must_not_run)
    result = await registry.run(ToolCall(name="recommend_models"), ctx)
    assert result.ok, result.error
    assert [item["name"] for item in result.data["recommendations"]] == [
        item.name for item in first.recommendations[:3]
    ]
    assert await analyses.find_by_dataset(ctx.dataset_id) is not None


async def test_a_missing_dataset_is_explained_not_crashed(registry, db):
    ctx = AgentContext(db=db, user_id="u1", project_id="p1")
    result = await registry.run(ToolCall(name="profile_dataset"), ctx)
    assert not result.ok
    assert "No dataset has been uploaded" in result.error


async def test_web_search_quotes_its_sources(registry, ctx, monkeypatch):
    async def fake_search(self, query, max_results=5):
        return search_response(
            [
                SearchResult(
                    title="pandas groupby",
                    url="https://pandas.pydata.org/docs/groupby",
                    snippet="GroupBy splits the data into groups.",
                    source="DuckDuckGo",
                    relevance_score=0.9,
                )
            ]
        )

    monkeypatch.setattr(SearchService, "search", fake_search)
    result = await registry.run(
        ToolCall(name="web_search", arguments={"query": "pandas groupby"}), ctx
    )
    assert result.ok
    assert "https://pandas.pydata.org/docs/groupby" in result.summary
    assert result.data["results"][0]["title"] == "pandas groupby"


async def test_an_empty_web_search_is_reported_as_a_failure(registry, ctx, monkeypatch):
    async def fake_search(self, query, max_results=5):
        return search_response([])

    monkeypatch.setattr(SearchService, "search", fake_search)
    result = await registry.run(
        ToolCall(name="web_search", arguments={"query": "pandas groupby"}), ctx
    )
    assert not result.ok
    assert "returned nothing usable" in result.error


async def test_run_python_executes_against_the_dataset(registry, ctx):
    result = await registry.run(
        ToolCall(name="run_python", arguments={"code": "print(df.shape[0])"}), ctx
    )
    assert result.ok, result.error
    assert "4" in result.summary


async def test_run_python_reports_a_readable_error(registry, ctx):
    result = await registry.run(ToolCall(name="run_python", arguments={"code": "1/0"}), ctx)
    assert not result.ok
    assert "ZeroDivisionError" in result.error


async def test_build_chart_draws_from_the_dataset(registry, ctx):
    result = await registry.run(
        ToolCall(name="build_chart", arguments={"request": "chart sales by region"}), ctx
    )
    assert result.ok, result.error
    chart = chart_from_result(result)
    assert chart is not None
    assert chart.chart_id == result.data["chart"]["chart_id"]
    assert chart.points


def test_chart_from_result_ignores_a_failed_call():
    from app.agents import ToolResult

    assert chart_from_result(ToolResult(tool="build_chart", ok=False, summary="")) is None


@pytest.mark.parametrize(
    "message,tool",
    [
        ("show me a preview of the data", "read_dataset_preview"),
        ("how many rows are there", "profile_dataset"),
        ("check the data quality", "run_quality_check"),
        ("which model should I use", "recommend_models"),
        ("chart sales by region", "build_chart"),
        ("search the web for pandas groupby", "web_search"),
    ],
)
async def test_plain_messages_route_to_the_right_tool(registry, ctx, message, tool):
    outcome = await ToolRouter(registry).route(message, ctx)
    assert outcome.decision is not None, outcome.reason
    assert outcome.decision.calls[0].name == tool


async def test_a_concept_question_is_left_to_the_conversation(registry, ctx):
    outcome = await ToolRouter(registry).route("what is a p value", ctx)
    assert outcome.decision is None


async def test_the_search_route_strips_the_search_phrase(registry, ctx):
    outcome = await ToolRouter(registry).route("search the web for pandas groupby", ctx)
    assert outcome.decision.calls[0].arguments == {"query": "pandas groupby"}


async def test_the_preview_route_reads_the_row_count(registry, ctx):
    outcome = await ToolRouter(registry).route("show me the first 3 rows", ctx)
    assert outcome.decision.calls[0].name == "read_dataset_preview"
    assert outcome.decision.calls[0].arguments == {"rows": 3}


async def test_only_literal_code_is_routed_to_the_sandbox(registry, ctx):
    router = ToolRouter(registry)
    with_code = "run this code\n```python\nprint(1)\n```"
    outcome = await router.route(with_code, ctx)
    assert outcome.decision.calls[0].name == "run_python"
    assert outcome.decision.calls[0].arguments == {"code": "print(1)"}

    without_code = await router.route("run this code to compute the mean", ctx)
    assert without_code.decision is None

async def test_a_typed_query_runs_as_sql_not_as_a_chart(registry, ctx):
    outcome = await ToolRouter(registry).route(
        "select region, sum(sales) as total from data group by region", ctx
    )

    assert outcome.decision.calls[0].name == "run_sql"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok
    assert result.data["row_count"] == 2


async def test_a_planner_query_naming_the_wrong_table_still_returns_real_rows(registry, ctx):
    result = await registry.run(
        ToolCall(name="run_sql", arguments={"query": "select count(*) as n from your_data"}), ctx
    )

    assert result.ok
    assert result.data["rows"] == [{"n": 4}]
    assert result.data["query"] == "select count(*) as n from data"
    assert "your_data" in result.summary


async def test_asking_for_a_file_exports_it(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export to csv: select region, sales from data where sales > 15", ctx
    )

    assert outcome.decision.calls[0].name == "export_table"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok
    attachment = result.data["attachment"]
    assert attachment["row_count"] == 2
    assert (tmp_path / "exports" / "u1" / attachment["filename"]).is_file()


async def test_asking_for_excel_writes_a_workbook(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "download as excel ```sql\nselect * from data\n```", ctx
    )

    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.data["attachment"]["format"] == "xlsx"
    assert result.data["attachment"]["filename"].endswith(".xlsx")


async def test_a_chart_request_is_still_a_chart(registry, ctx):
    outcome = await ToolRouter(registry).route("show total sales by region as a bar chart", ctx)
    assert outcome.decision.calls[0].name == "build_chart"


async def test_plain_words_export_the_rows_asked_for(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "run sql to select the first 2 rows and export them as csv", ctx
    )

    assert outcome.decision.calls[0].name == "export_table"
    assert outcome.decision.calls[0].arguments["query"] == "SELECT * FROM data LIMIT 2"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok, result.error
    assert result.data["attachment"]["row_count"] == 2
    assert "region,sales,month\nnorth,10.0,2024-01-01\nsouth,20.0,2024-02-01" in result.summary


async def test_exporting_without_a_query_takes_the_whole_table(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route("export the data as csv", ctx)

    assert outcome.decision.calls[0].arguments["query"] == "SELECT * FROM data"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok, result.error
    assert result.data["attachment"]["row_count"] == 4


async def test_plain_words_can_ask_for_a_workbook(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route("download the first 3 rows as excel", ctx)

    assert outcome.decision.calls[0].name == "export_table"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.data["attachment"]["format"] == "xlsx"
    assert result.data["attachment"]["row_count"] == 3


async def test_the_english_verb_select_is_not_a_query(registry, ctx):
    outcome = await ToolRouter(registry).route("select the best model for my data", ctx)

    chosen = [call.name for call in outcome.decision.calls] if outcome.decision else []
    assert "run_sql" not in chosen
    assert "export_table" not in chosen


async def test_asking_how_to_export_is_not_an_export(registry, ctx):
    outcome = await ToolRouter(registry).route("how do I export a dataframe to csv?", ctx)

    chosen = [call.name for call in outcome.decision.calls] if outcome.decision else []
    assert "export_table" not in chosen


async def test_a_failed_query_is_reported_not_raised(registry, ctx):
    result = await registry.run(
        ToolCall(name="run_sql", arguments={"query": "select missing_column from data"}), ctx
    )

    assert not result.ok
    assert "missing_column" in result.error


async def test_a_plain_words_filter_exports_only_those_rows(registry, ctx, tmp_path, monkeypatch):
    import csv

    from app.agents.exports import export_directory
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export only the rows where region is north as csv", ctx
    )

    assert outcome.decision.calls[0].name == "export_table"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok, result.error

    attachment = result.data["attachment"]
    assert attachment["row_count"] == 2
    path = export_directory("u1") / attachment["filename"]
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert len(rows) == 2
    assert all(row["region"] == "north" for row in rows)


async def test_the_file_offered_is_the_file_the_summary_names(registry, ctx, tmp_path, monkeypatch):
    from app.agents.exports import export_directory
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export the rows where region is south to a csv file", ctx
    )
    result = await registry.run(outcome.decision.calls[0], ctx)

    attachment = result.data["attachment"]
    assert attachment["filename"] in result.summary
    assert (export_directory("u1") / attachment["filename"]).is_file()
    assert "Filter applied:" in result.summary
    assert '"region"' in result.summary


async def test_a_numeric_filter_compares_numbers_not_strings(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export the rows where sales greater than 15 as csv", ctx
    )
    result = await registry.run(outcome.decision.calls[0], ctx)

    assert result.ok, result.error
    assert result.data["attachment"]["row_count"] == 2


async def test_a_row_count_request_is_not_called_an_unreadable_filter(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route("download the first 2 rows as csv", ctx)
    result = await registry.run(outcome.decision.calls[0], ctx)

    assert result.data["attachment"]["row_count"] == 2
    assert "No row filter could be read" not in result.summary


async def test_a_filter_that_cannot_be_read_exports_every_row_and_says_so(
    registry, ctx, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export only the rows where country is France as csv", ctx
    )
    result = await registry.run(outcome.decision.calls[0], ctx)

    assert result.ok, result.error
    assert result.data["attachment"]["row_count"] == 4
    assert "No row filter could be read" in result.summary


async def test_a_typed_where_clause_is_not_filtered_twice(registry, ctx, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "export ```sql\nSELECT * FROM data WHERE sales > 15\n``` as csv", ctx
    )
    result = await registry.run(outcome.decision.calls[0], ctx)

    assert result.ok, result.error
    assert result.data["attachment"]["row_count"] == 2
    assert result.summary.count("WHERE") == 0


@pytest.mark.parametrize(
    "message,expected",
    [
        ("save the rows where region is south to a csv file", True),
        ("write the filtered results to an excel file", True),
        ("put the north rows in a csv", True),
        ("give me the south rows as a csv", True),
        ("make a csv of the north region", True),
        ("generate an excel file of the south rows", True),
        ("save the filtered rows to csv", True),
        ("how do i save a dataframe to a csv file in pandas", False),
        ("what is a csv file", False),
        ("explain how to write a csv file", False),
        ("create a bar chart from the csv", False),
        ("the csv file has missing values", False),
        ("give me a summary of the csv", False),
    ],
)
def test_wants_an_export_covers_plain_saving_phrases(message, expected):
    from app.agents.tools import wants_an_export

    assert wants_an_export(message) is expected


@pytest.mark.parametrize(
    "message",
    [
        "save the rows where region is south to a csv file",
        "write the filtered results to an excel file",
        "put the north rows in a csv",
        "give me the south rows as a csv",
        "make a csv of the north region",
        "save the filtered rows to csv",
    ],
)
async def test_plain_words_save_to_a_file_routes_to_export(registry, ctx, message):
    outcome = await ToolRouter(registry).route(message, ctx)

    assert outcome.decision is not None, outcome.reason
    assert outcome.decision.calls[0].name == "export_table"


@pytest.mark.parametrize(
    "message",
    [
        "how do I save a dataframe to a csv file in pandas",
        "what is a csv file",
        "explain how to write a csv file",
        "create a bar chart from the csv",
        "show total sales by region as a bar chart",
        "the csv file has missing values",
        "give me a summary of the csv",
    ],
)
async def test_saving_words_that_are_not_an_export_stay_out(registry, ctx, message):
    outcome = await ToolRouter(registry).route(message, ctx)

    chosen = [call.name for call in outcome.decision.calls] if outcome.decision else []
    assert "export_table" not in chosen


async def test_save_to_a_csv_file_exports_only_the_named_rows(registry, ctx, tmp_path, monkeypatch):
    import csv

    from app.agents.exports import export_directory
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    outcome = await ToolRouter(registry).route(
        "save the rows where region is south to a csv file", ctx
    )

    assert outcome.decision.calls[0].name == "export_table"
    result = await registry.run(outcome.decision.calls[0], ctx)
    assert result.ok, result.error

    attachment = result.data["attachment"]
    assert attachment["row_count"] == 2
    assert attachment["column_count"] == 3
    path = export_directory("u1") / attachment["filename"]
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert len(rows) == 2
    assert all(row["region"] == "south" for row in rows)
