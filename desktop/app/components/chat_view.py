"""Message-list view for the assistant panel.

Replaces the old single QTextBrowser transcript with real widget bubbles:
avatars, sender headers, timestamps, selectable body text, source chips and
a typing indicator, plus an empty state with suggested questions.
"""

from __future__ import annotations

import math
from datetime import datetime

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor, QTextDocument
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.theme.dark_theme import DarkTheme
from app.theme.icons import make_logo_pixmap

SUGGESTED_INQUIRIES = (
    "What should I check before modeling?",
    "I don't know where to start, guide me!",
    "Which ML model fits best and why?",
    "What are the hidden traps and exceptions?",
)

MAX_CHART_ROWS = 12
BUBBLE_WIDTH = 520
BUBBLE_MARGIN = 14
MAX_BODY_WIDTH = BUBBLE_WIDTH - 2 * BUBBLE_MARGIN


def _unwrapped_width(text: str, font: QFont) -> float:
    """How wide the answer wants to be, before the bubble's cap is applied.

    A laid-out document only reports the width it was given, so the natural width
    has to be measured on a copy that no width has been imposed on.
    """
    measure = QTextDocument()
    measure.setDefaultFont(font)
    measure.setMarkdown(text)
    return measure.idealWidth()


def _format_value(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        number = float(value)
        return f"{number:,.0f}" if number.is_integer() else f"{number:,.2f}"
    return str(value)


def _chart_summary(spec: dict) -> str:
    """Names the measure and the grouping, so the numbers below are readable."""
    x_name = (spec.get("x") or {}).get("name", "")
    y_name = (spec.get("y") or {}).get("name", "")
    aggregate = str(spec.get("aggregate", "count"))
    if not y_name or aggregate == "none":
        return f"Rows by {x_name}" if x_name else ""
    return f"{aggregate} of {y_name} by {x_name}"


class MarkdownBody(QTextBrowser):
    """The assistant's answer, rendered as markdown inside the bubble's width.

    Qt marks a fenced code block unbreakable, so one long query would push the
    bubble past the chat column and hide the rest of the line. Clearing that flag
    wraps the query without changing a character of it.
    """

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setOpenLinks(False)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(0)
        font = self.font()
        font.setPixelSize(13)
        self.setFont(font)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self._fit_height)
        self._natural_width = 0
        self.set_markdown(text)

    def set_markdown(self, text: str, *, measure_width: bool = True) -> None:
        self.setMarkdown(text)
        block = self.document().firstBlock()
        while block.isValid():
            layout = block.blockFormat()
            if layout.nonBreakableLines():
                layout.setNonBreakableLines(False)
                QTextCursor(block).setBlockFormat(layout)
            block = block.next()
        if measure_width:
            self._natural_width = math.ceil(_unwrapped_width(text, self.document().defaultFont()))
        elif self._natural_width < MAX_BODY_WIDTH:
            self._natural_width = MAX_BODY_WIDTH
        self._fit_height()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt naming
        """Wide enough for the answer, never wider than the bubble allows."""
        return QSize(min(self._natural_width, MAX_BODY_WIDTH), self.height())

    def _fit_height(self, _size: object = None) -> None:
        self.setFixedHeight(math.ceil(self.document().size().height()) + 2)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._fit_height()


class ChatBubble(QFrame):
    """A single message bubble with sender header, body and source chips."""

    export_requested = pyqtSignal(dict)

    def __init__(self, role: str, text: str, sources: list[str] | None = None,
                 grounded: bool = False, attachment: dict | None = None,
                 chart: dict | None = None, grounded_label: str = "Project data used",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.role = role
        self.text = text
        is_user = role == "user"

        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        self.setMaximumWidth(BUBBLE_WIDTH)
        if is_user:
            self.setStyleSheet(f"""
                ChatBubble {{
                    background: rgba(78, 107, 245, 0.10);
                    border: 1px solid rgba(78, 107, 245, 0.28);
                    border-radius: 14px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                ChatBubble {{
                    background: {DarkTheme.CARD};
                    border: 1px solid {DarkTheme.BORDER};
                    border-left: 3px solid {DarkTheme.ACCENT};
                    border-radius: 14px;
                }}
            """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(BUBBLE_MARGIN, 12, BUBBLE_MARGIN, 12)
        outer.setSpacing(8)
        self._outer = outer
        self._status: QLabel | None = None

        header = QHBoxLayout()
        header.setSpacing(8)

        avatar = QLabel()
        avatar.setFixedSize(24, 24)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if is_user:
            avatar.setText("You")
            avatar.setStyleSheet("""
                QLabel {
                    background: rgba(78, 107, 245, 0.35);
                    border: 1px solid rgba(78, 107, 245, 0.5);
                    border-radius: 12px;
                    color: #ffffff; font-size: 9px; font-weight: 700;
                }
            """)
        else:
            avatar.setStyleSheet("QLabel { background: transparent; border: none; }")
            avatar.setPixmap(make_logo_pixmap(24))
        header.addWidget(avatar)

        name = QLabel("You" if is_user else "DataMentor AI")
        name.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_MUTED if is_user else DarkTheme.ACCENT};
                font-size: 10px; font-weight: 750;
                text-transform: uppercase; letter-spacing: 0.8px;
            }}
        """)
        header.addWidget(name)

        stamp = QLabel(datetime.now().strftime("%H:%M"))
        stamp.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_DIM}; font-size: 10px;
            }}
        """)
        header.addWidget(stamp)
        header.addStretch(1)

        if grounded:
            pill = QLabel(grounded_label)
            pill.setStyleSheet(f"""
                QLabel {{
                    background: rgba(16, 185, 129, 0.12);
                    border: 1px solid rgba(16, 185, 129, 0.35);
                    border-radius: 4px; padding: 2px 6px;
                    color: {DarkTheme.SUCCESS}; font-size: 9px; font-weight: 700;
                }}
            """)
            header.addWidget(pill)

        outer.addLayout(header)

        if is_user:
            body: QWidget = QLabel(text)
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setWordWrap(True)
            body.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
                | Qt.TextInteractionFlag.TextSelectableByKeyboard
            )
            body.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT}; font-size: 13px; line-height: 1.55;
                }}
            """)
        else:
            # Markdown, so a query arrives as a query and not as raw asterisks.
            # Qt's parser drops raw HTML, so model output cannot inject markup
            # or load a remote image.
            body = MarkdownBody(text)
            body.setStyleSheet(f"""
                QTextBrowser {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT};
                }}
            """)
        outer.addWidget(body)
        self._body = body

        if chart:
            outer.addWidget(self._build_chart_values(chart))

        if attachment:
            outer.addWidget(self._build_download(attachment))

        if sources:
            chips = QHBoxLayout()
            chips.setSpacing(6)
            label = QLabel("Sources")
            label.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT_DIM}; font-size: 10px; font-weight: 700;
                    text-transform: uppercase; letter-spacing: 0.6px;
                }}
            """)
            chips.addWidget(label)
            for source in sources[:4]:
                chip = QLabel(source)
                chip.setToolTip(source)
                chip.setStyleSheet(f"""
                    QLabel {{
                        background: rgba(255, 255, 255, 0.04);
                        border: 1px solid {DarkTheme.BORDER};
                        border-radius: 10px; padding: 2px 8px;
                        color: {DarkTheme.INFO}; font-size: 10px; font-weight: 600;
                    }}
                """)
                chips.addWidget(chip)
            chips.addStretch(1)
            outer.addLayout(chips)

    def set_text(self, text: str, *, measure_width: bool = True) -> None:
        """Replace the body, for an answer that is still being written."""
        self.text = text
        if isinstance(self._body, MarkdownBody):
            self._body.set_markdown(text, measure_width=measure_width)
        else:
            self._body.setText(text)

    def set_status(self, label: str) -> None:
        """Show what the assistant is doing while the answer is incomplete."""
        if self._status is None:
            self._status = QLabel()
            self._status.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT_DIM}; font-size: 10px;
                }}
            """)
            self._outer.insertWidget(self._outer.indexOf(self._body) + 1, self._status)
        self._status.setText(label)
        self._status.setVisible(bool(label))

    def _build_download(self, attachment: dict) -> QWidget:
        """The file the agent wrote, fetched from the server on demand."""
        box = QWidget()
        box.setStyleSheet("background: transparent; border: none;")
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        rows = attachment.get("row_count", 0)
        fmt = str(attachment.get("format", "csv")).upper()
        button = QPushButton(f"Download {fmt} — {rows:,} rows")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(str(attachment.get("filename", "")))
        button.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 8px; padding: 6px 10px;
                color: {DarkTheme.TEXT}; font-size: 11px; font-weight: 600;
            }}
            QPushButton:hover {{ border: 1px solid {DarkTheme.ACCENT}; }}
        """)
        button.clicked.connect(lambda _=False, a=attachment: self.export_requested.emit(a))
        row.addWidget(button)
        row.addStretch(1)
        return box

    def _build_chart_values(self, chart: dict) -> QWidget:
        """The values behind the chart the agent built, read straight from its result."""
        spec = chart.get("spec") or {}
        points = chart.get("points") or []

        box = QWidget()
        box.setStyleSheet("background: transparent; border: none;")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(4)

        title = QLabel(str(spec.get("title") or "Chart values"))
        title.setWordWrap(True)
        title.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT}; font-size: 12px; font-weight: 650;
            }}
        """)
        layout.addWidget(title)

        summary = _chart_summary(spec)
        if summary:
            caption = QLabel(summary)
            caption.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT_DIM}; font-size: 10px;
                }}
            """)
            layout.addWidget(caption)

        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(3)
        for index, point in enumerate(points[:MAX_CHART_ROWS]):
            name = QLabel(str(point.get("label", point.get("x", ""))))
            name.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT_MUTED}; font-size: 11px;
                }}
            """)
            value = QLabel(_format_value(point.get("y")))
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT}; font-size: 11px; font-weight: 650;
                }}
            """)
            grid.addWidget(name, index, 0)
            grid.addWidget(value, index, 1)
        grid.setColumnStretch(0, 1)
        layout.addLayout(grid)

        shown = min(len(points), MAX_CHART_ROWS)
        remaining = len(points) - shown
        if remaining > 0 or chart.get("truncated"):
            note = (
                f"{remaining} more values not shown."
                if remaining > 0
                else "More rows exist than are shown here."
            )
            more = QLabel(note)
            more.setStyleSheet(f"""
                QLabel {{
                    background: transparent; border: none;
                    color: {DarkTheme.TEXT_DIM}; font-size: 10px;
                }}
            """)
            layout.addWidget(more)
        return box


class TypingBubble(QFrame):
    """Animated 'assistant is thinking' placeholder."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        self.setStyleSheet(f"""
            TypingBubble {{
                background: {DarkTheme.CARD};
                border: 1px solid {DarkTheme.BORDER};
                border-left: 3px solid {DarkTheme.ACCENT};
                border-radius: 14px;
            }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        self._dots = QLabel("DataMentor is thinking")
        self._dots.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_MUTED}; font-size: 12px; font-style: italic;
            }}
        """)
        layout.addWidget(self._dots)
        self._step = 0
        self._timer = QTimer(self)
        self._timer.setInterval(380)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        self._step = (self._step + 1) % 4
        self._dots.setText("DataMentor is thinking" + "." * self._step)

    def stop(self) -> None:
        self._timer.stop()


class ChatView(QScrollArea):
    """Scrollable transcript of chat bubbles with an empty state."""

    suggested_inquiry = pyqtSignal(str)
    export_requested = pyqtSignal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("chatView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(self._shell_stylesheet())
        # The viewport paints its own base under the scroll area's background, so
        # a translucent rule there left the transcript unreadable.
        self.viewport().setStyleSheet("background: transparent; border: none;")

        self._canvas = QWidget()
        self._canvas.setStyleSheet("background: transparent; border: none;")
        self._flow = QVBoxLayout(self._canvas)
        self._flow.setContentsMargins(12, 12, 12, 12)
        self._flow.setSpacing(12)
        self._flow.addStretch(1)
        self.setWidget(self._canvas)

        self._messages: list[tuple[str, str]] = []
        self._typing: TypingBubble | None = None
        self._stream_bubble: ChatBubble | None = None
        self._stream_wrapper: QWidget | None = None
        self._stream_text = ""
        self._suggested_buttons: list[QPushButton] = []
        self._empty = self._build_empty_state()
        self._flow.insertWidget(0, self._empty)

    def _shell_stylesheet(self) -> str:
        return f"""
            QScrollArea {{
                background: {DarkTheme.INPUT};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 12px;
            }}
        """

    def apply_theme(self) -> None:
        """Restyle the chat transcript container and empty state after theme change."""
        self.setStyleSheet(self._shell_stylesheet())
        self._empty_title.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT}; font-size: 19px; font-weight: 600; letter-spacing: -0.4px;
            }}
        """)
        self._empty_subtitle.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_MUTED}; font-size: 12px; line-height: 1.5;
            }}
        """)
        self._empty_hint.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_DIM}; font-size: 10px; font-weight: 700; letter-spacing: 0.8px;
            }}
        """)
        btn_style = f"""
            QPushButton {{
                background: {DarkTheme.CARD};
                border: 1px solid {DarkTheme.BORDER};
                border-radius: 8px; padding: 9px 12px;
                color: {DarkTheme.TEXT}; font-size: 12px; font-weight: 500;
                text-align: left;
            }}
            QPushButton:hover {{
                border: 1px solid {DarkTheme.ACCENT};
                background: {DarkTheme.CARD_HOVER};
            }}
        """
        for button in self._suggested_buttons:
            button.setStyleSheet(btn_style)
        self._empty_footer.setStyleSheet(f"""
            QLabel {{
                background: transparent; border: none;
                color: {DarkTheme.TEXT_DIM}; font-size: 10px; line-height: 1.5;
                padding-top: 12px; border-top: 1px solid {DarkTheme.BORDER};
            }}
        """)

    # ------------------------------------------------------------------
    def _build_empty_state(self) -> QWidget:
        box = QWidget()
        box.setStyleSheet("background: transparent; border: none;")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(10, 22, 10, 18)
        layout.setSpacing(6)

        mark = QLabel()
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet("QLabel { background: transparent; border: none; }")
        mark.setPixmap(make_logo_pixmap(40))
        layout.addWidget(mark)
        layout.addSpacing(10)

        self._empty_title = QLabel("Ask about your dataset")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_title)
        layout.addSpacing(4)

        self._empty_subtitle = QLabel(
            "Connected to the server, this is the same assistant as the web app: it reads your "
            "project data, runs queries and cites its sources. Offline, it answers from the local profile."
        )
        self._empty_subtitle.setWordWrap(True)
        self._empty_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_subtitle)
        layout.addSpacing(16)

        self._empty_hint = QLabel("SUGGESTED QUESTIONS")
        layout.addWidget(self._empty_hint)
        layout.addSpacing(4)

        for text in SUGGESTED_INQUIRIES:
            button = QPushButton(text)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, t=text: self.suggested_inquiry.emit(t))
            self._suggested_buttons.append(button)
            layout.addWidget(button)

        layout.addStretch(1)
        self._empty_footer = QLabel("Answers come from your project data. Web search is used only when it is enabled and online.")
        self._empty_footer.setWordWrap(True)
        self._empty_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._empty_footer)
        self.apply_theme()
        return box

    # ------------------------------------------------------------------
    def add_message(self, role: str, text: str, sources: list[str] | None = None,
                    grounded: bool = False, attachment: dict | None = None,
                    chart: dict | None = None, grounded_label: str = "Project data used") -> None:
        self.end_stream()
        self.set_thinking(False)
        if not self._messages:
            self._empty.hide()
        self._messages.append((role, text))

        bubble = ChatBubble(role, text, sources=sources, grounded=grounded,
                            attachment=attachment, chart=chart, grounded_label=grounded_label)
        bubble.export_requested.connect(self.export_requested)
        self._insert_bubble(bubble, role)

    def _insert_bubble(self, bubble: ChatBubble, role: str) -> QWidget:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if role == "user":
            row.addStretch(1)
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch(1)
        wrapper = QWidget()
        wrapper.setStyleSheet("background: transparent; border: none;")
        wrapper.setLayout(row)
        # insert before the trailing stretch
        self._flow.insertWidget(self._flow.count() - 1, wrapper)
        self.scroll_to_bottom()
        return wrapper

    def begin_stream(self) -> None:
        """Show an assistant bubble that fills in as the answer arrives."""
        self.set_thinking(False)
        if self._stream_bubble is not None:
            return
        self._empty.hide()
        self._stream_text = ""
        self._stream_bubble = ChatBubble("assistant", "")
        self._stream_bubble.set_status("Reading your project")
        self._stream_wrapper = self._insert_bubble(self._stream_bubble, "assistant")

    def set_stream_status(self, label: str) -> None:
        if self._stream_bubble is not None:
            self._stream_bubble.set_status(label)

    def append_stream(self, text: str) -> None:
        if self._stream_bubble is None:
            return
        self._stream_text += text
        # Skip the extra off-screen width pass while tokens are arriving; the final bubble measures it once.
        self._stream_bubble.set_text(self._stream_text, measure_width=False)
        self.scroll_to_bottom()

    def end_stream(self) -> None:
        """Drop the partial bubble; the verified reply takes its place."""
        if self._stream_wrapper is None:
            return
        self._flow.removeWidget(self._stream_wrapper)
        self._stream_wrapper.deleteLater()
        self._stream_wrapper = None
        self._stream_bubble = None
        self._stream_text = ""

    def set_thinking(self, on: bool) -> None:
        if on and self._typing is None:
            self._empty.hide()
            self._typing = TypingBubble()
            self._flow.insertWidget(self._flow.count() - 1, self._typing)
            self.scroll_to_bottom()
        elif not on and self._typing is not None:
            self._typing.stop()
            self._flow.removeWidget(self._typing)
            self._typing.deleteLater()
            self._typing = None

    def clear(self) -> None:
        self.set_thinking(False)
        self.end_stream()
        self._messages.clear()
        while self._flow.count() > 1:
            item = self._flow.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._empty.show()
        self.scroll_to_bottom()

    def message_count(self) -> int:
        return len(self._messages)

    def toPlainText(self) -> str:  # noqa: N802 - mirrors QTextBrowser API used by tests
        parts = [text for _role, text in self._messages]
        if self._stream_bubble is not None:
            parts.append(self._stream_bubble.text)
        return "\n".join(parts)

    def scroll_to_bottom(self) -> None:
        QTimer.singleShot(0, self._scroll_now)

    def _scroll_now(self) -> None:
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())
