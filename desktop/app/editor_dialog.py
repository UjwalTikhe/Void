"""Lightweight native code editor for analysis scripts and queries."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.theme.dark_theme import DarkTheme


class PythonHighlighter(QSyntaxHighlighter):
    """Small dependency-free Python highlighter for the editor surface."""

    def __init__(self, document: object) -> None:
        super().__init__(document)  # type: ignore[arg-type]
        self._rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#818cf8"))
        self._rules.append((QRegularExpression(r"\b(def|class|return|if|elif|else|for|while|import|from|as|with|try|except|finally|raise|lambda|None|True|False|and|or|not|in|is|async|await|yield|pass|break|continue)\b"), keyword_format))
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#34d399"))
        self._rules.extend([
            (QRegularExpression(r'"[^"\\]*(?:\\.[^"\\]*)*"'), string_format),
            (QRegularExpression(r"'[^'\\]*(?:\\.[^'\\]*)*'"), string_format),
        ])
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#fbbf24"))
        self._rules.append((QRegularExpression(r"\b\d+(?:\.\d+)?\b"), number_format))
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#64748b"))
        self._rules.append((QRegularExpression(r"#.*"), comment_format))

    def highlightBlock(self, text: str) -> None:  # noqa: N802 - Qt API
        for pattern, fmt in self._rules:
            iterator = pattern.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)


class CodeEditorDialog(QDialog):
    """Open, edit, and save a single local source file."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Code Editor · DataMentor AI")
        self.setModal(False)
        self.resize(900, 620)
        self.setObjectName("editorDialog")
        self._path: Optional[Path] = None
        self._highlighter: Optional[PythonHighlighter] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)
        toolbar = QHBoxLayout()
        open_button = QPushButton("Open")
        open_button.clicked.connect(self.open_file)
        toolbar.addWidget(open_button)
        save_button = QPushButton("Save")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self.save_file)
        toolbar.addWidget(save_button)
        save_as_button = QPushButton("Save as")
        save_as_button.clicked.connect(self.save_file_as)
        toolbar.addWidget(save_as_button)
        toolbar.addStretch()
        self.path_label = QLabel("New file")
        self.path_label.setObjectName("hintLabel")
        self.path_label.setStyleSheet(f"""
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 11px;
            color: {DarkTheme.TEXT_MUTED};
            background: {DarkTheme.CARD};
            border: 1px solid {DarkTheme.BORDER};
            border-radius: 4px;
            padding: 2px 8px;
        """)
        toolbar.addWidget(self.path_label)
        layout.addLayout(toolbar)

        self.editor = QPlainTextEdit()
        self.editor.setObjectName("codeEditor")
        font = QFont("Cascadia Code")
        if not font.exactMatch():
            font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPixelSize(14)
        self.editor.setFont(font)
        self.editor.setPlaceholderText("# Write a small analysis script or query here…")
        self.editor.setStyleSheet(f"""
            QPlainTextEdit#codeEditor {{
                background-color: #07080a;
                color: {DarkTheme.TEXT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 8px;
                padding: 12px;
                line-height: 1.5;
            }}
        """)
        self._highlighter = PythonHighlighter(self.editor.document())
        layout.addWidget(self.editor, 1)
        self.status_label = QLabel("Unsaved new file")
        self.status_label.setObjectName("hintLabel")
        layout.addWidget(self.status_label)

    def open_file(self, path: str | Path | None = None) -> None:
        selected = path
        if selected is None:
            selected, _ = QFileDialog.getOpenFileName(
                self,
                "Open code file",
                str(Path.home()),
                "Code and data files (*.py *.sql *.json *.yaml *.yml *.md *.txt);;All files (*)",
            )
        if not selected:
            return
        file_path = Path(selected)
        try:
            self.editor.setPlainText(file_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            QMessageBox.warning(self, "Could not open file", str(exc))
            return
        self._path = file_path
        self.path_label.setText(str(file_path))
        self.status_label.setText("Opened")
        self.setWindowTitle(f"{file_path.name} · Code Editor · DataMentor AI")

    def save_file(self) -> None:
        if self._path is None:
            self.save_file_as()
            return
        self._write(self._path)

    def save_file_as(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Save code file",
            str(Path.home() / "analysis.py"),
            "Python (*.py);;SQL (*.sql);;JSON (*.json);;Markdown (*.md);;All files (*)",
        )
        if selected:
            self._path = Path(selected)
            self._write(self._path)

    def _write(self, path: Path) -> None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Could not save file", str(exc))
            return
        self.path_label.setText(str(path))
        self.status_label.setText(f"Saved {path.name}")
        self.setWindowTitle(f"{path.name} · Code Editor · DataMentor AI")


__all__ = ["CodeEditorDialog", "PythonHighlighter"]
