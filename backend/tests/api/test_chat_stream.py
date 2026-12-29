from __future__ import annotations

import json

import pytest
from httpx import AsyncClient

from app.agents import AgentDecision
from app.engines.chat import service as chat_service
from app.llm.base import BaseLLMProvider


class StreamingProvider(BaseLLMProvider):
    async def generate(self, request):
        raise AssertionError("the stream route must not call generate")

    async def generate_structured(self, request, schema):
        return AgentDecision()

    async def stream(self, request):
        yield "Your file has no dataset attached yet. "
        yield "Upload one to continue."


def events(body: str) -> list[dict]:
    return [
        json.loads(line[len("data: "):])
        for line in body.split("\n\n")
        if line.startswith("data: ")
    ]


@pytest.fixture
def streaming(monkeypatch):
    monkeypatch.setattr(chat_service, "get_llm_provider", lambda: StreamingProvider())


async def _project(client: AsyncClient, headers: dict) -> str:
    created = await client.post("/api/v1/projects/", json={"name": "Streamed"}, headers=headers)
    return created.json()["id"]


async def test_the_stream_route_sends_stages_then_tokens_then_the_reply(
    client: AsyncClient, auth_headers, streaming
):
    project_id = await _project(client, auth_headers)
    response = await client.post("/api/v1/chat/stream", json={
        "project_id": project_id, "message": "how many rows are in my data",
    }, headers=auth_headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    parsed = events(response.text)
    kinds = [event["type"] for event in parsed]
    assert kinds[0] == "status"
    assert kinds[-1] == "done"
    assert "token" in kinds

    reply = parsed[-1]
    streamed = "".join(event["text"] for event in parsed if event["type"] == "token")
    assert reply["message"] == streamed
    assert reply["conversation_id"]
    assert reply["role"] == "assistant"


async def test_the_streamed_reply_is_stored_in_history(
    client: AsyncClient, auth_headers, streaming
):
    project_id = await _project(client, auth_headers)
    await client.post("/api/v1/chat/stream", json={
        "project_id": project_id, "message": "how many rows are in my data",
    }, headers=auth_headers)

    history = await client.get(f"/api/v1/chat/{project_id}/history", headers=auth_headers)
    messages = history.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[-1]["content"] == (
        "Your file has no dataset attached yet. Upload one to continue."
    )


async def test_the_stream_route_checks_ownership_before_streaming(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "email": "stream-owner@example.com", "password": "TestPassword123!", "full_name": "Owner"})
    login = await client.post("/api/v1/auth/login", data={
        "username": "stream-owner@example.com", "password": "TestPassword123!"})
    owner_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    await client.post("/api/v1/auth/register", json={
        "email": "stream-intruder@example.com", "password": "TestPassword123!", "full_name": "Intruder"})
    intruder_login = await client.post("/api/v1/auth/login", data={
        "username": "stream-intruder@example.com", "password": "TestPassword123!"})
    intruder_headers = {"Authorization": f"Bearer {intruder_login.json()['access_token']}"}

    project_id = await _project(client, owner_headers)
    response = await client.post("/api/v1/chat/stream", json={
        "project_id": project_id, "message": "what is in my data",
    }, headers=intruder_headers)

    assert response.status_code == 403
    assert "text/event-stream" not in response.headers.get("content-type", "")