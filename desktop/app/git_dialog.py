"""Read-only local Git status panel for the desktop workspace."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.theme.dark_theme import DarkTheme


class GitStatusDialog(QDialog):
    """Inspect the current repository without changing history."""

    def __init__(self, repo_path: str | Path, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.repo_path = Path(repo_path)
        self.setWindowTitle("Repository Status · DataMentor AI")
        self.setModal(False)
        self.resize(780, 540)
        self.setObjectName("gitDialog")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel(f"Git · {self.repo_path.name or self.repo_path}")
        title.setObjectName("panelTitle")
        header.addWidget(title)

        self.branch_pill = QLabel("Detached HEAD")
        self.branch_pill.setStyleSheet(f"""
            background: rgba(78, 107, 245, 0.12);
            color: #738aff;
            border: 1px solid rgba(78, 107, 245, 0.28);
            border-radius: 10px;
            padding: 2px 8px;
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.6px;
        """)
        header.addWidget(self.branch_pill)

        header.addStretch()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        header.addWidget(refresh)
        layout.addLayout(header)

        self.output = QPlainTextEdit()
        self.output.setObjectName("gitOutput")
        self.output.setReadOnly(True)
        self.output.setStyleSheet(f"""
            background: #07080a;
            color: {DarkTheme.TEXT};
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 13px;
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 8px;
            padding: 10px;
        """)
        layout.addWidget(self.output, 1)

        self.status = QLabel("Read-only view · destructive Git actions are intentionally disabled")
        self.status.setObjectName("hintLabel")
        layout.addWidget(self.status)
        self.refresh()

    def _run(self, *args: str) -> str:
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"git unavailable: {exc}"
        if result.returncode != 0:
            return result.stderr.strip() or f"git exited with {result.returncode}"
        return result.stdout.strip()

    def refresh(self) -> None:
        branch = self._run("branch", "--show-current") or "(detached)"
        if hasattr(self, "branch_pill"):
            self.branch_pill.setText(branch)
        status_text = self._run("status", "--short") or "Working tree clean"
        log_text = self._run("log", "-5", "--pretty=format:%h  %an  %s") or "No commits"
        self.output.setPlainText(
            f"Branch: {branch}\n\nWorking tree:\n{status_text}\n\nRecent commits:\n{log_text}"
        )
        self.status.setText("Read-only view · destructive Git actions are intentionally disabled")


__all__ = ["GitStatusDialog"]
