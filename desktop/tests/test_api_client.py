from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from app.services.api_client import APIClient


def test_api_client_default_urls() -> None:
    client = APIClient("http://localhost:8000")
    assert client.base_url == "http://localhost:8000"
    assert client.api_url == "http://localhost:8000/api/v1"


def test_api_client_check_health_offline() -> None:
    # Point to an invalid port to simulate server offline
    client = APIClient("http://127.0.0.1:59999", timeout=0.5)
    healthy, data, msg = client.check_health()
    assert healthy is False
    assert data == {}
    assert "unreachable" in msg.lower() or "error" in msg.lower()


def test_api_client_check_health_success() -> None:
    client = APIClient("http://localhost:8000")
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"status": "healthy", "version": "0.1.0"}).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        healthy, data, msg = client.check_health()
        assert healthy is True
        assert data["version"] == "0.1.0"
        assert msg == "Server online"


def test_api_client_auth_headers() -> None:
    client = APIClient()
    assert "Authorization" not in client._auth_headers()
    client.set_token("test-jwt-token")
    assert client._auth_headers()["Authorization"] == "Bearer test-jwt-token"


def test_api_client_upload_uses_spreadsheet_mime(tmp_path) -> None:
    path = tmp_path / "data.xlsx"
    path.write_bytes(b"fake-xlsx")
    client = APIClient("http://localhost:8000")
    response = MagicMock()
    response.read.return_value = b'{"id": "remote-dataset"}'
    response.__enter__.return_value = response

    with patch("urllib.request.urlopen", return_value=response) as urlopen:
        success, data, _ = client.upload_dataset("remote-project", path)

    assert success is True
    assert data["id"] == "remote-dataset"
    request = urlopen.call_args.args[0]
    body = request.data.decode("utf-8", errors="ignore")
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in body


def test_api_client_login_stores_token() -> None:
    client = APIClient("http://localhost:8000")
    response = MagicMock()
    response.read.return_value = b'{"access_token": "jwt-123"}'
    response.__enter__.return_value = response
    with patch("urllib.request.urlopen", return_value=response):
        success, token, message = client.login("user@example.com", "secret")
    assert success is True
    assert token == "jwt-123"
    assert client.token == "jwt-123"
    assert "successful" in message.lower()

