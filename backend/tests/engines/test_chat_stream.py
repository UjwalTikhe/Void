from __future__ import annotations

import pytest
from mongomock_motor import AsyncMongoMockClient

from app.agents import AgentDecision, AgentLoop
from app.core.exceptions import LLMProviderError
from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.engines.chat import service as chat_service
from app.engines.chat.service import ChatService
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMRequest
from app.rag.verify import NO_MODEL_NOTE

SALES_CSV = """Order Date,Region,Channel,Sales,Units
2023-01-05,North,Online,1200,3
2024-06-01,South,Retail,900,7
2024-07-15,North,Retail,300,2
2025-02-11,West,Retail,450,12
2025-03-02,west,Online,100,1
"""


class PiecewiseProvider(BaseLLMProvider):
    """Stands in for a model that emits tokens, with an optional failure at the end."""

    def __init__(self, pieces: list[str], failure: Exception | None = None):
        self.pieces = pieces
        self.failure = failure
        self.stream_calls = 0

    async def generate(self, request: LLMRequest):
        raise AssertionError("the streaming path must not call generate")

    async def generate_structured(self, request: LLMRequest, schema):
        raise AssertionError("no planning is expected in these tests")

    async def stream(self, request: LLMRequest):
        self.stream_calls += 1
        for piece in self.pieces:
            yield piece
        if self.failure is not None:
            raise self.failure


@pytest.fixture
def db():
    return AsyncMongoMockClient()["chat_stream_test"]


@pytest.fixture
async def dataset(db, tmp_path):
    path = tmp_path / "sales.csv"
    path.write_text(SALES_CSV, encoding="utf-8")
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
def service(db, monkeypatch):
    chat = ChatService(db)
    # No planner: the agent routes by rule only, so narration is the sole model call.
    monkeypatch.setattr(chat, "agent", AgentLoop(chat.tools, chat.router))
    return chat


def narrate(monkeypatch, provider) -> None:
    monkeypatch.setattr(chat_service, "get_llm_provider", lambda: provider)


async def collect(service, **kwargs) -> list[dict]:
    return [event async for event in service.stream_chat(**kwargs)]


def tokens(events: list[dict]) -> str:
    return "".join(event["text"] for event in events if event["type"] == "token")


def done(events: list[dict]) -> dict:
    assert events[-1]["type"] == "done", events[-1]
    return events[-1]["message"]


async def test_the_answer_arrives_in_pieces_and_ends_with_the_stored_reply(
    service, dataset, monkeypatch
):
    narrate(monkeypatch, PiecewiseProvider(
        ["Here is ", "what the data ", "shows. ", "Ask about ", "a column."]
    ))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is in my data", dataset_id=str(dataset.id),
    )

    assert sum(event["type"] == "token" for event in events) > 1
    reply = done(events)
    assert reply.content == tokens(events)
    assert reply.content == "Here is what the data shows. Ask about a column."

    stored = await service.conversations.find_by_project("p1", "u1")
    assert stored.messages[-1].content == reply.content
    assert stored.messages[-2].content == "what is in my data"


async def test_each_stage_is_reported_before_the_answer_starts(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(["The profile lists five columns."]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="how many rows are in my data", dataset_id=str(dataset.id),
    )

    labels = [event["label"] for event in events if event["type"] == "status"]
    assert labels == [
        "Reading your project",
        "Searching project knowledge",
        "Running tools on your data",
        "Writing the answer",
    ]
    first_token = next(i for i, event in enumerate(events) if event["type"] == "token")
    assert all(event["type"] == "status" for event in events[:first_token])


async def test_a_performance_claim_is_never_streamed(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "The random forest reached 92% accuracy on the held-out rows. ",
        "Missing values in Sales are the real issue.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="which model should I use", dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "92%" not in streamed
    assert "accuracy" not in streamed
    assert "Missing values in Sales are the real issue." in streamed
    assert NO_MODEL_NOTE in streamed
    assert done(events).content == streamed
    assert done(events).grounded is False


async def test_a_claim_in_the_unfinished_tail_is_also_removed(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(["It scored an F1 of 0.81"]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="how good is the model", dataset_id=str(dataset.id),
    )

    assert "0.81" not in tokens(events)
    assert NO_MODEL_NOTE in done(events).content


async def test_markdown_layout_survives_the_sentence_buffer(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Two things to fix:\n- impute the ages\n- drop the duplicates. ",
        "Then profile again.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what should I clean", dataset_id=str(dataset.id),
    )

    assert tokens(events) == (
        "Two things to fix:\n- impute the ages\n- drop the duplicates. Then profile again."
    )


async def test_a_chart_is_sent_before_the_words_about_it(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(["Sales are highest in the North."]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )

    kinds = [event["type"] for event in events]
    assert "chart" in kinds
    assert kinds.index("chart") < kinds.index("token")
    chart_event = next(event for event in events if event["type"] == "chart")
    assert chart_event["chart"].spec.kind.value == "bar"
    assert done(events).chart is not None


async def test_a_provider_failure_mid_answer_is_reported_not_raised(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(
        ["Here is what the data shows. "],
        failure=LLMProviderError("Ollama timed out after 120s."),
    ))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is in my data", dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert reply.content.startswith("Here is what the data shows.")
    assert "The answer stopped early: Ollama timed out after 120s." in reply.content
    assert reply.grounded is False


async def test_a_provider_that_never_starts_falls_back_to_guidance(service, dataset, monkeypatch):
    def unavailable():
        raise LLMProviderError("Could not reach Ollama at http://localhost:11434.")

    monkeypatch.setattr(chat_service, "get_llm_provider", unavailable)
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is in my data", dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert "ollama serve" in reply.content
    assert reply.grounded is False
    assert reply.content == tokens(events)


async def test_an_empty_stream_falls_back_rather_than_saving_nothing(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(["   "]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is in my data", dataset_id=str(dataset.id),
    )

    assert "unavailable" in done(events).content
    assert done(events).grounded is False


async def test_a_planner_answer_is_streamed_without_a_second_model_call(service, dataset, monkeypatch):
    class Planner(BaseLLMProvider):
        async def generate(self, request):
            raise AssertionError("planning uses generate_structured")

        async def generate_structured(self, request, schema):
            return AgentDecision(reply="Overfitting is when a model memorises its rows.")

    narration = PiecewiseProvider(["should not be used"])
    narrate(monkeypatch, narration)
    monkeypatch.setattr(
        service, "agent", AgentLoop(service.tools, service.router, Planner())
    )

    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is overfitting in my dataset", dataset_id=str(dataset.id),
    )

    assert narration.stream_calls == 0
    assert done(events).content == "Overfitting is when a model memorises its rows."


async def test_a_planner_answer_is_also_checked_before_it_is_shown(service, dataset, monkeypatch):
    class Planner(BaseLLMProvider):
        async def generate(self, request):
            raise AssertionError("planning uses generate_structured")

        async def generate_structured(self, request, schema):
            return AgentDecision(
                reply="Random forest scored 91% accuracy. Impute the ages first."
            )

    narration = PiecewiseProvider(["should not be used"])
    narrate(monkeypatch, narration)
    monkeypatch.setattr(
        service, "agent", AgentLoop(service.tools, service.router, Planner())
    )

    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is overfitting in my dataset", dataset_id=str(dataset.id),
    )

    assert narration.stream_calls == 0
    assert "91%" not in tokens(events)
    assert "Impute the ages first." in tokens(events)
    assert NO_MODEL_NOTE in done(events).content


async def test_streaming_and_a_single_response_agree(service, dataset, monkeypatch):
    pieces = ["The North region leads. ", "Check the missing Sales values next."]
    narrate(monkeypatch, PiecewiseProvider(pieces))
    streamed = done(await collect(
        service, project_id="p1", user_id="u1",
        message="what stands out", dataset_id=str(dataset.id),
    ))

    async def fake_reply(llm_messages, grounded_context, has_grounding):
        return "".join(pieces), has_grounding

    monkeypatch.setattr(service, "_generate_reply", fake_reply)
    single = await service.chat(
        project_id="p1", user_id="u1",
        message="what stands out", dataset_id=str(dataset.id),
    )

    assert streamed.content == single.content
    assert streamed.grounded == single.grounded
    assert streamed.citations == single.citations


async def test_a_text_drawing_of_the_chart_is_never_streamed(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Here is the chart. ",
        "```\nNorth | *****\nSouth | ***\n```\n\n",
        "North leads with 1500. ",
        "Ask about a column.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "*****" not in streamed
    assert "```" not in streamed
    assert "North leads with 1500." in streamed
    assert done(events).content == streamed
    assert done(events).chart is not None


async def test_a_query_shown_beside_the_chart_is_kept(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Here is the query. ",
        "```sql\nSELECT Region, SUM(Sales) FROM t GROUP BY Region;\n```\n\n",
        "It totals 1500. ",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "```sql" in streamed
    assert "GROUP BY Region" in streamed


async def test_a_drawing_left_unclosed_at_the_end_is_removed(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Here is the chart. ", "```\nNorth | *****",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )

    assert "*****" not in tokens(events)
    assert done(events).content == tokens(events)


async def test_a_drawing_on_a_turn_without_a_chart_is_left_alone(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Shape of the file:\n\n```\nregion | *****\n```\n\n", "Five rows. ",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="what is in my data", dataset_id=str(dataset.id),
    )

    assert "*****" in tokens(events)


BROKEN_QUERY = "run this query ```sql\nselect nope from data\n```"
FABRICATED_TABLE = (
    "| Contract | Rows |\n| --- | --- |\n"
    "| Month-to-month | 234 |\n| One year | 221 |\n\n"
)


async def test_a_simulated_result_is_never_streamed_when_the_query_failed(
    service, dataset, monkeypatch
):
    narrate(monkeypatch, PiecewiseProvider([
        "Here are the counts.\n\n", FABRICATED_TABLE,
        "Note that I'm simulating the result based on our previous conversation.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=BROKEN_QUERY, dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "234" not in streamed
    assert "simulat" not in streamed.lower()
    assert "run_sql could not run" in streamed
    assert "nope" in streamed
    assert done(events).content == streamed
    assert done(events).grounded is False


async def test_a_fabricated_table_is_removed_even_without_an_admission(
    service, dataset, monkeypatch
):
    narrate(monkeypatch, PiecewiseProvider([
        "Here are the counts.\n\n", FABRICATED_TABLE, "Ask about a column.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=BROKEN_QUERY, dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "234" not in streamed
    assert "Month-to-month" not in streamed
    assert "Here are the counts." in streamed
    assert "Ask about a column." in streamed
    assert done(events).content == streamed
    assert done(events).grounded is False


async def test_a_query_the_assistant_wrote_survives_a_failed_query(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "The query failed. ", "```sql\nSELECT nope FROM data LIMIT 5;\n```\n\n",
        "Ask for a preview.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=BROKEN_QUERY, dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "```sql" in streamed
    assert "LIMIT 5" in streamed
    assert "Ask for a preview." in streamed


async def test_a_query_that_succeeded_still_streams_sentence_by_sentence(
    service, dataset, monkeypatch
):
    narrate(monkeypatch, PiecewiseProvider([
        "North totals 1500. ", "South totals 900. ", "West totals 550.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="```sql\nselect Region, sum(Sales) as total from data group by Region\n```",
        dataset_id=str(dataset.id),
    )

    assert sum(event["type"] == "token" for event in events) > 1
    assert tokens(events) == "North totals 1500. South totals 900. West totals 550."
    assert done(events).content == tokens(events)

async def test_a_copied_tool_block_is_cleaned_before_it_is_streamed(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider([
        "Here is the query. ",
        "```sql\nSELECT Region, COUNT(*) AS RowCount FROM data GROUP BY Region;\n```\n\n",
        "TOOLS RUN FOR THIS TURN (real results, not guesses):\n",
        "run_sql ran successfully:\n",
        "Region=North, RowCount=2\n",
        "Region=South, RowCount=1",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="run sql select Region, count(*) as RowCount from data group by Region",
        dataset_id=str(dataset.id),
    )

    streamed = tokens(events)
    assert "TOOLS RUN FOR THIS TURN" not in streamed
    assert "ran successfully" not in streamed
    assert "- Region=North, RowCount=2" in streamed
    assert "- Region=South, RowCount=1" in streamed
    assert "```sql" in streamed
    assert done(events).content == streamed
    assert done(events).grounded is True


FILTERED_EXPORT = "export the rows where Region is North to a csv file"
INVENTED_FILE = "query-result-2c5f7d4a3b46.csv"


def exported_file(tmp_path, filename: str):
    import csv

    path = tmp_path / "exports" / "u1" / filename
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


async def test_an_export_answer_names_the_file_that_was_really_written(
    service, dataset, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    narrate(monkeypatch, PiecewiseProvider([
        f"Saved 5 rows and 5 columns to {INVENTED_FILE}. ", "Download it below.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert reply.attachment is not None
    assert reply.attachment.row_count == 2
    assert INVENTED_FILE not in tokens(events)
    assert reply.attachment.filename in tokens(events)
    assert "Saved 2 rows and 5 columns" in tokens(events)
    assert reply.content == tokens(events)
    assert reply.grounded is False

    rows = exported_file(tmp_path, reply.attachment.filename)
    assert len(rows) == 2
    assert all(row["Region"] == "North" for row in rows)


async def test_a_stale_column_count_is_corrected_to_the_file(service, dataset, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    narrate(monkeypatch, PiecewiseProvider([
        f"Saved 2 rows and 9 columns to {INVENTED_FILE}. ", "Download it below.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert reply.attachment.column_count == 5
    assert "Saved 2 rows and 5 columns" in tokens(events)
    assert "9 columns" not in tokens(events)
    assert reply.attachment.filename in tokens(events)
    assert reply.content == tokens(events)
    assert reply.grounded is False


async def test_an_honest_export_count_is_left_alone(service, dataset, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    narration = "Saved 2 rows and 5 columns. Download the file below."
    narrate(monkeypatch, PiecewiseProvider([narration]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert reply.content == narration
    assert reply.attachment is not None
    assert reply.attachment.row_count == 2


async def test_a_fabricated_name_in_the_unfinished_tail_is_corrected(
    service, dataset, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    narrate(monkeypatch, PiecewiseProvider([f"Saved 5 rows to {INVENTED_FILE}"]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert INVENTED_FILE not in tokens(events)
    assert reply.attachment.filename in tokens(events)
    assert "Saved 2 rows" in tokens(events)
    assert reply.content == tokens(events)


async def test_the_correction_survives_token_by_token_streaming(
    service, dataset, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    sentence = f"Saved 5 rows and 5 columns to {INVENTED_FILE}. Download it below."
    narrate(monkeypatch, PiecewiseProvider(list(sentence)))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert INVENTED_FILE not in tokens(events)
    assert reply.attachment.filename in tokens(events)
    assert "Saved 2 rows and 5 columns" in tokens(events)
    assert reply.content == tokens(events)


async def test_an_export_under_an_open_chart_still_runs_the_export_tool(
    service, dataset, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    narrate(monkeypatch, PiecewiseProvider(["North leads with 1500."]))
    chart_turn = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )
    chart_id = done(chart_turn).chart.chart_id

    narrate(monkeypatch, PiecewiseProvider([
        f"Saved 2 rows and 5 columns to {INVENTED_FILE}.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id), chart_id=chart_id,
    )

    reply = done(events)
    assert reply.attachment is not None
    assert reply.attachment.row_count == 2
    assert reply.attachment.filename in tokens(events)
    assert "could not tell which column" not in tokens(events)
    rows = exported_file(tmp_path, reply.attachment.filename)
    assert len(rows) == 2
    assert all(row["Region"] == "North" for row in rows)


async def test_a_chart_edit_under_an_open_chart_is_still_an_edit(service, dataset, monkeypatch):
    narrate(monkeypatch, PiecewiseProvider(["North leads with 1500."]))
    chart_turn = await collect(
        service, project_id="p1", user_id="u1",
        message="show total sales by region as a bar chart", dataset_id=str(dataset.id),
    )
    chart_id = done(chart_turn).chart.chart_id

    narrate(monkeypatch, PiecewiseProvider(["The West bars are hidden now."]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message="hide the west bars", dataset_id=str(dataset.id), chart_id=chart_id,
    )

    reply = done(events)
    assert reply.chart is not None
    assert reply.chart.chart_id == chart_id
    labels = [point.label for point in reply.chart.points]
    assert "West" not in labels and "west" not in labels
    assert reply.attachment is None


async def test_a_held_reply_is_corrected_before_it_is_shown(
    service, dataset, tmp_path, monkeypatch
):
    from app.agents import ToolResult
    from app.core.config import settings

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    real_run = service.agent.run

    async def run_with_a_second_tool_that_failed(*args, **kwargs):
        turn = await real_run(*args, **kwargs)
        turn.results.append(ToolResult(
            tool="run_python", ok=False, summary="",
            error="The interpreter is not available on this server.",
        ))
        return turn

    monkeypatch.setattr(service.agent, "run", run_with_a_second_tool_that_failed)
    narrate(monkeypatch, PiecewiseProvider([
        f"The file {INVENTED_FILE} is ready to download.",
    ]))
    events = await collect(
        service, project_id="p1", user_id="u1",
        message=FILTERED_EXPORT, dataset_id=str(dataset.id),
    )

    reply = done(events)
    assert INVENTED_FILE not in reply.content
    assert reply.attachment.filename in reply.content
    assert reply.content == tokens(events)
    assert reply.grounded is False
