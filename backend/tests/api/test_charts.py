from __future__ import annotations

import os

import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.db.client import mongo_manager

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


async def _upload(client: AsyncClient, auth_headers, csv_path) -> tuple[str, str]:
    project = await client.post("/api/v1/projects/", json={"name": "Charts"}, headers=auth_headers)
    project_id = project.json()["id"]
    with open(csv_path, "rb") as handle:
        response = await client.post(
            "/api/v1/datasets/upload",
            files={"file": (os.path.basename(csv_path), handle, "text/csv")},
            data={"project_id": project_id},
            headers=auth_headers,
        )
    assert response.status_code == 201
    return project_id, response.json()["id"]


async def _build(client: AsyncClient, auth_headers, project_id: str, message: str):
    return await client.post(
        "/api/v1/charts/build",
        json={"project_id": project_id, "message": message},
        headers=auth_headers,
    )


async def _stored_file(dataset_id: str) -> bytes:
    document = await mongo_manager.db["datasets"].find_one({"_id": ObjectId(dataset_id)})
    with open(document["storage_path"], "rb") as handle:
        return handle.read()


@pytest.mark.asyncio
async def test_a_sentence_draws_a_chart_from_the_file(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    response = await _build(client, auth_headers, project_id, "show total sales by region as a bar chart")

    assert response.status_code == 200
    chart = response.json()
    assert chart["spec"]["kind"] == "bar"
    assert chart["spec"]["x"]["name"] == "Region"
    assert chart["spec"]["y"]["name"] == "Sales"
    assert [(point["x"], point["y"]) for point in chart["points"]] == [
        ("North", 1500.0),
        ("South", 900.0),
        ("West", 550.0),
    ]
    assert chart["source_kind"] == "dataset"
    assert chart["source_name"] == "sales.csv"
    assert chart["dax"] is None
    assert "Nothing in the source file is changed." in chart["understanding"]
    assert "The largest is North" in chart["explanation"]


@pytest.mark.asyncio
async def test_a_time_request_reads_the_date_column(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    response = await _build(client, auth_headers, project_id, "plot sales over time")

    assert response.status_code == 200
    chart = response.json()
    assert chart["spec"]["kind"] == "line"
    assert chart["spec"]["x"]["name"] == "Order Date"
    assert [point["x"] for point in chart["points"]] == [
        "2023-01-05",
        "2024-06-01",
        "2024-07-15",
        "2025-02-11",
        "2025-03-02",
    ]


@pytest.mark.asyncio
async def test_excluding_years_hides_them_but_never_edits_the_file(
    client: AsyncClient, auth_headers, sales_csv
):
    project_id, dataset_id = await _upload(client, auth_headers, sales_csv)
    before = await _stored_file(dataset_id)

    built = await _build(client, auth_headers, project_id, "plot total sales over time")
    chart_id = built.json()["chart_id"]

    edited = await client.post(
        f"/api/v1/charts/{chart_id}/edit",
        json={"message": "now exclude the 2024-2025 readings"},
        headers=auth_headers,
    )
    assert edited.status_code == 200
    body = edited.json()
    assert body["changes"] and "Excludes 2024-01-01 to 2025-12-31" in body["changes"][0]
    assert [point["x"] for point in body["chart"]["points"]] == ["2023-01-05"]
    assert body["chart"]["row_count"] == 1
    assert body["chart"]["spec"]["filters"][0]["origin"] == "chat"

    # The whole point: the reader never has to touch the original CSV.
    assert await _stored_file(dataset_id) == before


@pytest.mark.asyncio
async def test_points_marked_on_the_chart_become_a_filter(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    built = await _build(client, auth_headers, project_id, "total sales by region")
    chart = built.json()
    marked = [point["id"] for point in chart["points"] if point["x"] in ("North", "West")]

    response = await client.post(
        "/api/v1/charts/selection",
        json={"chart_id": chart["chart_id"], "point_ids": marked, "intent": "exclude"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["changes"] == ["Hiding the 2 points you marked."]
    assert [point["x"] for point in body["chart"]["points"]] == ["South"]
    assert body["chart"]["spec"]["filters"][0]["origin"] == "chart"
    assert body["chart"]["spec"]["filters"][0]["values"] == ["North", "West"]


@pytest.mark.asyncio
async def test_marking_points_that_are_not_on_the_chart_says_so(
    client: AsyncClient, auth_headers, sales_csv
):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region")).json()

    response = await client.post(
        "/api/v1/charts/selection",
        json={"chart_id": chart["chart_id"], "point_ids": ["nowhere"], "intent": "exclude"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["changes"] == [
        "The points you marked are not on the current chart, so nothing was changed."
    ]


@pytest.mark.asyncio
async def test_removing_a_filter_brings_the_points_back(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region, remove North")).json()
    assert [point["x"] for point in chart["points"]] == ["South", "West"]

    response = await client.delete(f"/api/v1/charts/{chart['chart_id']}/filters/0", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["spec"]["filters"] == []
    assert [point["x"] for point in body["points"]] == ["North", "South", "West"]
    assert "Removed one view filter" in body["understanding"]

    missing = await client.delete(f"/api/v1/charts/{chart['chart_id']}/filters/3", headers=auth_headers)
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_the_chart_type_can_be_changed_afterwards(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region")).json()

    response = await client.post(
        f"/api/v1/charts/{chart['chart_id']}/kind", json={"kind": "pie"}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["spec"]["kind"] == "pie"

    scatter = await client.post(
        f"/api/v1/charts/{chart['chart_id']}/kind", json={"kind": "scatter"}, headers=auth_headers
    )
    assert scatter.status_code == 200
    assert scatter.json()["spec"]["aggregate"] == "none"
    assert len(scatter.json()["points"]) == 5


@pytest.mark.asyncio
async def test_a_saved_chart_redraws_from_the_file(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region")).json()

    fetched = await client.get(f"/api/v1/charts/{chart['chart_id']}", headers=auth_headers)
    assert fetched.status_code == 200
    assert [point["id"] for point in fetched.json()["points"]] == [point["id"] for point in chart["points"]]


@pytest.mark.asyncio
async def test_a_message_that_changes_nothing_says_so(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region")).json()

    response = await client.post(
        f"/api/v1/charts/{chart['chart_id']}/edit", json={"message": "thanks!"}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["changes"] == ["Nothing in that message changed the chart."]


@pytest.mark.asyncio
async def test_a_word_that_cannot_be_placed_is_reported(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    response = await _build(client, auth_headers, project_id, "total sales by region, exclude the purple ones")

    assert response.status_code == 200
    chart = response.json()
    assert chart["spec"]["filters"] == []
    assert chart["warning"] is not None and "'purple ones'" in chart["warning"]


@pytest.mark.asyncio
async def test_a_project_with_no_file_explains_what_to_do(client: AsyncClient, auth_headers):
    project = await client.post("/api/v1/projects/", json={"name": "Empty"}, headers=auth_headers)
    response = await _build(client, auth_headers, project.json()["id"], "total sales by region")

    assert response.status_code == 422
    assert "Upload a CSV or Excel file" in response.json()["error"]["message"]


@pytest.mark.asyncio
async def test_a_chart_needs_a_signed_in_reader(client: AsyncClient, auth_headers, sales_csv):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    response = await client.post(
        "/api/v1/charts/build", json={"project_id": project_id, "message": "total sales by region"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_someone_elses_project_and_chart_are_out_of_reach(
    client: AsyncClient, auth_headers, sales_csv
):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    chart = (await _build(client, auth_headers, project_id, "total sales by region")).json()

    await client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "password": "OtherPassword1!", "full_name": "Other"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        data={"username": "other@example.com", "password": "OtherPassword1!"},
    )
    assert login.status_code == 200
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert (await _build(client, other, project_id, "total sales by region")).status_code == 403
    assert (await client.get(f"/api/v1/charts/{chart['chart_id']}", headers=other)).status_code == 404
    assert (
        await client.post(
            f"/api/v1/charts/{chart['chart_id']}/edit", json={"message": "make it a pie"}, headers=other
        )
    ).status_code == 404


@pytest.mark.asyncio
async def test_a_power_bi_chart_says_the_account_is_not_connected(
    client: AsyncClient, auth_headers, sales_csv
):
    project_id, _ = await _upload(client, auth_headers, sales_csv)
    response = await client.post(
        "/api/v1/charts/build",
        json={
            "project_id": project_id,
            "message": "total sales by region",
            "workspace_id": "ws-1",
            "powerbi_dataset_id": "ds-1",
        },
        headers=auth_headers,
    )
    assert response.status_code in (409, 503)
    assert "Power BI" in response.json()["error"]["message"]
