import os
import shutil
import pytest
from httpx import AsyncClient

from app.db.client import mongo_manager
from app.engines.analysis.service import DecisionAnalysisService

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
SYNTHETIC_DIR = os.path.join(PROJECT_ROOT, "datasets", "synthetic")


@pytest.fixture
def churn_csv(tmp_path):
    dest = tmp_path / "churn.csv"
    shutil.copy(os.path.join(SYNTHETIC_DIR, "binary_classification.csv"), dest)
    return dest


@pytest.fixture
def fake_send_task(monkeypatch):
    sent = []

    class _Task:
        id = "fake-task-123"

    def _fake(name, args=None, kwargs=None, **kw):
        sent.append({"name": name, "args": args})
        return _Task()

    monkeypatch.setattr("app.api.v1.analysis.celery_app.send_task", _fake)
    return sent


async def _upload_dataset(client: AsyncClient, auth_headers, csv_path):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "P"},
                                  headers=auth_headers)
    project_id = proj_resp.json()["id"]
    with open(csv_path, "rb") as f:
        response = await client.post(
            "/api/v1/datasets/upload",
            files={"file": (os.path.basename(csv_path), f, "text/csv")},
            data={"project_id": project_id}, headers=auth_headers)
    assert response.status_code == 201
    return project_id, response.json()["id"]


@pytest.mark.asyncio
async def test_decision_analysis_flow(client: AsyncClient, auth_headers,
                                      churn_csv, fake_send_task):
    project_id, dataset_id = await _upload_dataset(client, auth_headers, churn_csv)

    resp = await client.post("/api/v1/analysis/decision", json={
        "project_id": project_id, "dataset_id": dataset_id,
        "requirement": "Predict telecom customer churn.",
    }, headers=auth_headers)
    assert resp.status_code == 202
    body = resp.json()
    assert body["task_id"] == "fake-task-123"
    assert body["analysis_id"]
    assert fake_send_task[0]["name"] == "analysis.run_decision_analysis"

    # record exists immediately with running status
    resp = await client.get(f"/api/v1/analysis/datasets/{dataset_id}/result",
                            headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

    # simulate the celery worker finishing the pipeline (as the dataset owner)
    user = await mongo_manager.db["users"].find_one({"email": "test@example.com"})
    await DecisionAnalysisService(mongo_manager.db).run(
        dataset_id, project_id, str(user["_id"]),
        requirement="Predict telecom customer churn.")

    resp = await client.get(f"/api/v1/analysis/datasets/{dataset_id}/result",
                            headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["target_column"] == "Churn"
    assert len(data["recommendations"]) == 5
    assert data["sensitivity"]["stability"] in {"stable", "moderate", "volatile"}

    # fetch by analysis id too
    resp = await client.get(f"/api/v1/analysis/{body['analysis_id']}/result",
                            headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["dataset_id"] == dataset_id


@pytest.mark.asyncio
async def test_decision_result_404_before_analysis(client: AsyncClient,
                                                   auth_headers, churn_csv):
    _, dataset_id = await _upload_dataset(client, auth_headers, churn_csv)
    resp = await client.get(f"/api/v1/analysis/datasets/{dataset_id}/result",
                            headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_decision_requires_auth(client: AsyncClient, auth_headers, churn_csv):
    project_id, dataset_id = await _upload_dataset(client, auth_headers, churn_csv)
    resp = await client.post("/api/v1/analysis/decision", json={
        "project_id": project_id, "dataset_id": dataset_id})
    assert resp.status_code == 401
