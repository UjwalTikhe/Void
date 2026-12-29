from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

from app.agents import AgentLoop
from app.db.repositories.analysis_repository import AnalysisRepository, AnalysisResultModel
from app.engines.charts.schemas import Aggregate, ChartKind, ChartSelection
from app.engines.chat.service import ChatService

SALES_CSV = """Order Date,Region,Channel,Sales,Units
2023-01-05,North,Online,1200,3
2024-06-01,South,Retail,900,7
2024-07-15,North,Retail,300,2
2025-02-11,West,Retail,450,12
2025-03-02,west,Online,100,1
"""


@pytest.fixture
def sales_csv(tmp_path):
    path = tmp_path / "sales.csv"
    path.write_text(SALES_CSV)
    return path


@pytest.fixture
def captured(monkeypatch):
    """Everything the chat plug handed to the model, without calling a model."""
    seen: dict[str, str] = {}

    def install(service: ChatService) -> dict[str, str]:
        async def fake_reply(llm_messages, grounded_context, has_grounding):
            seen["context"] = grounded_context
            seen["system"] = llm_messages[0].content
            seen["grounded"] = str(has_grounding)
            return "Here is the chart you asked for.", True

        monkeypatch.setattr(service, "_generate_reply", fake_reply)
        # No provider means the agent routes by rule only and never calls a model.
        monkeypatch.setattr(service, "agent", AgentLoop(service.tools, service.router))
        return seen

    return install


async def _project_with_file(client: AsyncClient, auth_headers, csv_path) -> tuple[str, str, str]:
    project = await client.post("/api/v1/projects/", json={"name": "Chat charts"}, headers=auth_headers)
    project_id = project.json()["id"]
    with open(csv_path, "rb") as handle:
        upload = await client.post(
            "/api/v1/datasets/upload",
            files={"file": (os.path.basename(csv_path), handle, "text/csv")},
            data={"project_id": project_id},
            headers=auth_headers,
        )
    assert upload.status_code == 201
    return project_id, upload.json()["id"], "test@example.com"


async def _user_id(db, email: str) -> str:
    document = await db["users"].find_one({"email": email})
    return str(document["_id"])


@pytest.mark.asyncio
async def test_a_chart_request_is_drawn_before_the_reply_is_worded(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    service = ChatService(db)
    seen = captured(service)

    message = await service.chat(
        project_id=project_id,
        user_id=await _user_id(db, email),
        message="show total sales by region as a bar chart",
        dataset_id=dataset_id,
    )

    assert message.chart is not None
    assert message.chart.spec.kind is ChartKind.BAR
    assert [(point.x, point.y) for point in message.chart.points] == [
        ("North", 1500.0),
        ("South", 900.0),
        ("West", 550.0),
    ]
    assert message.chart.source_name == "sales.csv"
    # The model can only describe a picture that already exists.
    assert "CHART DRAWN FROM REAL DATA FOR THIS TURN" in seen["context"]
    assert "Plotted values: North = 1500.0, South = 900.0, West = 550.0." in seen["context"]
    assert "Only use numbers that appear above." in seen["context"]
    assert "Nothing in the source file is changed." in seen["system"]
    assert seen["grounded"] == "True"
    assert message.grounded is True


@pytest.mark.asyncio
async def test_the_chart_is_stored_with_the_conversation(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    captured(service)

    message = await service.chat(
        project_id=project_id, user_id=user_id, message="total sales by region", dataset_id=dataset_id
    )

    conversation = await db["conversations"].find_one({"project_id": project_id})
    stored = conversation["messages"][-1]
    assert stored["role"] == "assistant"
    assert stored["chart"]["chart_id"] == message.chart.chart_id
    assert [point["x"] for point in stored["chart"]["points"]] == ["North", "South", "West"]


@pytest.mark.asyncio
async def test_a_follow_up_sentence_edits_the_chart_on_screen(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    seen = captured(service)

    first = await service.chat(
        project_id=project_id, user_id=user_id, message="plot total sales over time", dataset_id=dataset_id
    )
    assert len(first.chart.points) == 5

    second = await service.chat(
        project_id=project_id,
        user_id=user_id,
        message="now exclude the 2024-2025 readings",
        dataset_id=dataset_id,
        chart_id=first.chart.chart_id,
    )

    assert [point.x for point in second.chart.points] == ["2023-01-05"]
    assert second.chart_note == "Excludes 2024-01-01 to 2025-12-31."
    assert "What changed: Excludes 2024-01-01 to 2025-12-31." in seen["context"]
    # The original file still holds every row.
    assert second.chart.row_count == 1


@pytest.mark.asyncio
async def test_points_marked_on_the_chart_reach_the_bot(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    seen = captured(service)

    first = await service.chat(
        project_id=project_id, user_id=user_id, message="total sales by region", dataset_id=dataset_id
    )
    marked = [point.id for point in first.chart.points if point.x == "West"]

    second = await service.chat(
        project_id=project_id,
        user_id=user_id,
        message="hide these",
        dataset_id=dataset_id,
        selection=ChartSelection(chart_id=first.chart.chart_id, point_ids=marked, intent="exclude"),
    )

    assert [point.x for point in second.chart.points] == ["North", "South"]
    assert second.chart_note == "Hiding the 1 point you marked."
    assert second.chart.spec.filters[-1].origin == "chart"
    assert second.chart.spec.filters[-1].values == ["West"]
    assert "What changed: Hiding the 1 point you marked." in seen["context"]


@pytest.mark.asyncio
async def test_an_unrelated_question_under_an_open_chart_leaves_it_alone(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    seen = captured(service)

    first = await service.chat(
        project_id=project_id, user_id=user_id, message="total sales by region", dataset_id=dataset_id
    )
    assert first.chart is not None

    second = await service.chat(
        project_id=project_id,
        user_id=user_id,
        message="what is overfitting?",
        dataset_id=dataset_id,
        chart_id=first.chart.chart_id,
    )

    assert second.chart is None
    assert second.chart_note is None
    assert "CHART DRAWN" not in seen["context"]


@pytest.mark.asyncio
async def test_a_question_is_answered_without_drawing_anything(    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    service = ChatService(db)
    seen = captured(service)

    message = await service.chat(
        project_id=project_id,
        user_id=await _user_id(db, email),
        message="what is a bar chart?",
        dataset_id=dataset_id,
    )

    assert message.chart is None
    assert message.chart_note is None
    assert "CHART DRAWN" not in seen["context"]


@pytest.mark.asyncio
async def test_a_chart_that_cannot_be_drawn_is_explained_not_raised(
    client: AsyncClient, auth_headers, db, captured
):
    project = await client.post("/api/v1/projects/", json={"name": "No file"}, headers=auth_headers)
    service = ChatService(db)
    seen = captured(service)

    message = await service.chat(
        project_id=project.json()["id"],
        user_id=await _user_id(db, "test@example.com"),
        message="show total sales by region",
    )

    assert message.chart is None
    assert "Upload a CSV or Excel file" in message.chart_note
    assert "THE CHART THE READER ASKED FOR COULD NOT BE DRAWN" in seen["context"]
    assert "Do not claim a chart was drawn." in seen["context"]


@pytest.mark.asyncio
async def test_the_charts_values_are_evidence_for_a_later_answer(
    client: AsyncClient, auth_headers, db, sales_csv, monkeypatch
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    replies = iter(["Here is the chart you asked for.", "North sold 1500 in total."])

    async def scripted(llm_messages, grounded_context, has_grounding):
        return next(replies), True

    monkeypatch.setattr(service, "_generate_reply", scripted)
    monkeypatch.setattr(service, "agent", AgentLoop(service.tools, service.router))

    first = await service.chat(
        project_id=project_id, user_id=user_id, message="total sales by region", dataset_id=dataset_id
    )
    assert first.chart is not None

    second = await service.chat(
        project_id=project_id,
        user_id=user_id,
        message="what is overfitting?",
        dataset_id=dataset_id,
    )

    assert second.grounded is True


@pytest.mark.asyncio
async def test_the_chart_context_measures_every_share(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    service = ChatService(db)
    seen = captured(service)

    await service.chat(
        project_id=project_id,
        user_id=await _user_id(db, email),
        message="show total sales by region as a bar chart",
        dataset_id=dataset_id,
    )

    assert "Share of the plotted total (2950)" in seen["context"]
    assert "North = 50.8%" in seen["context"]
    assert "West = 18.6%" in seen["context"]
    assert "These 3 categories are all of them; there are no others." in seen["context"]


@pytest.mark.asyncio
async def test_a_measured_share_is_evidence_for_a_later_answer(
    client: AsyncClient, auth_headers, db, sales_csv, monkeypatch
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    service = ChatService(db)
    replies = iter(["Here is the chart you asked for.", "North accounts for 50.8% of sales."])

    async def scripted(llm_messages, grounded_context, has_grounding):
        return next(replies), True

    monkeypatch.setattr(service, "_generate_reply", scripted)
    monkeypatch.setattr(service, "agent", AgentLoop(service.tools, service.router))

    first = await service.chat(
        project_id=project_id, user_id=user_id,
        message="show total sales by region as a bar chart", dataset_id=dataset_id,
    )
    assert first.chart is not None

    second = await service.chat(
        project_id=project_id, user_id=user_id, message="thank you", dataset_id=dataset_id,
    )

    assert second.grounded is True


@pytest.mark.asyncio
async def test_target_counts_use_the_column_the_analysis_settled_on(
    client: AsyncClient, auth_headers, db, sales_csv, captured
):
    project_id, dataset_id, email = await _project_with_file(client, auth_headers, sales_csv)
    user_id = await _user_id(db, email)
    await AnalysisRepository(db).create(
        AnalysisResultModel(
            dataset_id=dataset_id,
            project_id=project_id,
            user_id=user_id,
            status="completed",
            target_column="Channel",
        )
    )
    service = ChatService(db)
    captured(service)

    message = await service.chat(
        project_id=project_id,
        user_id=user_id,
        message="show the target counts as a bar chart",
        dataset_id=dataset_id,
    )

    assert message.chart is not None
    assert message.chart.spec.x.column == "Channel"
    assert message.chart.spec.aggregate is Aggregate.COUNT
    assert [(point.x, point.y) for point in message.chart.points] == [
        ("Retail", 3.0),
        ("Online", 2.0),
    ]
