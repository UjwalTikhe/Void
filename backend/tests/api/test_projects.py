import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_project(client: AsyncClient, auth_headers):
    response = await client.post("/api/v1/projects/", json={
        "name": "My New Project",
        "description": "A test project"
    }, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My New Project"
    assert data["description"] == "A test project"
    assert "id" in data

@pytest.mark.asyncio
async def test_list_projects(client: AsyncClient, auth_headers):
    await client.post("/api/v1/projects/", json={"name": "Proj 1"}, headers=auth_headers)
    await client.post("/api/v1/projects/", json={"name": "Proj 2"}, headers=auth_headers)
    
    response = await client.get("/api/v1/projects/", headers=auth_headers)
    assert response.status_code == 200
    assert len(response.json()) >= 2

@pytest.mark.asyncio
async def test_get_project(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/projects/", json={"name": "Get Me"}, headers=auth_headers)
    proj_id = create_resp.json()["id"]
    
    response = await client.get(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Get Me"

@pytest.mark.asyncio
async def test_update_project(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/projects/", json={"name": "Old Name"}, headers=auth_headers)
    proj_id = create_resp.json()["id"]
    
    response = await client.put(f"/api/v1/projects/{proj_id}", json={
        "name": "New Name",
        "description": "Updated"
    }, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"

@pytest.mark.asyncio
async def test_delete_project(client: AsyncClient, auth_headers):
    create_resp = await client.post("/api/v1/projects/", json={"name": "Delete Me"}, headers=auth_headers)
    proj_id = create_resp.json()["id"]
    
    del_resp = await client.delete(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert del_resp.status_code == 204
    
    get_resp = await client.get(f"/api/v1/projects/{proj_id}", headers=auth_headers)
    assert get_resp.status_code == 404

@pytest.mark.asyncio
async def test_project_isolation(client: AsyncClient, auth_headers):
    # Create project for user A
    create_resp = await client.post("/api/v1/projects/", json={"name": "User A Proj"}, headers=auth_headers)
    proj_id = create_resp.json()["id"]
    
    # Create user B
    register_b = await client.post("/api/v1/auth/register", json={
        "email": "user_b@example.com",
        "password": "Password123!",
        "full_name": "User B"
    })
    token_b = register_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}
    
    # User B should not see user A's project
    get_resp = await client.get(f"/api/v1/projects/{proj_id}", headers=headers_b)
    assert get_resp.status_code == 403

@pytest.mark.asyncio
async def test_create_project_no_auth(client: AsyncClient):
    response = await client.post("/api/v1/projects/", json={"name": "No Auth"})
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_workspace_stats_counts_are_per_user(client: AsyncClient, auth_headers):
    for name in ("Stat Proj 1", "Stat Proj 2"):
        await client.post("/api/v1/projects/", json={"name": name}, headers=auth_headers)

    response = await client.get("/api/v1/projects/stats", headers=auth_headers)
    assert response.status_code == 200
    stats = response.json()
    assert stats["total_projects"] == 2
    assert stats["total_datasets"] == 0
    assert stats["completed_analyses"] == 0

    other = await client.post("/api/v1/auth/register", json={
        "email": "stats_other@example.com",
        "password": "Password123!",
        "full_name": "Other"
    })
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    other_stats = (await client.get("/api/v1/projects/stats", headers=other_headers)).json()
    assert other_stats["total_projects"] == 0
