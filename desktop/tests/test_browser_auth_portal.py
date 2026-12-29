"""The loopback sign-in portal must hold email fields to the shared rule."""

from __future__ import annotations

import io
import json

from app.auth.browser_auth import AuthLoopbackHandler
from app.validation import EMAIL_HINT, EMAIL_PATTERN


class _Server:
    backend_url = "http://127.0.0.1:8000"


class _FakeHandler:
    def __init__(self, body: bytes = b"") -> None:
        self.server = _Server()
        self.headers = {"Content-Length": str(len(body))}
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.status = 0

    def send_response(self, code: int) -> None:
        self.status = code

    def send_header(self, key: str, value: str) -> None:
        return

    def end_headers(self) -> None:
        return


def test_portal_ships_the_shared_email_rule() -> None:
    handler = _FakeHandler()
    AuthLoopbackHandler._serve_login_portal(handler)
    page = handler.wfile.getvalue().decode("utf-8")

    assert f"const emailPattern = /{EMAIL_PATTERN.pattern}/;" in page
    assert EMAIL_HINT in page
    assert "novalidate" in page


def test_portal_submit_rejects_a_plain_username() -> None:
    body = json.dumps({"mode": "login", "email": "ujwal", "password": "whatever"}).encode("utf-8")
    handler = _FakeHandler(body)
    AuthLoopbackHandler._handle_portal_submit(handler)
    response = json.loads(handler.wfile.getvalue().decode("utf-8"))

    assert handler.status == 422
    assert response == {"success": False, "error": EMAIL_HINT}
