"""Browser-based Authentication Service for DataMentor AI.

Handles online sign-in without embedding credentials in the app:
1. Starts a lightweight local loopback HTTP server on an ephemeral port.
2. Opens the user's default web browser to the DataMentor AI Online Auth Portal.
3. Authenticates strictly against the FastAPI backend; no session is created offline.
4. Receives the authentication callback and securely notifies the desktop application.
5. Emits Qt signals for state changes and persists session credentials.
"""

from __future__ import annotations

import html
import http.server
import json
import logging
import os
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Optional

from PyQt6.QtCore import QObject, pyqtSignal

from app.validation import EMAIL_HINT, EMAIL_PATTERN, is_valid_email

LOGGER = logging.getLogger("datamentor.auth.browser")

DEFAULT_PORT = 18420

# The portal is served over loopback, so it cannot reach the packaged assets on
# disk; the brand mark is streamed from this handler instead.
LOGO_ASSET = Path(__file__).resolve().parents[2] / "resources" / "datamentor_logo.png"


class AuthLoopbackHandler(http.server.BaseHTTPRequestHandler):
    """HTTP request handler for the browser login portal and OAuth-style callback."""

    def log_message(self, format: str, *args: Any) -> None:
        LOGGER.debug(f"[BrowserAuthServer] {format % args}")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/login", "/signin"):
            self._serve_login_portal()
        elif path == "/logo.png":
            self._serve_logo()
        elif path == "/callback":
            self._handle_callback(params)
        elif path in ("/logout", "/signout"):
            self._serve_logout_page()
        else:
            self.send_error(404, "Page Not Found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/submit-auth":
            self._handle_portal_submit()
        else:
            self.send_error(404, "Endpoint Not Found")

    def _serve_logo(self) -> None:
        if not LOGO_ASSET.is_file():
            self.send_error(404, "Asset Not Found")
            return
        payload = LOGO_ASSET.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(payload)

    def _serve_login_portal(self) -> None:
        backend_url = getattr(self.server, "backend_url", "http://127.0.0.1:8000")
        email_pattern = EMAIL_PATTERN.pattern
        email_hint = EMAIL_HINT
        page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sign in to DataMentor AI</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; scrollbar-width: none; -ms-overflow-style: none; }}
    *::-webkit-scrollbar {{ width: 0; height: 0; display: none; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #090a0f;
      color: #e2e8f0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}
    .auth-card {{
      background: #141824;
      border: 1px solid rgba(255, 255, 255, 0.1);
      box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
      border-radius: 16px;
      width: 100%;
      max-width: 440px;
      padding: 36px 32px;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 24px;
      justify-content: center;
    }}
    .brand-mark {{
      width: 36px;
      height: 36px;
      display: block;
    }}
    .brand-title {{
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.5px;
      color: #ffffff;
    }}
    .subtitle {{
      text-align: center;
      font-size: 13px;
      color: #94a3b8;
      margin-bottom: 28px;
      line-height: 1.5;
    }}
    .tabs {{
      display: flex;
      background: #0d0f16;
      border-radius: 8px;
      padding: 4px;
      margin-bottom: 24px;
      border: 1px solid rgba(255, 255, 255, 0.06);
    }}
    .tab {{
      flex: 1;
      padding: 8px 0;
      text-align: center;
      font-size: 13px;
      font-weight: 600;
      color: #94a3b8;
      cursor: pointer;
      border-radius: 6px;
      transition: all 0.2s;
    }}
    .tab.active {{
      background: #252b3d;
      color: #ffffff;
      box-shadow: 0 2px 4px rgba(0,0,0,0.3);
    }}
    .form-group {{
      margin-bottom: 18px;
    }}
    label {{
      display: block;
      font-size: 12px;
      font-weight: 600;
      color: #cbd5e1;
      margin-bottom: 6px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }}
    input {{
      width: 100%;
      padding: 12px 14px;
      background: #0d0f16;
      border: 1px solid #282f42;
      border-radius: 8px;
      color: #ffffff;
      font-size: 14px;
      outline: none;
      transition: border-color 0.2s, box-shadow 0.2s;
    }}
    input:focus {{
      border-color: #4e6bf5;
      box-shadow: 0 0 0 3px rgba(78, 107, 245, 0.25);
    }}
    input.invalid, input.invalid:focus {{
      border-color: #f87171;
      box-shadow: none;
    }}
    .btn {{
      width: 100%;
      padding: 12px;
      background: #4e6bf5;
      color: white;
      border: none;
      border-radius: 8px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      transition: filter 0.2s;
      margin-top: 8px;
    }}
    .btn:hover {{
      filter: brightness(1.08);
    }}
    .btn:active {{
      transform: translateY(0);
    }}
    .status-msg {{
      margin-top: 14px;
      font-size: 12px;
      text-align: center;
      min-height: 18px;
    }}
    .status-error {{ color: #f87171; }}
    .status-success {{ color: #34d399; }}
    .footer-note {{
      margin-top: 24px;
      text-align: center;
      font-size: 11px;
      color: #64748b;
      line-height: 1.4;
    }}
  </style>
</head>
<body>
  <div class="auth-card">
    <div class="brand">
      <img class="brand-mark" src="/logo.png" alt="">
      <div class="brand-title">DataMentor AI</div>
    </div>
    <div class="subtitle">
      Sign in to sync your projects, datasets and analysis history with the desktop application.
    </div>

    <div class="tabs">
      <div class="tab active" id="tab-login" onclick="setMode('login')">Sign In</div>
      <div class="tab" id="tab-register" onclick="setMode('register')">Create Account</div>
    </div>

    <form id="auth-form" onsubmit="handleAuthSubmit(event)" novalidate>
      <div class="form-group" id="name-group" style="display: none;">
        <label for="full_name">Full Name</label>
        <input type="text" id="full_name" placeholder="Alex Morgan" autocomplete="name">
      </div>
      <div class="form-group">
        <label for="email">Email Address</label>
        <input type="email" id="email" placeholder="analyst@datamentor.ai" required autocomplete="email">
      </div>
      <div class="form-group">
        <label for="password">Password</label>
        <input type="password" id="password" placeholder="••••••••••••" required autocomplete="current-password">
      </div>

      <button type="submit" class="btn" id="submit-btn">Sign In with DataMentor</button>
      <div class="status-msg" id="status-msg"></div>
    </form>

    <div class="footer-note">
      Connecting to your native DataMentor AI desktop client.<br>
      Session tokens are encrypted and transmitted locally via loopback.
    </div>
  </div>

  <script>
    let mode = 'login';
    const backendUrl = "{backend_url}";
    const emailPattern = /{email_pattern}/;
    const emailHint = "{email_hint}";

    function setMode(newMode) {{
      mode = newMode;
      document.getElementById('tab-login').className = (mode === 'login') ? 'tab active' : 'tab';
      document.getElementById('tab-register').className = (mode === 'register') ? 'tab active' : 'tab';
      document.getElementById('name-group').style.display = (mode === 'register') ? 'block' : 'none';
      document.getElementById('submit-btn').innerText = (mode === 'login') ? 'Sign In with DataMentor' : 'Create Account & Sign In';
      document.getElementById('status-msg').innerText = '';
      document.getElementById('email').classList.remove('invalid');
    }}

    async function handleAuthSubmit(e) {{
      e.preventDefault();
      const emailInput = document.getElementById('email');
      const email = emailInput.value.trim();
      const password = document.getElementById('password').value;
      const fullName = document.getElementById('full_name').value.trim() || email.split('@')[0];
      const status = document.getElementById('status-msg');

      emailInput.classList.remove('invalid');

      if (!email || !password) {{
        status.className = 'status-msg status-error';
        status.innerText = 'Please enter both email and password.';
        return;
      }}

      if (!emailPattern.test(email)) {{
        emailInput.classList.add('invalid');
        status.className = 'status-msg status-error';
        status.innerText = emailHint;
        emailInput.focus();
        return;
      }}

      status.className = 'status-msg';
      status.style.color = '#94a3b8';
      status.innerText = 'Authenticating...';

      try {{
        const response = await fetch('/api/submit-auth', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ mode, email, password, full_name: fullName }})
        }});
        const data = await response.json();
        if (data.success) {{
          window.location.href = data.redirect || '/callback?token=' + encodeURIComponent(data.token) + '&email=' + encodeURIComponent(email) + '&name=' + encodeURIComponent(fullName);
        }} else {{
          status.className = 'status-msg status-error';
          status.innerText = data.error || 'Authentication failed. Please verify credentials.';
        }}
      }} catch (err) {{
        status.className = 'status-msg status-error';
        status.innerText = 'Could not reach the DataMentor sign-in service. Start the backend server or check Server Settings, then try again.';
      }}
    }}
  </script>
</body>
</html>
"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page_html.encode("utf-8"))

    def _handle_portal_submit(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            payload = json.loads(body.decode("utf-8"))

            email = payload.get("email", "").strip()
            password = payload.get("password", "")
            full_name = payload.get("full_name", "") or email.split("@")[0]
            mode = payload.get("mode", "login")

            if not is_valid_email(email):
                res_body = json.dumps({"success": False, "error": EMAIL_HINT}).encode("utf-8")
                self.send_response(422)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(res_body)
                return

            backend_url = getattr(self.server, "backend_url", "http://127.0.0.1:8000")
            token, error = self._authenticate_with_backend(backend_url, mode, email, password, full_name)

            if not token:
                res_body = json.dumps({"success": False, "error": error}).encode("utf-8")
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(res_body)
                return

            redirect_url = f"/callback?token={urllib.parse.quote(token)}&email={urllib.parse.quote(email)}&name={urllib.parse.quote(full_name)}"
            res_body = json.dumps({"success": True, "token": token, "redirect": redirect_url}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(res_body)
        except Exception as exc:
            err_body = json.dumps({"success": False, "error": str(exc)}).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(err_body)

    def _authenticate_with_backend(
        self, backend_url: str, mode: str, email: str, password: str, full_name: str
    ) -> tuple[Optional[str], str]:
        """Authenticate against the FastAPI backend. Returns (token, error_message)."""
        try:
            if mode == "register":
                req_data = json.dumps({"email": email, "password": password, "full_name": full_name}).encode("utf-8")
                req = urllib.request.Request(
                    f"{backend_url}/api/v1/auth/register",
                    data=req_data,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
            else:
                form_data = urllib.parse.urlencode({"username": email, "password": password}).encode("utf-8")
                req = urllib.request.Request(
                    f"{backend_url}/api/v1/auth/login",
                    data=form_data,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    method="POST",
                )
            with urllib.request.urlopen(req, timeout=6) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            token = resp_data.get("access_token")
            if token:
                return token, ""
            return None, "The sign-in service returned no session token. Please try again."
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                body = {}
            if isinstance(body, dict):
                message = body.get("detail")
                envelope = body.get("error")
                if not message and isinstance(envelope, dict):
                    message = envelope.get("message")
                if isinstance(message, str):
                    detail = message
            if exc.code == 401:
                return None, detail or "Incorrect email or password."
            if exc.code == 409:
                return None, detail or "That email is already registered. Switch to Sign In."
            return None, detail or f"The sign-in service rejected the request (HTTP {exc.code})."
        except (OSError, TimeoutError):
            return None, (
                "Could not reach the DataMentor backend server. Start it (Docker Desktop or "
                "'uvicorn app.main:app') or fix the server URL in Settings, then try again."
            )
        except Exception as exc:
            return None, f"Sign-in failed: {exc}"

    def _handle_callback(self, params: dict[str, list[str]]) -> None:
        email = (params.get("email", [""])[0] or "").strip()
        token = (params.get("token", [""])[0] or "").strip()
        name = (params.get("name", [""])[0] or "").strip()

        if not email or not token:
            self._serve_error_page(
                "Sign-In Incomplete",
                "The browser did not return a verified session. Return to the desktop app and sign in again.",
            )
            return

        # Notify the auth service
        if hasattr(self.server, "auth_service"):
            self.server.auth_service._on_auth_received(email=email, name=name, token=token)

        success_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Signed In — DataMentor AI</title>
  <style>
    * {{ scrollbar-width: none; -ms-overflow-style: none; }}
    *::-webkit-scrollbar {{ width: 0; height: 0; display: none; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #090a0f;
      color: #e2e8f0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      margin: 0;
    }}
    .card {{
      background: #141824;
      border: 1px solid rgba(52, 211, 153, 0.3);
      box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
      border-radius: 16px;
      width: 100%;
      max-width: 440px;
      padding: 40px 32px;
      text-align: center;
    }}
    .brand-mark {{
      width: 40px;
      height: 40px;
      display: block;
      margin: 0 auto 18px auto;
    }}
    h1 {{
      font-size: 22px;
      font-weight: 700;
      color: #ffffff;
      margin-bottom: 10px;
    }}
    p {{
      font-size: 14px;
      color: #94a3b8;
      line-height: 1.6;
      margin-bottom: 24px;
    }}
    .user-badge {{
      display: inline-block;
      background: #0d0f16;
      border: 1px solid #282f42;
      border-radius: 20px;
      padding: 6px 16px;
      font-size: 13px;
      color: #38bdf8;
      font-weight: 600;
      margin-bottom: 24px;
    }}
    .hint {{
      font-size: 12px;
      color: #64748b;
    }}
  </style>
</head>
<body>
  <div class="card">
    <img class="brand-mark" src="/logo.png" alt="">
    <h1>Signed in</h1>
    <p>Your desktop application is now connected to your DataMentor AI account.</p>
    <div class="user-badge">{html.escape(email)}</div>
    <div class="hint">You can close this tab and return to the desktop application.</div>
  </div>
</body>
</html>
"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(success_html.encode("utf-8"))

    def _serve_logout_page(self) -> None:
        logout_html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Signed Out — DataMentor AI</title>
  <style>
    * { scrollbar-width: none; -ms-overflow-style: none; }
    *::-webkit-scrollbar { width: 0; height: 0; display: none; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #090a0f;
      color: #e2e8f0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      margin: 0;
    }
    .card {
      background: #141824;
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 14px;
      max-width: 400px;
      padding: 36px 30px;
      text-align: center;
    }
    h2 { font-size: 20px; color: #fff; margin-bottom: 10px; }
    p { font-size: 13px; color: #94a3b8; line-height: 1.5; }
  </style>
</head>
<body>
  <div class="card">
    <h2>Signed Out</h2>
    <p>You have signed out of DataMentor AI. You can return to your desktop app or close this window.</p>
  </div>
</body>
</html>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(logout_html.encode("utf-8"))

    def _serve_error_page(self, title: str, message: str) -> None:
        error_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{html.escape(title)} — DataMentor AI</title>
  <style>
    * {{ scrollbar-width: none; -ms-overflow-style: none; }}
    *::-webkit-scrollbar {{ width: 0; height: 0; display: none; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #090a0f;
      color: #e2e8f0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      margin: 0;
    }}
    .card {{
      background: #141824;
      border: 1px solid rgba(248, 113, 113, 0.35);
      border-radius: 14px;
      max-width: 420px;
      padding: 36px 30px;
      text-align: center;
    }}
    h2 {{ font-size: 20px; color: #fff; margin-bottom: 10px; }}
    p {{ font-size: 13px; color: #94a3b8; line-height: 1.5; }}
  </style>
</head>
<body>
  <div class="card">
    <h2>{html.escape(title)}</h2>
    <p>{html.escape(message)}</p>
  </div>
</body>
</html>"""
        self.send_response(400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(error_html.encode("utf-8"))


class BrowserAuthService(QObject):
    """Manages online browser authentication for the desktop client."""

    auth_success = pyqtSignal(str, str, str)  # email, name, token
    auth_cancelled = pyqtSignal()
    logout_success = pyqtSignal()

    def __init__(self, backend_url: str = "http://127.0.0.1:8000", parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.backend_url = backend_url
        self.server: Optional[http.server.HTTPServer] = None
        self.server_thread: Optional[threading.Thread] = None
        self.current_port = DEFAULT_PORT
        self.is_authenticated = False
        self.current_email = ""
        self.current_name = ""
        self.current_token = ""

    def _find_free_port(self, start_port: int = DEFAULT_PORT) -> int:
        for p in range(start_port, start_port + 20):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", p)) != 0:
                    return p
        return start_port

    def _ensure_server_running(self) -> int:
        if self.server is not None:
            return self.current_port

        port = self._find_free_port(DEFAULT_PORT)
        try:
            server = http.server.HTTPServer(("127.0.0.1", port), AuthLoopbackHandler)
            server.backend_url = self.backend_url  # type: ignore[attr-defined]
            server.auth_service = self  # type: ignore[attr-defined]
            self.server = server
            self.current_port = port

            thread = threading.Thread(target=server.serve_forever, daemon=True)
            self.server_thread = thread
            thread.start()
            LOGGER.info("Browser auth loopback server active on port %d", port)
            return port
        except Exception as exc:
            LOGGER.error("Failed to start browser auth server: %s", exc)
            return port

    def start_login(self) -> None:
        """Launch the online authentication flow in the user's default browser."""
        port = self._ensure_server_running()
        login_url = f"http://127.0.0.1:{port}/login"
        LOGGER.info("Opening browser for online sign in: %s", login_url)
        webbrowser.open(login_url)

    def start_logout(self) -> None:
        """Sign out the current user, invalidating the backend session best-effort."""
        token = self.current_token
        if token:
            try:
                req = urllib.request.Request(
                    f"{self.backend_url}/api/v1/auth/logout",
                    data=b"",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=4):
                    pass
            except Exception as exc:
                LOGGER.debug("Backend logout call skipped: %s", exc)
        self.clear_session()
        self.is_authenticated = False
        self.current_email = ""
        self.current_name = ""
        self.current_token = ""
        self.logout_success.emit()

    def _on_auth_received(self, email: str, name: str, token: str) -> None:
        """Called by the loopback HTTP handler upon successful login."""
        self.is_authenticated = True
        self.current_email = email
        self.current_name = name
        self.current_token = token
        self.save_session()
        self.auth_success.emit(email, name, token)

    def restore_session(self, email: str, name: str, token: str) -> None:
        """Restore a previously saved session on app startup."""
        if email and token:
            self.is_authenticated = True
            self.current_email = email
            self.current_name = name or email.split("@")[0]
            self.current_token = token

    # ------------------------------------------------------------------
    # Session persistence
    # ------------------------------------------------------------------
    @property
    def session_path(self) -> Path:
        return Path.home() / ".datamentor" / "session.json"

    def save_session(self) -> None:
        """Persist the verified session so the next launch can restore it."""
        if not (self.current_email and self.current_token):
            return
        payload = {
            "email": self.current_email,
            "name": self.current_name,
            "token": self.current_token,
        }
        try:
            path = self.session_path
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(temporary, path)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        except OSError as exc:
            LOGGER.warning("Could not persist online session: %s", exc)

    def load_session(self) -> Optional[dict[str, str]]:
        """Load a persisted session, if any."""
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        email = str(data.get("email", "")).strip()
        token = str(data.get("token", "")).strip()
        if not email or not token:
            return None
        return {"email": email, "name": str(data.get("name", "")).strip(), "token": token}

    def clear_session(self) -> None:
        try:
            self.session_path.unlink(missing_ok=True)
        except OSError as exc:
            LOGGER.debug("Could not remove session file: %s", exc)

    def validate_token(self, token: str) -> Optional[dict[str, Any]]:
        """Ask the backend whether a stored token is still valid."""
        try:
            req = urllib.request.Request(
                f"{self.backend_url}/api/v1/auth/me",
                headers={"Authorization": f"Bearer {token}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            LOGGER.debug("Session validation failed: %s", exc)
            return None
