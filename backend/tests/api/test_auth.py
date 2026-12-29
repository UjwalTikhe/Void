import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    response = await client.post("/api/v1/auth/register", json={
        "email": "newuser@example.com",
        "password": "SecurePassword123!",
        "full_name": "New User"
    })
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, auth_headers):
    response = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "SecurePassword123!",
        "full_name": "Duplicate User"
    })
    assert response.status_code == 409

@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient):
    response = await client.post("/api/v1/auth/register", json={
        "email": "weak@example.com",
        "password": "123",
        "full_name": "Weak Password User"
    })
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_register_rejects_non_email_with_readable_message(client: AsyncClient):
    for email in ("not-an-email", "a@b"):
        response = await client.post("/api/v1/auth/register", json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": "Bad Email User"
        })
        assert response.status_code == 422
        error = response.json()["error"]
        assert "valid email address" in error["message"]
        assert error["details"][0]["field"] == "email"

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, auth_headers):
    # User is created via auth_headers fixture, now login
    response = await client.post("/api/v1/auth/login", data={
        "username": "test@example.com",
        "password": "TestPassword123!"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()

@pytest.mark.asyncio
async def test_login_invalid_password(client: AsyncClient, auth_headers):
    response = await client.post("/api/v1/auth/login", data={
        "username": "test@example.com",
        "password": "WrongPassword!"
    })
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    response = await client.post("/api/v1/auth/login", data={
        "username": "ghost@example.com",
        "password": "Password123!"
    })
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_login_requires_an_email_not_a_plain_username(client: AsyncClient):
    response = await client.post("/api/v1/auth/login", data={
        "username": "ujwal",
        "password": "TestPassword123!"
    })
    assert response.status_code == 422
    assert "valid email address" in response.json()["error"]["message"]

@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, auth_headers):
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"

@pytest.mark.asyncio
async def test_get_me_no_token(client: AsyncClient):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient, auth_headers):
    # Assuming login sets a refresh cookie
    login_resp = await client.post("/api/v1/auth/login", data={
        "username": "test@example.com",
        "password": "TestPassword123!"
    })
    refresh_token = login_resp.cookies.get("refresh_token")
    if refresh_token: # If cookie based
        response = await client.post("/api/v1/auth/refresh", cookies={"refresh_token": refresh_token})
        assert response.status_code == 200
        assert "access_token" in response.json()

@pytest.mark.asyncio
async def test_logout(client: AsyncClient, auth_headers):
    login_resp = await client.post("/api/v1/auth/login", data={
        "username": "test@example.com",
        "password": "TestPassword123!"
    })
    response = await client.post("/api/v1/auth/logout", headers=auth_headers)
    assert response.status_code == 200
    # Cookie should be cleared
    assert not response.cookies.get("refresh_token")
