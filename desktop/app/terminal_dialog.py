"""Small asynchronous local command console for the desktop application."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QProcess, Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.theme.dark_theme import DarkTheme


class TerminalDialog(QDialog):
    """Run local commands in a functional terminal-like interface.

    This provides a command console with multiple shell support, command history,
    and working directory management. Commands are executed through QProcess
    to avoid freezing the Qt event loop.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Terminal · DataMentor AI")
        self.setModal(False)
        self.resize(900, 600)
        self.setObjectName("terminalDialog")
        self._process: Optional[QProcess] = None
        self._history: list[str] = []
        self._history_index: int = -1
        self._working_directory = Path.cwd()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(9)

        header = QHBoxLayout()
        title = QLabel("Terminal")
        title.setObjectName("panelTitle")
        header.addWidget(title)
        header.addStretch()
        
        # Working directory display
        self.wd_label = QLabel(str(self._working_directory))
        self.wd_label.setObjectName("hintLabel")
        self.wd_label.setStyleSheet(f"""
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 11px;
            color: {DarkTheme.TEXT_MUTED};
            background: {DarkTheme.CARD};
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 4px;
            padding: 2px 8px;
        """)
        header.addWidget(self.wd_label)
        
        # Shell selector
        self.shell_selector = QComboBox()
        self.shell_selector.setObjectName("terminalShell")
        self.shell_selector.addItem("PowerShell", "powershell")
        self.shell_selector.addItem("Command Prompt", "cmd")
        self.shell_selector.addItem("Python", "python")
        self.shell_selector.addItem("Bash", "bash")
        self.shell_selector.currentIndexChanged.connect(self._on_shell_changed)
        header.addWidget(QLabel("Shell"))
        header.addWidget(self.shell_selector)
        layout.addLayout(header)

        self.output = QPlainTextEdit()
        self.output.setObjectName("terminalOutput")
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Command output will appear here…")
        self.output.setStyleSheet(f"""
            background: #07080a;
            color: {DarkTheme.TEXT};
            font-family: 'Cascadia Code', 'Consolas', 'JetBrains Mono', monospace;
            font-size: 13px;
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 8px;
            padding: 10px;
        """)
        layout.addWidget(self.output, 1)

        command_row = QHBoxLayout()
        self.command_input = QLineEdit()
        self.command_input.setObjectName("terminalCommand")
        self.command_input.setPlaceholderText("Enter command...")
        self.command_input.setStyleSheet(f"""
            background: {DarkTheme.INPUT};
            color: {DarkTheme.TEXT};
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 13px;
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 6px;
            padding: 8px 12px;
        """)
        self.command_input.returnPressed.connect(self.run_command)
        # Command history navigation
        self.command_input.installEventFilter(self)
        command_row.addWidget(self.command_input, 1)
        self.run_button = QPushButton("Run")
        self.run_button.setObjectName("primaryButton")
        self.run_button.clicked.connect(self.run_command)
        command_row.addWidget(self.run_button)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_command)
        command_row.addWidget(self.stop_button)
        layout.addLayout(command_row)

        bottom = QHBoxLayout()
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("hintLabel")
        bottom.addWidget(self.status_label)
        bottom.addStretch()
        
        # Open in file explorer button
        open_folder_button = QPushButton("Open Folder")
        open_folder_button.setObjectName("ghostButton")
        open_folder_button.clicked.connect(self._open_in_explorer)
        bottom.addWidget(open_folder_button)
        
        clear_button = QPushButton("Clear")
        clear_button.setObjectName("ghostButton")
        clear_button.clicked.connect(self.clear_output)
        bottom.addWidget(clear_button)
        layout.addLayout(bottom)
    
    def _open_in_explorer(self) -> None:
        """Open current working directory in file explorer."""
        try:
            if os.name == "nt":  # Windows
                os.startfile(str(self._working_directory))
            elif os.name == "posix":  # macOS/Linux
                subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(self._working_directory)])
            self.status_label.setText(f"Opened {self._working_directory}")
        except Exception as e:
            self._append_output(f"Error opening folder: {e}\n")
        
        # Welcome message
        self._append_output(f"DataMentor AI Terminal\n")
        self._append_output(f"Working directory: {self._working_directory}\n")
        self._append_output(f"Shell: {self.shell_selector.currentText()}\n")
        self._append_output("-" * 60 + "\n\n")
    
    def eventFilter(self, obj, event):
        """Handle keyboard events for command history navigation."""
        if obj == self.command_input:
            if event.type() == event.Type.KeyPress:
                if event.key() == Qt.Key.Key_Up:
                    self._navigate_history(-1)
                    return True
                elif event.key() == Qt.Key.Key_Down:
                    self._navigate_history(1)
                    return True
        return super().eventFilter(obj, event)
    
    def _navigate_history(self, direction: int) -> None:
        """Navigate command history with arrow keys."""
        if not self._history:
            return
        
        if direction == -1:  # Up arrow
            if self._history_index < len(self._history) - 1:
                self._history_index += 1
                self.command_input.setText(self._history[-self._history_index - 1])
        else:  # Down arrow
            if self._history_index > -1:
                self._history_index -= 1
                if self._history_index == -1:
                    self.command_input.clear()
                else:
                    self.command_input.setText(self._history[-self._history_index - 1])
    
    def _on_shell_changed(self, index: int) -> None:
        """Handle shell selector change."""
        shell_name = self.shell_selector.currentText()
        self._append_output(f"\n--- Switched to {shell_name} ---\n")
        self.status_label.setText(f"Shell: {shell_name}")
    
    def _update_working_directory(self) -> None:
        """Update the working directory display."""
        self.wd_label.setText(str(self._working_directory))

    def _append_output(self, text: str) -> None:
        self.output.moveCursor(QTextCursor.MoveOperation.End)
        self.output.insertPlainText(text)
        self.output.moveCursor(QTextCursor.MoveOperation.End)

    def clear_output(self) -> None:
        self.output.clear()
        self.status_label.setText("Console cleared")

    def stop_command(self) -> None:
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()
            self._process.waitForFinished(1000)
        self._set_running(False)
        self.status_label.setText("Stopped")

    def _set_running(self, running: bool) -> None:
        self.run_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.command_input.setEnabled(not running)

    def run_command(self) -> None:
        command = self.command_input.text().strip()
        if not command or (self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning):
            return
        
        # Handle cd command specially
        if command.lower().startswith("cd "):
            self._handle_cd_command(command)
            return
        
        # Handle clear command
        if command.lower() in ("clear", "cls"):
            self.clear_output()
            self.command_input.clear()
            return
        
        self._history.append(command)
        self._history_index = -1
        self._append_output(f"\n{self._prompt()}{command}\n")
        self.command_input.clear()
        
        process = QProcess(self)
        process.setWorkingDirectory(str(self._working_directory))
        process.setProgram(self._program())
        process.setArguments(self._arguments(command))
        process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        process.readyReadStandardOutput.connect(
            lambda: self._append_output(bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace"))
        )
        process.readyReadStandardError.connect(
            lambda: self._append_output(bytes(process.readAllStandardError()).decode("utf-8", errors="replace"))
        )
        process.finished.connect(
            lambda code, status: self._command_finished(code, status, process)
        )
        process.errorOccurred.connect(
            lambda error: self._command_error(error, process)
        )
        self._process = process
        self._set_running(True)
        self.status_label.setText(f"Running…")
        process.start()
        if not process.waitForStarted(1500):
            self._command_error(QProcess.ProcessError.FailedToStart, process)
    
    def _handle_cd_command(self, command: str) -> None:
        """Handle cd command to change working directory."""
        parts = command.split(maxsplit=1)
        if len(parts) < 2:
            self._append_output(f"\n{self._prompt()}{command}\n")
            self._append_output("Usage: cd <directory>\n")
            self.command_input.clear()
            return
        
        path = parts[1].strip()
        if path == "~":
            new_wd = Path.home()
        elif path == "..":
            new_wd = self._working_directory.parent
        else:
            new_wd = self._working_directory / path
        
        try:
            if new_wd.exists() and new_wd.is_dir():
                self._working_directory = new_wd.resolve()
                self._update_working_directory()
                self._append_output(f"\n{self._prompt()}{command}\n")
                self._append_output(f"Changed to: {self._working_directory}\n")
            else:
                self._append_output(f"\n{self._prompt()}{command}\n")
                self._append_output(f"Error: Directory not found: {path}\n")
        except Exception as e:
            self._append_output(f"\n{self._prompt()}{command}\n")
            self._append_output(f"Error: {e}\n")
        
        self.command_input.clear()
    
    def _prompt(self) -> str:
        """Generate command prompt."""
        shell = self.shell_selector.currentData()
        if shell == "powershell":
            return f"PS {self._working_directory}> "
        elif shell == "cmd":
            return f"{self._working_directory}> "
        elif shell == "python":
            return ">>> "
        else:
            return f"{self._working_directory}$ "

    def _program(self) -> str:
        kind = self.shell_selector.currentData()
        if kind == "python":
            return sys.executable
        if kind == "powershell":
            return "powershell.exe" if os.name == "nt" else "pwsh"
        if kind == "cmd":
            return "cmd.exe" if os.name == "nt" else "sh"
        return "bash"

    def _arguments(self, command: str) -> list[str]:
        kind = self.shell_selector.currentData()
        if kind == "python":
            return ["-u", "-c", command]
        if kind == "powershell":
            return ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command]
        if kind == "cmd":
            return ["/C", command]
        if kind == "bash":
            return ["-lc", command]
        return ["-lc", command]

    def _command_finished(self, exit_code: int, exit_status: QProcess.ExitStatus, process: QProcess) -> None:
        self._set_running(False)
        suffix = "" if exit_code == 0 else f" (exit code {exit_code})"
        self.status_label.setText(f"Finished{suffix}")
        if self._process is process:
            self._process = None
            process.deleteLater()

    def closeEvent(self, event: object) -> None:  # noqa: N802 - Qt API
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()
            self._process.waitForFinished(1000)
        super().closeEvent(event)  # type: ignore[arg-type]

    def _command_error(self, error: QProcess.ProcessError, process: QProcess) -> None:
        self._set_running(False)
        self.status_label.setText(f"Could not run command: {error.name}")
        if self._process is process:
            self._process = None
            process.deleteLater()


__all__ = ["TerminalDialog"]
