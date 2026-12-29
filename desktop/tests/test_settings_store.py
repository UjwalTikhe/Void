from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import QApplication

from app.services.settings_store import AppSettings, SettingsStore
from app.settings_dialog import SettingsDialog


def test_settings_round_trip_and_clamping(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    settings = AppSettings(
        theme="light",
        accent_color="#123456",
        font_size=99,
        server_timeout=999,
        server_url="http://example.test:8000/",
        confirm_delete=False,
    )
    saved = store.save(settings)
    assert saved.theme == "light"
    assert saved.font_size == 18
    assert saved.server_timeout == 60
    assert saved.server_url == "http://example.test:8000"
    assert saved.confirm_delete is False

    loaded = store.load()
    assert loaded.theme == "light"
    assert loaded.accent_color == "#123456"
    assert store.update(compact_mode=True).compact_mode is True
    assert store.reset().theme == "dark"


def test_corrupt_settings_fall_back_to_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("not-json", encoding="utf-8")
    settings = SettingsStore(path).load()
    assert settings == AppSettings()
    assert any(path.parent.glob("settings.json.corrupt-*"))


def test_settings_dialog_exposes_theme_radio_buttons(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    dialog = SettingsDialog(AppSettings(), tmp_path)
    assert dialog.dark_radio.objectName() == "darkThemeRadio"
    assert dialog.light_radio.objectName() == "lightThemeRadio"
    assert dialog.system_radio.objectName() == "systemThemeRadio"
    assert dialog.dark_radio.isChecked()
    dialog.close()
    app.processEvents()
