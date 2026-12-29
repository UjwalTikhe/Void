#!/usr/bin/env python3
"""Launch the native DataMentor AI desktop client.

Run from the repository root with::

    python desktop/main.py

The client is a PyQt6 application and does not open a browser or require the
React/Vite application to be running.
"""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

# Make imports work both as ``python desktop/main.py`` and from a packaged
# executable.  ``desktop`` is the application root, while the repository root
# is retained for optional future backend bridges.
DESKTOP_ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = DESKTOP_ROOT.parent
for path in (str(DESKTOP_ROOT), str(REPOSITORY_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

LOGGER = logging.getLogger("datamentor.desktop")
APP_VERSION = "0.2.0"


def _start_ollama_if_needed() -> None:
    """Start Ollama in background if it's not already running."""
    try:
        import urllib.request
        import urllib.error
        
        # Check if Ollama is already running
        try:
            urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2.0)
            LOGGER.info("Ollama is already running")
            return
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            # Ollama not running, start it
            LOGGER.info("Starting Ollama in background...")
            try:
                # Use DEVNULL if available (Python 3.3+), otherwise use open()
                try:
                    devnull = subprocess.DEVNULL
                except AttributeError:
                    devnull = open(os.devnull, 'w')
                
                # Start Ollama in background (detached process)
                if os.name == 'nt':
                    # Windows: use CREATE_NEW_PROCESS_GROUP to detach
                    subprocess.Popen(
                        ["ollama", "serve"],
                        stdout=devnull,
                        stderr=devnull,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                    )
                else:
                    # Unix/Mac: use start_new_session to detach
                    subprocess.Popen(
                        ["ollama", "serve"],
                        stdout=devnull,
                        stderr=devnull,
                        start_new_session=True
                    )
                LOGGER.info("Ollama started successfully")
            except FileNotFoundError:
                LOGGER.warning("Ollama not found in PATH. AI features may not work.")
            except Exception as exc:
                LOGGER.warning(f"Failed to start Ollama: {exc}")
    except Exception as exc:
        LOGGER.warning(f"Error checking Ollama status: {exc}")


def _configure_logging() -> None:
    level = logging.DEBUG if os.getenv("DATAMENTOR_DEBUG") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DataMentor AI native desktop client")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Create and render the window once, then exit (useful for CI).",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print the desktop version and exit.",
    )
    parser.add_argument(
        "--no-splash",
        action="store_true",
        help="Skip the startup intro video splash screen.",
    )
    parser.add_argument(
        "--splash-video",
        type=str,
        default=None,
        help="Path to an MP4/video file to play on startup as a loading screen.",
    )
    parser.add_argument(
        "--fullscreen",
        action="store_true",
        default=None,
        help="Open application in full screen mode (default).",
    )
    parser.add_argument(
        "--maximized",
        action="store_true",
        help="Open application in maximized window mode instead of full screen.",
    )
    parser.add_argument(
        "--windowed",
        action="store_true",
        help="Open application in normal windowed mode.",
    )
    return parser.parse_args(argv)


def _verify_render(window: object) -> None:
    """Reject a null/blank render in smoke mode."""
    pixmap = window.grab()  # type: ignore[attr-defined]
    image = pixmap.toImage()
    if image.isNull() or image.width() < 200 or image.height() < 150:
        raise RuntimeError("Qt produced an empty window surface")
    # A genuinely black surface has one color.  The themed shell contains
    # borders/cards, so a small sample should contain multiple pixel values.
    colors = {
        image.pixel(x, y)
        for x in range(0, max(1, image.width()), max(1, image.width() // 12))
        for y in range(0, max(1, image.height()), max(1, image.height() // 12))
    }
    if len(colors) < 2:
        raise RuntimeError("Qt produced a uniformly black window surface")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _configure_logging()
    
    # Start Ollama if not already running
    _start_ollama_if_needed()

    # Do this before importing Qt so --version remains useful on a machine
    # that has not installed the optional GUI dependency yet.
    if args.version:
        try:
            from app.config import DesktopConfig

            print(f"DataMentor AI {DesktopConfig().app_version}")
        except Exception:
            print(f"DataMentor AI {APP_VERSION}")
        return 0

    try:
        from PyQt6.QtCore import QTimer, Qt
        from PyQt6.QtWidgets import QApplication, QMessageBox
    except ImportError:  # pragma: no cover - depends on installation
        print(
            "PyQt6 is required to run DataMentor AI Desktop.\n"
            "Install dependencies with: python -m pip install -e desktop",
            file=sys.stderr,
        )
        return 1

    # This must happen before QApplication is constructed on Qt 6.
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    try:
        app = QApplication(sys.argv[:1])
    except Exception as exc:
        print(f"Could not initialize the Qt desktop runtime: {exc}", file=sys.stderr)
        print(
            "If this is a headless shell, set QT_QPA_PLATFORM=offscreen and "
            "run with --smoke-test.",
            file=sys.stderr,
        )
        return 1

    # Import application modules only after argument parsing.  This keeps the
    # version command independent from PyQt and makes startup failures clear.
    try:
        from app.config import DesktopConfig
        from app.main_window import MainWindow
        from app.theme.dark_theme import DarkTheme
        from app.theme.fonts import install_ui_font
        from app.theme.icons import make_logo_icon
        from app.theme.theme_manager import apply_theme
    except Exception as exc:
        print(f"Could not load the DataMentor desktop modules: {exc}", file=sys.stderr)
        traceback.print_exc()
        return 1

    app.setApplicationName("DataMentor AI")
    app.setApplicationDisplayName("DataMentor AI")
    app.setOrganizationName("DataMentor")
    app.setApplicationVersion(APP_VERSION)
    install_ui_font(app)
    apply_theme(app, "system")
    app.setWindowIcon(make_logo_icon(256))

    temp_workspace: tempfile.TemporaryDirectory[str] | None = None
    previous_data_directory: str | None = None
    data_directory_overridden = False
    try:
        if args.smoke_test:
            # Never read or modify a developer's real workspace during CI.
            temp_workspace = tempfile.TemporaryDirectory(prefix="datamentor-smoke-")
            data_directory_overridden = True
            previous_data_directory = os.environ.get("DATA_DIRECTORY")
            os.environ["DATA_DIRECTORY"] = temp_workspace.name
        config = DesktopConfig()
        if args.splash_video:
            config.splash_video_path = args.splash_video
        if args.no_splash or args.smoke_test:
            config.enable_splash = False

        if args.smoke_test and temp_workspace is not None:
            config.smoke_test = True
            config.data_directory = Path(temp_workspace.name)
            config.data_directory.mkdir(parents=True, exist_ok=True)
            config.upload_path.mkdir(parents=True, exist_ok=True)

        window = MainWindow(config)

        if args.smoke_test:
            window.show()
            # Exercise a real event-loop cycle, then inspect the rendered
            # surface before reporting success.
            QTimer.singleShot(200, app.quit)
            app.exec()
            app.processEvents()
            _verify_render(window)
            window.close()
            app.processEvents()
            print("desktop smoke test: OK")
            return 0

        # Determine window presentation mode (default full screen)
        if args.windowed:
            config.start_fullscreen = False
            start_mode = "windowed"
        elif args.maximized:
            config.start_fullscreen = False
            start_mode = "maximized"
        else:
            config.start_fullscreen = True
            start_mode = "fullscreen"

        def _reveal_main_window() -> None:
            """Main window is already visible - just bring to front."""
            window.raise_()
            window.activateWindow()

        def _start_main_window_after_delay() -> None:
            """Start main window after 3 second delay."""
            # Show main window in background (fully visible)
            # The splash screen will be on top, so main window is visible behind it
            if start_mode == "fullscreen":
                window.showFullScreen()
            elif start_mode == "maximized":
                window.showMaximized()
            else:
                window.show()
            
            # Force window to render and process all events to ensure full initialization
            app.processEvents()
            
            # Small delay to ensure all widgets are fully rendered
            QTimer.singleShot(50, lambda: None)
            app.processEvents()
            LOGGER.info("Main window started in background after 3 second delay")

        # Startup video loading screen support
        splash_video = None
        if config.enable_splash and not args.smoke_test:
            try:
                from app.video_splash import VideoSplashScreen, find_splash_video

                splash_video = find_splash_video(config)
            except Exception as exc:
                LOGGER.warning("Could not initialize startup video splash loader: %s", exc)

        if splash_video is not None:
            # Start splash video immediately
            splash = VideoSplashScreen(
                video_path=splash_video,
                on_finished=_reveal_main_window,
                fullscreen=True,
            )
            app._startup_splash = splash  # type: ignore[attr-defined]
            splash.play()
            
            # Start main window after 3 second delay
            QTimer.singleShot(3000, _start_main_window_after_delay)
        else:
            # No splash - show main window normally
            if start_mode == "fullscreen":
                window.showFullScreen()
            elif start_mode == "maximized":
                window.showMaximized()
            else:
                window.show()
            window.raise_()
            window.activateWindow()

        return app.exec()
    except Exception as exc:  # show a useful error instead of a silent window
        LOGGER.exception("Desktop application failed to start")
        traceback.print_exc()
        # An offscreen/automated run must never block on a modal error dialog.
        if os.getenv("QT_QPA_PLATFORM", "").lower() != "offscreen" and not args.smoke_test:
            try:
                QMessageBox.critical(
                    None,
                    "DataMentor AI could not start",
                    "The desktop window could not be created.\n\n"
                    f"{exc}\n\n"
                    "A log was written to the console. Try running with --smoke-test "
                    "to verify the Qt environment.",
                )
            except Exception:
                pass
        return 1
    finally:
        if data_directory_overridden:
            if previous_data_directory is None:
                os.environ.pop("DATA_DIRECTORY", None)
            else:
                os.environ["DATA_DIRECTORY"] = previous_data_directory
        if temp_workspace is not None:
            temp_workspace.cleanup()


# Backwards-compatible alias for small diagnostic scripts.
def _install_ui_font(app: object) -> object:
    from app.theme.fonts import install_ui_font

    return install_ui_font(app)  # type: ignore[arg-type]


if __name__ == "__main__":
    raise SystemExit(main())
