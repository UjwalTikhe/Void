import pytest
from httpx import AsyncClient
import os

@pytest.fixture
def sample_csv(tmp_path):
    file_path = tmp_path / "test_data.csv"
    file_path.write_text("id,name,value\n1,A,10.5\n2,B,20.0\n")
    return file_path

@pytest.fixture
def sample_xlsx(tmp_path):
    import pandas as pd
    file_path = tmp_path / "test_data.xlsx"
    df = pd.DataFrame({"id": [1, 2], "name": ["A", "B"]})
    df.to_excel(file_path, index=False)
    return file_path

@pytest.fixture
def sample_txt(tmp_path):
    file_path = tmp_path / "test.txt"
    file_path.write_text("just some text")
    return file_path

@pytest.mark.asyncio
async def test_upload_csv(client: AsyncClient, auth_headers, sample_csv):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_csv, "rb") as f:
        files = {"file": ("test_data.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        response = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
    
    assert response.status_code == 201
    assert response.json()["original_filename"] == "test_data.csv"
    assert response.json()["project_id"] == proj_id

@pytest.mark.asyncio
async def test_upload_xlsx(client: AsyncClient, auth_headers, sample_xlsx):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_xlsx, "rb") as f:
        files = {"file": ("test_data.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        data = {"project_id": proj_id}
        response = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
    
    assert response.status_code == 201

@pytest.mark.asyncio
async def test_upload_invalid_type(client: AsyncClient, auth_headers, sample_txt):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_txt, "rb") as f:
        files = {"file": ("test.txt", f, "text/plain")}
        data = {"project_id": proj_id}
        response = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
    
    assert response.status_code in [400, 422]

@pytest.mark.asyncio
async def test_upload_oversized(client: AsyncClient, auth_headers, tmp_path):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    # Create large file (fake) or simulate size limit middleware
    file_path = tmp_path / "large.csv"
    with open(file_path, "wb") as f:
        f.seek((100 * 1024 * 1024) + 1) # Just over 100MB
        f.write(b"\0")
        
    with open(file_path, "rb") as f:
        files = {"file": ("large.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        response = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
    
    assert response.status_code in [413, 422]

@pytest.mark.asyncio
async def test_upload_empty_file(client: AsyncClient, auth_headers, tmp_path):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    file_path = tmp_path / "empty.csv"
    file_path.touch()
    
    with open(file_path, "rb") as f:
        files = {"file": ("empty.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        response = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
    
    assert response.status_code in [400, 422]

@pytest.mark.asyncio
async def test_get_dataset(client: AsyncClient, auth_headers, sample_csv):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_csv, "rb") as f:
        files = {"file": ("test_data.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        upload_resp = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
        dataset_id = upload_resp.json()["id"]
        
    response = await client.get(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["original_filename"] == "test_data.csv"

@pytest.mark.asyncio
async def test_get_dataset_preview(client: AsyncClient, auth_headers, sample_csv):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_csv, "rb") as f:
        files = {"file": ("test_data.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        upload_resp = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
        dataset_id = upload_resp.json()["id"]
        
    response = await client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=auth_headers)
    assert response.status_code == 200
    assert "columns" in response.json()
    assert "data" in response.json()
    assert len(response.json()["data"]) == 2

@pytest.mark.asyncio
async def test_delete_dataset(client: AsyncClient, auth_headers, sample_csv):
    proj_resp = await client.post("/api/v1/projects/", json={"name": "Test Proj"}, headers=auth_headers)
    proj_id = proj_resp.json()["id"]
    
    with open(sample_csv, "rb") as f:
        files = {"file": ("test_data.csv", f, "text/csv")}
        data = {"project_id": proj_id}
        upload_resp = await client.post("/api/v1/datasets/upload", files=files, data=data, headers=auth_headers)
        dataset_id = upload_resp.json()["id"]
        
    del_resp = await client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)
    assert del_resp.status_code == 204
    
    get_resp = await client.get(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)
    assert get_resp.status_code == 404
