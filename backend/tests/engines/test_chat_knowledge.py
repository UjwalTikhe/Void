from __future__ import annotations

import pytest
from mongomock_motor import AsyncMongoMockClient

from app.agents import AgentLoop
from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.engines.chat.service import ChatService
from app.rag.retriever import RAGRetriever
from app.rag.vector_store import InMemoryVectorStore
from app.rag.verify import NO_MODEL_NOTE

SALES_CSV = """Order Date,Region,Sales,Units
2023-01-05,North,1200,3
2024-06-01,South,900,7
2024-07-15,North,300,2
2025-02-11,West,450,12
"""


@pytest.fixture
def db():
    return AsyncMongoMockClient()["chat_knowledge_test"]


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
def retriever():
    return RAGRetriever(store=InMemoryVectorStore())


@pytest.fixture
def seen() -> dict:
    return {}


@pytest.fixture
def service(db, monkeypatch, seen, retriever):
    chat = ChatService(db, retriever=retriever)

    async def fake_reply(llm_messages, grounded_context, has_grounding):
        seen["context"] = grounded_context
        seen["system"] = llm_messages[0].content
        seen["grounded"] = has_grounding
        return seen.get("reply", "Here is what the data shows."), True

    monkeypatch.setattr(chat, "_generate_reply", fake_reply)
    # No provider: the agent routes by rule only, so no test calls a model.
    monkeypatch.setattr(chat, "agent", AgentLoop(chat.tools, chat.router))
    return chat


async def test_retrieved_knowledge_reaches_the_prompt_and_is_cited(service, dataset, seen):
    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="how should I handle missing values before modelling?",
        dataset_id=str(dataset.id),
    )

    assert "Retrieved knowledge for this question:" in seen["context"]
    assert "[K1]" in seen["context"]
    assert "Cite the labels" in seen["system"]
    assert message.grounded is True
    assert any("Imputation" in citation or "Missing" in citation for citation in message.citations)


async def test_the_handbook_is_no_longer_pasted_into_every_prompt(service, dataset, seen):
    await service.chat(
        project_id="p1",
        user_id="u1",
        message="what is a random forest?",
        dataset_id=str(dataset.id),
    )

    assert "## COMPREHENSIVE KNOWLEDGE BASE" not in seen["system"]
    assert len(seen["system"]) < 20000


async def test_a_reported_score_is_removed_and_the_reply_is_marked_ungrounded(
    service, dataset, seen
):
    seen["reply"] = "Imputation collapses variance. The model reached 94% accuracy on the holdout."

    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="how should I handle missing values?",
        dataset_id=str(dataset.id),
    )

    assert "94%" not in message.content
    assert "Imputation collapses variance." in message.content
    assert message.content.endswith(NO_MODEL_NOTE)
    assert message.grounded is False


async def test_an_invented_figure_is_not_presented_as_grounded(service, dataset, seen):
    seen["reply"] = "Your sales total 9,999,999 across the file."

    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="what are my total sales?",
        dataset_id=str(dataset.id),
    )

    assert message.grounded is False
    assert message.content == "Your sales total 9,999,999 across the file."


async def test_a_figure_the_user_supplied_is_not_treated_as_invented(service, dataset, seen):
    seen["reply"] = "Yes, 1234.5 is the total you quoted."

    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="my sales total 1234.5, is that right?",
        dataset_id=str(dataset.id),
    )

    assert message.grounded is True


async def test_a_chart_turn_does_not_also_retrieve_knowledge(service, dataset, monkeypatch):
    class RefusingRetriever:
        async def search(self, *args, **kwargs):
            raise AssertionError("retrieval ran on a turn the chart plug already handled")

    monkeypatch.setattr(service, "retriever", RefusingRetriever())

    message = await service.chat(
        project_id="p1",
        user_id="u1",
        message="show total sales by region as a bar chart",
        dataset_id=str(dataset.id),
    )

    assert message.chart is not None
    assert message.grounded is True