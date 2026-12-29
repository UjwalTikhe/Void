import pytest

from app.db.client import mongo_manager


@pytest.mark.asyncio
async def test_data_endpoints_fail_with_503_when_database_is_not_connected(client):
    previous_db = mongo_manager.db
    mongo_manager.db = None
    try:
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": "nodb@example.com", "password": "TestPassword123!", "full_name": "No DB"},
        )
    finally:
        mongo_manager.db = previous_db

    assert response.status_code == 503
    message = response.json()["error"]["message"]
    assert "database is not connected" in message
    assert "docker-compose up -d mongodb" in message


@pytest.mark.asyncio
async def test_health_stays_available_when_database_is_down(client):
    previous_db = mongo_manager.db
    mongo_manager.db = None
    try:
        response = await client.get("/health")
    finally:
        mongo_manager.db = previous_db

    assert response.status_code == 200
    assert "mongodb" in response.json()["checks"]
