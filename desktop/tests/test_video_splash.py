"""Tests for the startup video loading / splash screen component."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from app.config import DesktopConfig
from app.video_splash import VideoSplashScreen, find_splash_video


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_find_splash_video_returns_none_when_empty(tmp_path: Path) -> None:
    cfg = DesktopConfig(smoke_test=True, enable_splash=False)
    assert find_splash_video(cfg) is None


def test_find_splash_video_with_explicit_config_path(tmp_path: Path) -> None:
    video_file = tmp_path / "test_splash.mp4"
    video_file.write_bytes(b"dummy video data 12345")

    cfg = DesktopConfig(splash_video_path=str(video_file), enable_splash=True)
    found = find_splash_video(cfg)
    assert found is not None
    assert found.resolve() == video_file.resolve()


def test_find_splash_video_with_env_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    video_file = tmp_path / "env_splash.mp4"
    video_file.write_bytes(b"dummy video data 67890")

    monkeypatch.setenv("DATAMENTOR_SPLASH_VIDEO", str(video_file))
    cfg = DesktopConfig(enable_splash=True)
    found = find_splash_video(cfg)
    assert found is not None
    assert found.resolve() == video_file.resolve()


def test_video_splash_screen_audio_is_muted(qapp: QApplication, tmp_path: Path) -> None:
    video_file = tmp_path / "test.mp4"
    video_file.write_bytes(b"dummy data")

    finished_callback = MagicMock()
    splash = VideoSplashScreen(
        video_path=video_file,
        on_finished=finished_callback,
    )

    # Audio MUST be 100% muted
    assert splash.audio_output.isMuted() is True
    assert splash.audio_output.volume() == 0.0

    # Window flags must be frameless splash
    flags = splash.windowFlags()
    assert bool(flags & Qt.WindowType.FramelessWindowHint)
    assert bool(flags & Qt.WindowType.SplashScreen)

    # Calling finish must trigger the callback
    splash.finish()
    assert finished_callback.called


def test_video_splash_screen_skip_key_event(qapp: QApplication, tmp_path: Path) -> None:
    video_file = tmp_path / "test.mp4"
    video_file.write_bytes(b"dummy data")

    finished_callback = MagicMock()
    splash = VideoSplashScreen(
        video_path=video_file,
        on_finished=finished_callback,
    )

    # Escape key triggers skip
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    splash.keyPressEvent(event)
    assert finished_callback.called


def test_video_splash_screen_fullscreen(qapp: QApplication, tmp_path: Path) -> None:
    video_file = tmp_path / "test.mp4"
    video_file.write_bytes(b"dummy data")

    finished_callback = MagicMock()
    splash = VideoSplashScreen(
        video_path=video_file,
        on_finished=finished_callback,
        fullscreen=True,
    )

    assert splash.fullscreen is True
    splash.play()
    assert splash.isFullScreen() or splash.isVisible()
    splash.finish(immediate=True)
    assert finished_callback.called
