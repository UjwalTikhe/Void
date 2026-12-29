"""Runtime light/dark theme management for the native desktop client."""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QCursor, QPalette, QPixmap
from PyQt6.QtWidgets import QApplication

from app.theme.dark_theme import DarkTheme

LOGGER = logging.getLogger("datamentor.theme")

DARK_VALUES: dict[str, str] = {
    "BACKGROUND": "#09090b",
    "TOP_BAR": "#0f1115",
    "PANEL": "#0f1115",
    "PANEL_RAISED": "#151820",
    "CARD": "#141720",
    "CARD_HOVER": "#1a1e2a",
    "INPUT": "#0d0f14",
    "INPUT_FOCUS": "#121520",
    "BORDER": "#1e2230",
    "BORDER_STRONG": "#2d3348",
    "TEXT": "#ededf0",
    "TEXT_MUTED": "#9497a1",
    "TEXT_DIM": "#606470",
    "ACCENT": "#4e6bf5",
    "ACCENT_HOVER": "#637cfc",
    "ACCENT_DARK": "#3b50c7",
    "SUCCESS": "#10b981",
    "WARNING": "#f59e0b",
    "DANGER": "#ef4444",
    "INFO": "#38bdf8",
}

LIGHT_VALUES: dict[str, str] = {
    "BACKGROUND": "#f5f6f8",
    "TOP_BAR": "#ffffff",
    "PANEL": "#eef1f4",
    "PANEL_RAISED": "#ffffff",
    "CARD": "#ffffff",
    "CARD_HOVER": "#e9edf2",
    "INPUT": "#ffffff",
    "INPUT_FOCUS": "#f0f2f5",
    "BORDER": "#d5dae1",
    "BORDER_STRONG": "#b6bec9",
    "TEXT": "#1b1d22",
    "TEXT_MUTED": "#5c6470",
    "TEXT_DIM": "#858d99",
    "ACCENT": "#4e6bf5",
    "ACCENT_HOVER": "#637cfc",
    "ACCENT_DARK": "#3b50c7",
    "SUCCESS": "#16834b",
    "WARNING": "#a86600",
    "DANGER": "#c23b4d",
    "INFO": "#2563c7",
}

THEME_MODES = ("system", "dark", "light")


def _system_prefers_dark(app: QApplication) -> bool:
    """Return the OS preference without assuming a particular Qt version."""
    try:
        scheme = app.styleHints().colorScheme()
        dark_scheme = getattr(Qt, "ColorScheme", None)
        if dark_scheme is not None:
            if scheme == dark_scheme.Dark:
                return True
            if scheme == dark_scheme.Light:
                return False
    except (AttributeError, TypeError):
        pass
    try:
        return app.palette().color(QPalette.ColorRole.Window).lightness() < 128
    except (AttributeError, TypeError):
        return True


def resolve_mode(mode: str, app: QApplication | None = None) -> str:
    """Resolve ``system`` to the concrete mode used for rendering."""
    normalized = (mode or "system").strip().lower()
    if normalized not in THEME_MODES:
        normalized = "system"
    if normalized != "system":
        return normalized
    if app is None:
        return "dark"
    return "dark" if _system_prefers_dark(app) else "light"


def values_for(mode: str, accent_color: str | None = None) -> dict[str, str]:
    values = dict(LIGHT_VALUES if mode == "light" else DARK_VALUES)
    if accent_color:
        color = QColor(accent_color.strip())
        if color.isValid():
            values["ACCENT"] = color.name()
            hover = QColor(color)
            hover.setHsv(hover.hsvHue(), hover.hsvSaturation(), min(255, hover.value() + 18))
            values["ACCENT_HOVER"] = hover.name()
            dark = QColor(color)
            dark.setHsv(dark.hsvHue(), dark.hsvSaturation(), max(0, dark.value() - 18))
            values["ACCENT_DARK"] = dark.name()
    return values


def _apply_palette(app: QApplication, values: dict[str, str]) -> None:
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: values["BACKGROUND"],
        QPalette.ColorRole.WindowText: values["TEXT"],
        QPalette.ColorRole.Base: values["INPUT"],
        QPalette.ColorRole.AlternateBase: values["PANEL"],
        QPalette.ColorRole.Text: values["TEXT"],
        QPalette.ColorRole.Button: values["CARD"],
        QPalette.ColorRole.ButtonText: values["TEXT"],
        QPalette.ColorRole.ToolTipBase: values["PANEL_RAISED"],
        QPalette.ColorRole.ToolTipText: values["TEXT"],
        QPalette.ColorRole.Highlight: values["ACCENT"],
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: values["TEXT_DIM"],
        QPalette.ColorRole.Link: values["INFO"],
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    disabled = QPalette.ColorGroup.Disabled
    palette.setColor(disabled, QPalette.ColorRole.Text, QColor(values["TEXT_DIM"]))
    palette.setColor(disabled, QPalette.ColorRole.ButtonText, QColor(values["TEXT_DIM"]))
    palette.setColor(disabled, QPalette.ColorRole.WindowText, QColor(values["TEXT_DIM"]))
    app.setPalette(palette)


def apply_theme(
    app: QApplication,
    mode: str = "system",
    accent_color: str | None = None,
) -> str:
    """Apply a Fusion style, palette, and QSS theme; return the concrete mode."""
    resolved = resolve_mode(mode, app)
    values = values_for(resolved, accent_color)
    DarkTheme.configure(values)
    app.setStyle("Fusion")
    _apply_palette(app, values)
    app.setStyleSheet(DarkTheme.stylesheet())
    _apply_custom_cursor(app)
    return resolved


def _apply_custom_cursor(app: QApplication) -> None:
    """Apply custom cursor if cursor file exists in assets directory."""
    # Check for custom cursor file in multiple locations
    cursor_paths = [
        Path(__file__).resolve().parents[2] / "desktop" / "assets" / "custom_cursor.png",
        Path(__file__).resolve().parents[2] / "assets" / "custom_cursor.png",
        Path(__file__).resolve().parents[1] / "assets" / "custom_cursor.png",
    ]
    
    for cursor_path in cursor_paths:
        if cursor_path.is_file():
            try:
                cursor_pixmap = QPixmap(str(cursor_path))
                if not cursor_pixmap.isNull():
                    # Scale cursor to appropriate size if needed
                    if cursor_pixmap.width() > 64 or cursor_pixmap.height() > 64:
                        cursor_pixmap = cursor_pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    # Set the hotspot to the tip of the cursor (top-left corner)
                    cursor = QCursor(cursor_pixmap, 0, 0)
                    app.setOverrideCursor(cursor)
                    return
            except Exception as exc:
                LOGGER.warning(f"Failed to load custom cursor from {cursor_path}: {exc}")


def mode_label(mode: str) -> str:
    return {
        "dark": "Dark",
        "light": "Light",
        "system": "System default",
    }.get((mode or "system").lower(), "System default")


__all__ = [
    "DARK_VALUES",
    "LIGHT_VALUES",
    "THEME_MODES",
    "apply_theme",
    "mode_label",
    "resolve_mode",
    "values_for",
]
