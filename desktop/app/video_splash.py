"""Video splash screen and startup loader for DataMentor AI desktop.

Plays an introductory loading video (muted) when the application launches,
then smoothly transitions to the main workspace window.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

LOGGER = logging.getLogger("datamentor.splash")

# Candidate search locations relative to desktop/ and project root
_CANDIDATE_PATHS = (
    # desktop/assets directory
    Path(__file__).resolve().parents[1] / "assets" / "splash.mp4",
    Path(__file__).resolve().parents[1] / "assets" / "splash.mov",
    Path(__file__).resolve().parents[1] / "assets" / "splash.webm",
    Path(__file__).resolve().parents[1] / "assets" / "splash.mkv",
    Path(__file__).resolve().parents[1] / "assets" / "splash.avi",
    Path(__file__).resolve().parents[1] / "assets" / "intro.mp4",
    Path(__file__).resolve().parents[1] / "assets" / "intro.mov",
    Path(__file__).resolve().parents[1] / "assets" / "intro.webm",
    Path(__file__).resolve().parents[1] / "assets" / "loading.mp4",
    Path(__file__).resolve().parents[1] / "assets" / "loading.mov",
    Path(__file__).resolve().parents[1] / "assets" / "loading.webm",
    # project root assets directory
    Path(__file__).resolve().parents[2] / "assets" / "splash.mp4",
    Path(__file__).resolve().parents[2] / "assets" / "intro.mp4",
    Path(__file__).resolve().parents[2] / "assets" / "loading.mp4",
    Path(__file__).resolve().parents[2] / "assets" / "video" / "splash.mp4",
)


def find_splash_video(config: Optional[object] = None) -> Optional[Path]:
    """Find the startup video file if one is configured or present.
    
    Checks in order:
    1. config.splash_video_path if explicitly set
    2. DATAMENTOR_SPLASH_VIDEO environment variable
    3. Standard candidate paths in desktop/assets/ and assets/
    
    Returns the resolved Path if a valid existing file is found, else None.
    """
    if config is not None:
        if not getattr(config, "enable_splash", True):
            return None
        cfg_path = getattr(config, "splash_video_path", None)
        if cfg_path:
            p = Path(cfg_path).expanduser().resolve()
            if p.is_file() and p.stat().st_size > 0:
                return p

    # Check environment variable
    env_path = os.getenv("DATAMENTOR_SPLASH_VIDEO")
    if env_path:
        p = Path(env_path).expanduser().resolve()
        if p.is_file() and p.stat().st_size > 0:
            return p

    # Check auto-discovery candidates
    for candidate in _CANDIDATE_PATHS:
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate.resolve()
        except OSError:
            continue

    return None


class ClickableVideoWidget(QVideoWidget):
    """QVideoWidget subclass that emits a clicked signal on mouse press."""

    clicked = pyqtSignal()

    def mousePressEvent(self, event: Optional[QMouseEvent]) -> None:
        self.clicked.emit()
        super().mousePressEvent(event)


class VideoSplashScreen(QWidget):
    """Frameless startup video splash window with muted audio and smooth exit.
    
    Features:
    - Guaranteed muted audio via QAudioOutput (setMuted(True) and volume 0.0)
    - Auto-centered on active display screen
    - Multiple skip affordances (Mouse click, Esc, Space, Return)
    - Auto-transition on EndOfMedia or StoppedState
    - Safety watchdog timer to prevent hangs on corrupted media files
    - Smooth fade-out animation when transitioning to main window
    """

    def __init__(
        self,
        video_path: Path | str,
        on_finished: Optional[Callable[[], None]] = None,
        parent: Optional[QWidget] = None,
        window_width: int = 960,
        window_height: int = 540,
        max_timeout_sec: float = 60.0,
        fullscreen: bool = True,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.SplashScreen,
        )

        self.video_path = Path(video_path).resolve()
        self.on_finished = on_finished
        self.max_timeout_sec = max_timeout_sec
        self.fullscreen = fullscreen
        self._is_finishing = False
        self._has_started = False

        self.setObjectName("videoSplashScreen")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setStyleSheet("background-color: #09090b;")

        if not self.fullscreen:
            self.setFixedSize(window_width, window_height)

        self._build_ui()
        self._setup_media_player()
        if not self.fullscreen:
            self._center_on_screen()

    def _build_ui(self) -> None:
        """Create video container and subtle skip indicator."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Video container
        self.video_widget = ClickableVideoWidget(self)
        self.video_widget.setStyleSheet("background-color: #09090b;")
        self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.video_widget.setCursor(Qt.CursorShape.PointingHandCursor)
        self.video_widget.clicked.connect(self.finish)
        layout.addWidget(self.video_widget, 1)

        # Bottom subtle hint bar
        self.hint_bar = QFrame(self)
        self.hint_bar.setFixedHeight(34)
        self.hint_bar.setStyleSheet("background-color: #09090b; border: none;")
        hint_layout = QHBoxLayout(self.hint_bar)
        hint_layout.setContentsMargins(24, 0, 24, 8)

        brand_label = QLabel("DataMentor AI", self.hint_bar)
        brand_label.setStyleSheet(
            "color: rgba(255, 255, 255, 0.35); font-size: 12px; font-weight: 600; letter-spacing: 0.5px;"
        )
        hint_layout.addWidget(brand_label)
        hint_layout.addStretch()

        skip_label = QLabel("Click anywhere or press Esc / Space to skip", self.hint_bar)
        skip_label.setStyleSheet(
            "color: rgba(255, 255, 255, 0.45); font-size: 12px; font-weight: 500;"
        )
        hint_layout.addWidget(skip_label)
        layout.addWidget(self.hint_bar)

    def _setup_media_player(self) -> None:
        """Initialize QMediaPlayer and muted QAudioOutput."""
        # 100% Guaranteed Muted Audio
        self.audio_output = QAudioOutput(self)
        self.audio_output.setMuted(True)
        self.audio_output.setVolume(0.0)

        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)

        # Wire playback lifecycle events
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.errorOccurred.connect(self._on_player_error)
        self.player.durationChanged.connect(self._on_duration_changed)

    def _center_on_screen(self) -> None:
        """Center the splash window on the primary active display."""
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + (geo.height() - self.height()) // 2
            self.move(x, y)

    def play(self) -> None:
        """Show the splash screen and start video playback."""
        if not self.video_path.is_file():
            LOGGER.warning("Splash video does not exist: %s", self.video_path)
            self.finish()
            return

        if self.fullscreen:
            self.showFullScreen()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

        # Hard safety watchdog timer
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._on_watchdog_timeout)
        self._watchdog.start(int(self.max_timeout_sec * 1000))

        try:
            self.player.setSource(QUrl.fromLocalFile(str(self.video_path)))
            self._has_started = True
            self.player.play()
        except Exception as exc:
            LOGGER.error("Failed to start splash video playback: %s", exc)
            self.finish()

    def _on_duration_changed(self, duration_ms: int) -> None:
        """Adjust watchdog timer based on actual video duration once loaded."""
        if duration_ms > 0 and hasattr(self, "_watchdog"):
            # Set watchdog to video duration + 600ms buffer
            self._watchdog.stop()
            self._watchdog.start(duration_ms + 600)

    def _on_media_status_changed(self, status: QMediaPlayer.MediaStatus) -> None:
        """Handle media status changes (e.g. EndOfMedia)."""
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            LOGGER.debug("Splash video reached EndOfMedia")
            self.finish()

    def _on_playback_state_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        """Handle playback state changes (e.g. StoppedState)."""
        if state == QMediaPlayer.PlaybackState.StoppedState and self._has_started:
            LOGGER.debug("Splash video reached StoppedState")
            self.finish()

    def _on_player_error(
        self, error: QMediaPlayer.Error, error_string: str
    ) -> None:
        """Gracefully handle any media decoding or device errors."""
        LOGGER.warning("Splash video player error: %s (%s)", error_string, error)
        self.finish()

    def _on_watchdog_timeout(self) -> None:
        """Safety timeout fired to ensure the app never hangs on the splash screen."""
        LOGGER.debug("Splash video watchdog timer expired")
        self.finish()

    def mousePressEvent(self, event: Optional[QMouseEvent]) -> None:
        """Skip video on mouse click."""
        self.finish()

    def keyPressEvent(self, event: Optional[QKeyEvent]) -> None:
        """Skip video on Space, Esc, Return, or Enter."""
        if event and event.key() in (
            Qt.Key.Key_Escape,
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self.finish()
        else:
            super().keyPressEvent(event)

    def finish(self, immediate: bool = False) -> None:
        """Smoothly finish video playback, fade out, and reveal main window."""
        if self._is_finishing:
            return
        self._is_finishing = True

        if hasattr(self, "_watchdog"):
            self._watchdog.stop()

        try:
            self.player.stop()
        except Exception:
            pass

        def _complete_transition() -> None:
            self.close()
            if self.on_finished:
                callback = self.on_finished
                self.on_finished = None
                callback()

        # If window is not visible or in test mode, finish synchronously
        if immediate or not self.isVisible() or self.windowOpacity() <= 0:
            _complete_transition()
            return

        # Smooth fade-out animation
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(220)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(_complete_transition)
        self._fade_anim = anim
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
