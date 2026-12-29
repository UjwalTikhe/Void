from __future__ import annotations

import pytest
from mongomock_motor import AsyncMongoMockClient

from app.agents import AgentDecision, AgentLoop
from app.core.config import settings
from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.engines.chat.service import ChatService
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMRequest

SALES_CSV = """Order Date,Region,Channel,Sales,Units
2023-01-05,North,Online,1200,3
2024-06-01,South,Retail,900,7
2024-07-15,North,Retail,300,2
2025-02-11,West,Retail,450,12
2025-03-02,west,Online,100,1
"""


class ScriptedProvider(BaseLLMProvider):
    def __init__(self, reply: str):
        self.reply = reply
        self.calls = 0

    async def generate(self, request: LLMRequest):
        raise AssertionError("planning must use generate_structured")

    async def generate_structured(self, request: LLMRequest, schema):
        self.calls += 1
        return AgentDecision(reply=self.reply)


class RefusingAgent:
    async def run(self, *args, **kwargs):
        raise AssertionError("the agent ran on a turn the chart plug already handled")


@pytest.fixture
def db():
    return AsyncMongoMockClient()["chat_agent_test"]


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
def seen() -> dict:
    return {}


@pytest.fixture
def service(db, monkeypatch, seen):
    chat = ChatService(db)

    async def fake_reply(llm_messages, grounded_context, has_grounding):
        seen["context"] = grounded_context
        seen["system"] = llm_messages[0].content
        seen["messages"] = llm_messages
        seen["grounded"] = has_grounding
        return "Here is what the data shows.", True

    monkeypatch.setattr(chat, "_generate_reply", fake_reply)
    # No provider: the agent routes by rule only, so no test calls a model.
    monkeypatch.setattr(chat, "agent", AgentLoop(chat.tools, chat.router))
    return chat


async def test_a_data_question_is_answered_from_the_real_file(service, dataset, seen):
    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="how many rows are in my data",
        dataset_id=str(dataset.id),
    )
    assert "TOOLS RUN FOR THIS TURN" in seen["context"]
    assert "5 rows and 5 columns" in seen["context"]
    assert "profile_dataset ran successfully" in seen["context"]
    assert seen["grounded"] is True
    assert message.grounded is True
    assert "Region" in message.citations
    assert message.search_performed is False


async def test_a_planner_answer_is_used_without_a_second_model_call(service, dataset, monkeypatch):
    async def must_not_narrate(*args, **kwargs):
        raise AssertionError("narration ran even though the planner already answered")

    monkeypatch.setattr(service, "_generate_reply", must_not_narrate)
    provider = ScriptedProvider("Overfitting is when a model memorises the rows it was shown.")
    monkeypatch.setattr(service, "agent", AgentLoop(service.tools, service.router, provider))

    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="what is overfitting in my dataset",
        dataset_id=str(dataset.id),
    )
    assert message.content.startswith("Overfitting")
    assert provider.calls == 1


async def test_a_chart_turn_does_not_also_run_the_agent(service, dataset, monkeypatch):
    monkeypatch.setattr(service, "agent", RefusingAgent())
    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="show total sales by region as a bar chart",
        dataset_id=str(dataset.id),
    )
    assert message.chart is not None
    assert message.chart.spec.kind.value == "bar"


async def test_a_failed_tool_is_explained_rather_than_raised(service, db, seen):
    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="how many rows are in my data",
    )
    assert "could not run" in seen["context"]
    assert "No dataset has been uploaded" in seen["context"]
    assert message.content == "Here is what the data shows."


async def test_plain_words_export_hands_back_a_real_file(service, dataset, seen, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="export the first 2 rows as csv",
        dataset_id=str(dataset.id),
    )
    assert message.attachment is not None
    assert message.attachment.format == "csv"
    assert message.attachment.row_count == 2
    saved = tmp_path / "exports" / "u1" / message.attachment.filename
    assert len(saved.read_text(encoding="utf-8").strip().splitlines()) == 3
    assert "export_table ran successfully" in seen["context"]


async def test_the_prompt_forbids_denying_the_attached_data(service, dataset, seen):
    await service.chat(
        project_id="p1",
        user_id="u1",
        message="how many rows are in my data",
        dataset_id=str(dataset.id),
    )
    assert "Never describe yourself as a text-only model" in seen["system"]
    assert "Attribute them to the data, not to the reader's message." in seen["system"]
    assert "Never redraw a chart in ASCII or markdown" in seen["system"]
    assert "Mention only the artefact that tool results show was produced." in seen["system"]
    assert "Never work out a percentage, average or total yourself" in seen["system"]
    assert "Never simulate, estimate or illustrate a result" in seen["system"]


async def test_an_earlier_guess_is_not_evidence_for_the_next_answer(service, dataset, monkeypatch):
    async def invent(llm_messages, grounded_context, has_grounding):
        return "There are 960 rows in the file.", True

    monkeypatch.setattr(service, "_generate_reply", invent)
    await service.chat(
        project_id="p1",
        user_id="u1",
        message="how many rows are in my data",
        dataset_id=str(dataset.id),
    )

    again = await service.chat(
        project_id="p1",
        user_id="u1",
        message="so how many rows is that?",
        dataset_id=str(dataset.id),
    )

    assert again.grounded is False


async def test_a_measurement_carries_forward_even_when_the_reply_never_named_it(
    service, dataset, db, monkeypatch
):
    replies = iter(["I have profiled the file for you.", "The file has 5 rows."])

    async def scripted(llm_messages, grounded_context, has_grounding):
        return next(replies), True

    monkeypatch.setattr(service, "_generate_reply", scripted)
    await service.chat(
        project_id="p1",
        user_id="u1",
        message="how many rows are in my data",
        dataset_id=str(dataset.id),
    )
    stored = await db["conversations"].find_one({"project_id": "p1"})
    assert "5 rows and 5 columns" in stored["messages"][1]["observations"]

    again = await service.chat(
        project_id="p1", user_id="u1", message="thank you", dataset_id=str(dataset.id)
    )

    assert again.grounded is True

async def test_an_earlier_denial_is_replaced_by_the_measurements_behind_it(
    service, dataset, seen, monkeypatch
):
    calls = {"n": 0}

    async def scripted(llm_messages, grounded_context, has_grounding):
        seen["messages"] = llm_messages
        calls["n"] += 1
        if calls["n"] == 1:
            return "Unfortunately, I don't have direct access to your data.", True
        return "Here is what the data shows.", True

    monkeypatch.setattr(service, "_generate_reply", scripted)
    await service.chat(
        project_id="p1", user_id="u1",
        message="how many rows are in my data", dataset_id=str(dataset.id),
    )

    await service.chat(
        project_id="p1", user_id="u1",
        message="how many rows are in my data", dataset_id=str(dataset.id),
    )

    remembered = [m.content for m in seen["messages"] if m.role == "assistant"]
    assert remembered
    assert all("direct access" not in text for text in remembered)
    assert "profile_dataset ran successfully" in remembered[0]
    assert "5 rows and 5 columns" in remembered[0]


async def test_an_earlier_simulated_reply_is_replaced_too(service, dataset, seen, monkeypatch):
    calls = {"n": 0}

    async def scripted(llm_messages, grounded_context, has_grounding):
        seen["messages"] = llm_messages
        calls["n"] += 1
        if calls["n"] == 1:
            return "Here are the counts. Note that I'm simulating the result.", True
        return "Here is what the data shows.", True

    monkeypatch.setattr(service, "_generate_reply", scripted)
    await service.chat(
        project_id="p1", user_id="u1",
        message="how many rows are in my data", dataset_id=str(dataset.id),
    )

    await service.chat(
        project_id="p1", user_id="u1", message="and the columns?", dataset_id=str(dataset.id)
    )

    remembered = [m.content for m in seen["messages"] if m.role == "assistant"]
    assert all("simulating" not in text for text in remembered)
    assert "profile_dataset ran successfully" in remembered[0]


async def test_an_honest_earlier_reply_is_still_remembered_verbatim(service, dataset, seen):
    await service.chat(
        project_id="p1", user_id="u1", message="what stands out", dataset_id=str(dataset.id)
    )
    await service.chat(
        project_id="p1", user_id="u1", message="tell me more", dataset_id=str(dataset.id)
    )

    remembered = [m.content for m in seen["messages"] if m.role == "assistant"]
    assert "Here is what the data shows." in remembered
