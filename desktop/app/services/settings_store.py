"""Persistent, local user preferences for the desktop application."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.theme.theme_manager import THEME_MODES


class SettingsError(RuntimeError):
    """Raised when user settings cannot be loaded or saved."""


@dataclass
class AppSettings:
    """Safe, non-secret preferences persisted beside the local workspace."""

    theme: str = "dark"
    accent_color: str = "#ff5a36"
    font_size: int = 13
    auto_connect_server: bool = True
    server_url: str = "http://127.0.0.1:8000"
    server_timeout: float = 5.0
    confirm_delete: bool = True
    show_recent_projects: bool = True
    compact_mode: bool = False
    open_data_folder_on_start: bool = False
    web_grounding: bool = True
    ollama_model: str = "llama3.2"

    def normalized(self) -> "AppSettings":
        theme = str(self.theme).strip().lower()
        if theme not in THEME_MODES:
            theme = "dark"
        try:
            font_size = max(10, min(18, int(self.font_size)))
        except (TypeError, ValueError):
            font_size = 13
        try:
            timeout = max(1.0, min(60.0, float(self.server_timeout)))
        except (TypeError, ValueError):
            timeout = 5.0
        url = str(self.server_url or "").strip().rstrip("/")
        if not url:
            url = "http://127.0.0.1:8000"
        color = str(self.accent_color or "#ff5a36").strip()
        if not (len(color) == 7 and color.startswith("#")):
            color = "#ff5a36"
        model = str(self.ollama_model or "").strip()[:64] or "llama3.2"
        return AppSettings(
            theme=theme,
            accent_color=color,
            font_size=font_size,
            auto_connect_server=bool(self.auto_connect_server),
            server_url=url,
            server_timeout=timeout,
            confirm_delete=bool(self.confirm_delete),
            show_recent_projects=bool(self.show_recent_projects),
            compact_mode=bool(self.compact_mode),
            open_data_folder_on_start=bool(self.open_data_folder_on_start),
            web_grounding=bool(self.web_grounding),
            ollama_model=model,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.normalized())

    @classmethod
    def from_dict(cls, value: dict[str, Any] | None) -> "AppSettings":
        value = value if isinstance(value, dict) else {}
        known = {field.name for field in fields(cls)}
        clean = {key: item for key, item in value.items() if key in known}
        return cls(**clean).normalized()


class SettingsStore:
    """Atomically persisted JSON settings with corruption recovery."""

    VERSION = 1

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path or (Path.home() / ".datamentor" / "settings.json")).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                raise ValueError("settings root must be an object")
            stored = value.get("settings", value)
            if not isinstance(stored, dict):
                raise ValueError("settings payload must be an object")
            return AppSettings.from_dict(stored)
        except (OSError, ValueError, json.JSONDecodeError):
            backup = self.path.with_suffix(
                self.path.suffix
                + f".corrupt-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
            )
            try:
                self.path.replace(backup)
            except OSError:
                pass
            return AppSettings()

    def save(self, settings: AppSettings) -> AppSettings:
        normalized = settings.normalized()
        payload = {"version": self.VERSION, "settings": normalized.to_dict()}
        temporary: str | None = None
        try:
            fd, temporary = tempfile.mkstemp(
                prefix="settings-", suffix=".tmp", dir=str(self.path.parent)
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            return normalized
        except OSError as exc:
            raise SettingsError(f"Could not save settings: {exc}") from exc
        finally:
            if temporary:
                try:
                    if os.path.exists(temporary):
                        os.unlink(temporary)
                except OSError:
                    pass

    def reset(self) -> AppSettings:
        defaults = AppSettings()
        self.save(defaults)
        return defaults

    def update(self, **changes: Any) -> AppSettings:
        current = self.load().to_dict()
        current.update(changes)
        return self.save(AppSettings.from_dict(current))


__all__ = ["AppSettings", "SettingsError", "SettingsStore"]
