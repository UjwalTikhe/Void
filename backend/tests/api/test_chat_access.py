import pytest
from httpx import AsyncClient


async def _register(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestPassword123!", "full_name": "Owner"})
    login = await client.post("/api/v1/auth/login",
                              data={"username": email, "password": "TestPassword123!"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_chat_rejects_unknown_project(client: AsyncClient, auth_headers):
    response = await client.post("/api/v1/chat/", json={
        "project_id": "000000000000000000000000",
        "message": "What should I do next?"}, headers=auth_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_chat_rejects_foreign_project(client: AsyncClient):
    owner = await _register(client, "owner@example.com")
    intruder = await _register(client, "intruder@example.com")

    create = await client.post("/api/v1/projects/", json={"name": "Private"}, headers=owner)
    project_id = create.json()["id"]

    response = await client.post("/api/v1/chat/", json={
        "project_id": project_id,
        "message": "What is my target column and model recommendation?"}, headers=intruder)
    assert response.status_code == 403
