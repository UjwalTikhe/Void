"""Font discovery helpers for reliable Qt rendering."""

from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtGui import QFont, QFontDatabase
from PyQt6.QtWidgets import QApplication


def install_ui_font(app: QApplication) -> str:
    """Register a system UI font when the Qt plugin has no font database."""
    candidates = (
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / "SegUIVar.ttf",
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf",
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    )

    for candidate in candidates:
        if not candidate.exists():
            continue
        font_id = QFontDatabase.addApplicationFont(str(candidate))
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                family = families[0]
                app.setFont(QFont(family, 10))
                return family
    family = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
    app.setFont(QFont(family, 10))
    return family


__all__ = ["install_ui_font"]
