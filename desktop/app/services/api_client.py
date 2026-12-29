"""Backend API Client for the DataMentor AI Desktop Application.

Talks to the FastAPI backend (local or remote) on behalf of the desktop shell.
Every call is defensive: short timeouts, handled connection errors and
clear status tuples, so the GUI neither hangs nor crashes when the
server is unreachable.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Optional, Tuple
from urllib.error import HTTPError, URLError
import urllib.request
import urllib.parse

LOGGER = logging.getLogger(__name__)

# One agent turn can profile, query, run a sandboxed script and only then word
# the answer. On CPU-only inference the model call alone outlasts a short
# timeout, so chat gets the same allowance as the web client.
CHAT_TIMEOUT_SECONDS = 300.0


def _readable_error(exc: Exception, fallback: str) -> str:
    """The server's own sentence when it sent one, never a raw traceback."""
    if isinstance(exc, HTTPError):
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            return fallback
        if isinstance(body, dict):
            envelope = body.get("error")
            if isinstance(envelope, dict) and envelope.get("message"):
                return str(envelope["message"])
            if body.get("detail"):
                return str(body["detail"])
        return fallback
    if isinstance(exc, (TimeoutError, URLError)):
        return fallback
    return f"{fallback} ({exc})"


class APIClient:
    """Synchronous, thread-safe API client for desktop background workers."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        api_prefix: str = "/api/v1",
        timeout: float = 6.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_prefix = api_prefix.rstrip("/")
        if self.api_prefix and self.base_url.endswith(self.api_prefix):
            self.base_url = self.base_url[: -len(self.api_prefix)].rstrip("/")
        self.timeout = timeout
        self.token: Optional[str] = None
        self.current_user: Optional[dict[str, Any]] = None

    @property
    def api_url(self) -> str:
        return f"{self.base_url}{self.api_prefix}"

    def set_token(self, token: Optional[str]) -> None:
        self.token = token

    def check_health(self) -> Tuple[bool, dict[str, Any], str]:
        """Ping the server health endpoint.

        Returns:
            (is_healthy, payload_dict, message_or_error)
        """
        url = f"{self.base_url}/health"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DataMentorDesktop/0.2.0"})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data, "Server online"
        except (URLError, TimeoutError, OSError) as exc:
            return False, {}, f"Server unreachable: {exc}"
        except Exception as exc:
            return False, {}, f"Health check error: {exc}"

    def login(self, email: str, password: str) -> Tuple[bool, Optional[str], str]:
        """Authenticate user using OAuth2 form format.

        Returns:
            (success, access_token, message)
        """
        url = f"{self.api_url}/auth/login"
        form_data = urllib.parse.urlencode({"username": email, "password": password}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=form_data,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "DataMentorDesktop/0.2.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                token = body.get("access_token")
                self.token = token
                return True, token, "Login successful"
        except HTTPError as exc:
            try:
                err_body = json.loads(exc.read().decode("utf-8"))
                detail = err_body.get("detail", str(exc))
            except Exception:
                detail = str(exc)
            return False, None, f"Login failed: {detail}"
        except Exception as exc:
            return False, None, f"Connection error: {exc}"

    def register(self, email: str, password: str, full_name: str) -> Tuple[bool, str]:
        """Register a new account on the server."""
        url = f"{self.api_url}/auth/register"
        payload = json.dumps({
            "email": email,
            "password": password,
            "full_name": full_name,
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "DataMentorDesktop/0.2.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                token = body.get("access_token") if isinstance(body, dict) else None
                if token:
                    self.token = token
                return True, "Registration successful"
        except HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("detail", str(exc))
            except Exception:
                detail = str(exc)
            return False, f"Registration failed: {detail}"
        except Exception as exc:
            return False, f"Connection error: {exc}"

    def _auth_headers(self) -> dict[str, str]:
        headers = {"User-Agent": "DataMentorDesktop/0.2.0"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def create_project(self, name: str, description: str = "") -> Tuple[bool, dict[str, Any], str]:
        """Create a project on the remote server."""
        url = f"{self.api_url}/projects/"
        payload = json.dumps({"name": name, "description": description}).encode("utf-8")
        headers = self._auth_headers()
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data, "Project created"
        except Exception as exc:
            return False, {}, f"Could not create remote project: {exc}"

    def upload_dataset(
        self,
        project_id: str,
        file_path: str | Path,
    ) -> Tuple[bool, dict[str, Any], str]:
        """Upload a dataset file to the backend using multipart form-data."""
        path = Path(file_path)
        if not path.is_file():
            return False, {}, f"File not found: {path}"

        url = f"{self.api_url}/datasets/upload"
        boundary = f"----DataMentorBoundary{uuid.uuid4().hex}"
        crlf = "\r\n"

        file_bytes = path.read_bytes()
        filename = path.name.replace('"', "_")
        content_type = {
            ".csv": "text/csv",
            ".tsv": "text/tab-separated-values",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
            ".xls": "application/vnd.ms-excel",
        }.get(path.suffix.lower()) or mimetypes.guess_type(filename)[0] or "application/octet-stream"

        body = bytearray()
        # project_id field
        body.extend(f"--{boundary}{crlf}".encode())
        body.extend(f'Content-Disposition: form-data; name="project_id"{crlf}{crlf}'.encode())
        body.extend(f"{project_id}{crlf}".encode())
        # file field
        body.extend(f"--{boundary}{crlf}".encode())
        body.extend(f'Content-Disposition: form-data; name="file"; filename="{filename}"{crlf}'.encode())
        body.extend(f"Content-Type: {content_type}{crlf}{crlf}".encode())
        body.extend(file_bytes)
        body.extend(f"{crlf}--{boundary}--{crlf}".encode())

        headers = self._auth_headers()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        req = urllib.request.Request(url, data=bytes(body), headers=headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=max(self.timeout * 3, 30.0)) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data, "Dataset uploaded successfully"
        except Exception as exc:
            return False, {}, f"Dataset upload failed: {exc}"

    def trigger_decision_analysis(
        self,
        project_id: str,
        dataset_id: str,
        target_column: Optional[str] = None,
        requirement: str = "",
    ) -> Tuple[bool, dict[str, Any], str]:
        """Trigger the multi-engine Phase 2 decision analysis on backend."""
        url = f"{self.api_url}/analysis/decision"
        payload = json.dumps({
            "project_id": project_id,
            "dataset_id": dataset_id,
            "target_column": target_column,
            "requirement": requirement,
        }).encode("utf-8")
        headers = self._auth_headers()
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data, "Decision analysis queued"
        except Exception as exc:
            return False, {}, f"Could not trigger decision analysis: {exc}"

    def get_analysis_result(self, dataset_id: str) -> Tuple[bool, dict[str, Any], str]:
        """Fetch completed decision analysis results for a dataset."""
        url = f"{self.api_url}/analysis/datasets/{dataset_id}/result"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data, "Analysis result retrieved"
        except HTTPError as exc:
            if exc.code == 404:
                return False, {}, "No analysis result found yet"
            return False, {}, f"Server error: {exc}"
        except Exception as exc:
            return False, {}, f"Could not fetch analysis result: {exc}"

    def stream_chat(
        self,
        project_id: str,
        message: str,
        dataset_id: Optional[str] = None,
        on_event: Optional[Callable[[dict], None]] = None,
    ) -> Tuple[bool, dict[str, Any], str]:
        """Send one turn to the shared backend agent and read it as it arrives.

        ``on_event`` is called for each stage and sentence from the calling
        thread, which the worker uses to fill the bubble while the answer is
        still being written. The returned dict is the final, verified reply.
        """
        url = f"{self.api_url}/chat/stream"
        payload = json.dumps({
            "project_id": project_id,
            "message": message,
            "dataset_id": dataset_id,
        }).encode("utf-8")
        headers = self._auth_headers()
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        final: dict[str, Any] = {}
        try:
            with urllib.request.urlopen(req, timeout=CHAT_TIMEOUT_SECONDS) as resp:
                for raw in resp:
                    line = raw.decode("utf-8").strip()
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[len("data: "):])
                    kind = event.get("type")
                    if kind == "done":
                        final = event
                    elif kind == "error":
                        return False, {}, str(
                            event.get("message") or "The assistant could not answer."
                        )
                    elif on_event is not None:
                        on_event(event)
        except Exception as exc:
            return False, {}, _readable_error(
                exc, "The assistant could not be reached. Check that the server is running."
            )
        if not final:
            return False, {}, "The server closed the connection before answering. Try again."
        return True, final, "Response received"

    def download_export(self, filename: str) -> Tuple[bool, bytes, str]:
        """Fetch one file the agent generated. The server checks ownership."""
        url = f"{self.api_url}/chat/exports/{urllib.parse.quote(filename)}"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=max(self.timeout * 5, 60.0)) as resp:
                return True, resp.read(), "File downloaded"
        except Exception as exc:
            return False, b"", _readable_error(
                exc, "That file is no longer available. Ask for the export again."
            )

    def logout(self) -> None:
        self.token = None
        self.current_user = None

    def get_task_status(self, task_id: str) -> Tuple[bool, dict[str, Any], str]:
        url = f"{self.api_url}/tasks/{task_id}"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return True, json.loads(resp.read().decode("utf-8")), "Task status retrieved"
        except Exception as exc:
            return False, {}, f"Could not fetch task status: {exc}"

    def wait_for_analysis(
        self,
        dataset_id: str,
        timeout_seconds: float = 60.0,
        poll_seconds: float = 2.0,
    ) -> Tuple[bool, dict[str, Any], str]:
        """Poll a queued decision analysis without touching the GUI thread."""
        deadline = time.monotonic() + max(1.0, timeout_seconds)
        while time.monotonic() < deadline:
            success, data, message = self.get_analysis_result(dataset_id)
            if success:
                return True, data, "Analysis result retrieved"
            time.sleep(max(0.2, poll_seconds))
        return False, {}, "Analysis is still processing; check the server later"

    def clear_chat_history(self, project_id: str) -> Tuple[bool, str]:
        """Forget the server-side conversation, so a cleared chat stays cleared."""
        url = f"{self.api_url}/chat/{project_id}/history"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="DELETE")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout):
                return True, "Conversation cleared"
        except Exception as exc:
            return False, _readable_error(exc, "The server conversation could not be cleared.")

    def get_chat_history(self, project_id: str) -> Tuple[bool, list[dict[str, Any]], str]:
        """Retrieve conversation history for a project."""
        url = f"{self.api_url}/chat/{project_id}/history"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                messages = data.get("messages", [])
                return True, messages, "Chat history retrieved"
        except Exception as exc:
            return False, [], f"Could not retrieve chat history: {exc}"
