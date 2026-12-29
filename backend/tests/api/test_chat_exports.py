from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.agents.exports import export_directory, save_export
from app.core.config import settings


async def _register(client: AsyncClient, email: str) -> tuple[dict[str, str], str]:
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestPassword123!", "full_name": "Owner"})
    login = await client.post("/api/v1/auth/login",
                              data={"username": email, "password": "TestPassword123!"})
    token = login.json()["access_token"]
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    return {"Authorization": f"Bearer {token}"}, str(me.json()["id"])


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    return tmp_path


async def test_an_export_downloads_for_its_owner(client: AsyncClient, uploads):
    headers, user_id = await _register(client, "export-owner@example.com")
    path = save_export([{"region": "North", "total": 150}], ["region", "total"], "csv", user_id, "totals")

    response = await client.get(f"/api/v1/chat/exports/{path.name}", headers=headers)

    assert response.status_code == 200
    assert response.text.splitlines()[0] == "region,total"
    assert "150" in response.text


async def test_another_user_cannot_download_it(client: AsyncClient, uploads):
    _, owner_id = await _register(client, "export-owner2@example.com")
    intruder, _ = await _register(client, "export-intruder@example.com")
    path = save_export([{"token": "secret"}], ["token"], "csv", owner_id, "private")

    response = await client.get(f"/api/v1/chat/exports/{path.name}", headers=intruder)

    assert response.status_code == 404
    assert "secret" not in response.text


async def test_a_path_outside_the_export_folder_is_refused(client: AsyncClient, uploads):
    headers, user_id = await _register(client, "export-escape@example.com")
    outside = uploads / "outside.csv"
    outside.write_text("token\nsecret\n", encoding="utf-8")
    export_directory(user_id).mkdir(parents=True, exist_ok=True)

    response = await client.get("/api/v1/chat/exports/..%2Foutside.csv", headers=headers)

    assert response.status_code == 404
    assert "secret" not in response.text


async def test_a_download_needs_a_login(client: AsyncClient, uploads):
    response = await client.get("/api/v1/chat/exports/anything.csv")

    assert response.status_code in (401, 403)