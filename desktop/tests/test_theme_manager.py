from __future__ import annotations

from PyQt6.QtWidgets import QApplication

from app.theme.dark_theme import DarkTheme
from app.theme.theme_manager import apply_theme, resolve_mode


def test_light_theme_updates_legacy_tokens() -> None:
    app = QApplication.instance() or QApplication([])
    resolved = apply_theme(app, "light", "#ff0000")
    assert resolved == "light"
    assert DarkTheme.TEXT == "#1b1d22"
    assert DarkTheme.ACCENT == "#ff0000"
    assert "background: #f5f6f8" in app.styleSheet()
    apply_theme(app, "dark", "#00ff00")
    assert DarkTheme.TEXT == "#ededf0"
    assert resolve_mode("system", app) in {"dark", "light"}
