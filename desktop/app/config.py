"""Configuration for the standalone DataMentor AI desktop application.

The desktop client is intentionally local-first.  It can be started without
MongoDB, Redis, a browser, or a running FastAPI server.  Optional backend
settings are kept here so a later service bridge can use the same values.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


def _load_local_env() -> None:
    """Load simple KEY=VALUE settings without requiring python-dotenv."""
    candidates = (
        Path.cwd() / ".env",
        Path(__file__).resolve().parents[1] / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    )
    for path in candidates:
        try:
            if not path.is_file():
                continue
            for raw_line in path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key:
                    os.environ.setdefault(key, value)
        except OSError:
            continue


_load_local_env()


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_optional(name: str) -> str | None:
    value = os.getenv(name)
    return value if value else None


@dataclass
class DesktopConfig:
    """Runtime settings for the PyQt6 client.

    A plain dataclass is used instead of making configuration a startup
    dependency on pydantic, Motor, or any backend package.  This keeps the
    window usable on a clean machine and prevents configuration errors from
    turning into an empty/black window.
    """

    app_name: str = "DataMentor AI"
    app_version: str = "0.2.0"
    app_description: str = "AI-assisted data science decision support"

    # Optional service settings (the local UI does not require them).
    server_url: str = "http://127.0.0.1:8000"
    auto_connect_server: bool = True
    server_timeout: float = 5.0
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "datamentor"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    llm_provider: str = "offline"
    llm_api_key: str | None = None
    llm_model: str = "local-assistant"
    max_upload_size_mb: int = 100
    upload_directory: str = "uploads"
    smoke_test: bool = False
    font_size: int = 13
    compact_mode: bool = False
    confirm_delete: bool = True
    show_recent_projects: bool = True
    open_data_folder_on_start: bool = False

    # Window settings.
    window_width: int = 1440
    window_height: int = 900
    window_min_width: int = 1080
    window_min_height: int = 680
    start_fullscreen: bool = True
    theme: str = "dark"
    accent_color: str = "#ff5a36"

    # Startup video splash screen settings.
    splash_video_path: str | None = None
    enable_splash: bool = True

    # All user data is written below this directory.
    data_directory: Path = field(
        default_factory=lambda: Path.home() / ".datamentor"
    )

    def __post_init__(self) -> None:
        self.data_directory = Path(
            os.path.expandvars(_env("DATA_DIRECTORY", str(self.data_directory)))
        ).expanduser()
        self.upload_directory = _env(
            "UPLOAD_DIRECTORY", _env("UPLOAD_DIR", self.upload_directory)
        )
        if not self.splash_video_path:
            self.splash_video_path = _env_optional("DATAMENTOR_SPLASH_VIDEO")
        self.enable_splash = _env_bool("DATAMENTOR_ENABLE_SPLASH", self.enable_splash)
        self.start_fullscreen = _env_bool("DATAMENTOR_FULLSCREEN", self.start_fullscreen)
        try:
            self.data_directory.mkdir(parents=True, exist_ok=True)
            self.upload_path.mkdir(parents=True, exist_ok=True)
        except OSError:
            # A locked-down machine can still run the shell from a temporary
            # directory rather than failing before the window is created.
            self.data_directory = Path(tempfile.gettempdir()) / "datamentor"
            self.data_directory.mkdir(parents=True, exist_ok=True)
            self.upload_path.mkdir(parents=True, exist_ok=True)

        # Read the small set of settings that are useful to the desktop
        # client.  Invalid values fall back to safe defaults rather than
        # preventing the application from starting.
        self.app_name = _env("APP_NAME", self.app_name)
        self.app_version = _env("APP_VERSION", self.app_version)
        self.theme = _env("THEME", self.theme).lower()
        self.accent_color = _env("ACCENT_COLOR", self.accent_color)
        self.max_upload_size_mb = _env_int(
            "MAX_UPLOAD_SIZE_MB", self.max_upload_size_mb
        )
        self.access_token_expire_minutes = _env_int(
            "ACCESS_TOKEN_EXPIRE_MINUTES", self.access_token_expire_minutes
        )
        self.refresh_token_expire_days = _env_int(
            "REFRESH_TOKEN_EXPIRE_DAYS", self.refresh_token_expire_days
        )
        self.server_url = _env("SERVER_URL", self.server_url)
        self.server_timeout = _env_float("SERVER_TIMEOUT", self.server_timeout)
        self.auto_connect_server = _env_bool(
            "AUTO_CONNECT_SERVER", self.auto_connect_server
        )
        self.font_size = _env_int("FONT_SIZE", self.font_size)
        self.compact_mode = _env_bool("COMPACT_MODE", self.compact_mode)
        self.confirm_delete = _env_bool("CONFIRM_DELETE", self.confirm_delete)
        self.show_recent_projects = _env_bool(
            "SHOW_RECENT_PROJECTS", self.show_recent_projects
        )
        self.open_data_folder_on_start = _env_bool(
            "OPEN_DATA_FOLDER_ON_START", self.open_data_folder_on_start
        )
        self.mongodb_uri = _env("MONGODB_URI", self.mongodb_uri)
        self.mongodb_db_name = _env("MONGODB_DB_NAME", self.mongodb_db_name)
        self.redis_url = _env("REDIS_URL", self.redis_url)
        self.jwt_secret_key = _env("JWT_SECRET_KEY", self.jwt_secret_key)
        self.jwt_algorithm = _env("JWT_ALGORITHM", self.jwt_algorithm)
        self.llm_provider = _env("LLM_PROVIDER", self.llm_provider)
        self.llm_api_key = _env_optional("LLM_API_KEY") or self.llm_api_key
        self.llm_model = _env("LLM_MODEL", self.llm_model)

    @property
    def upload_path(self) -> Path:
        return self.data_directory / self.upload_directory

    @property
    def uploads_dir(self) -> str:
        """Compatibility alias used by the older desktop modules."""
        return str(self.upload_path)

    @property
    def workspace_file(self) -> Path:
        return self.data_directory / "workspace.json"

    @property
    def settings_file(self) -> Path:
        return self.data_directory / "settings.json"


_CONFIG_SINGLETON: DesktopConfig | None = None


def get_config() -> DesktopConfig:
    """Return the legacy shared config without import-time filesystem work."""
    global _CONFIG_SINGLETON
    if _CONFIG_SINGLETON is None:
        _CONFIG_SINGLETON = DesktopConfig()
    return _CONFIG_SINGLETON


def __getattr__(name: str):
    if name == "config":
        return get_config()
    raise AttributeError(name)


__all__ = ["DesktopConfig", "config", "get_config"]  # noqa: F822
