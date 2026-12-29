from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

from app.components.chat_view import ChatBubble, ChatView
from app.theme.dark_theme import DarkTheme

_APP: QApplication | None = None


def _app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _luminance(color: QColor) -> float:
    def channel(value: int) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(color.red())
        + 0.7152 * channel(color.green())
        + 0.0722 * channel(color.blue())
    )


def _contrast(one: QColor, two: QColor) -> float:
    lighter, darker = sorted((_luminance(one), _luminance(two)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_the_transcript_and_the_reader_bubble_are_dark_enough_for_white_words() -> None:
    app = _app()
    view = ChatView()
    view.add_message("user", "write a sql query that counts rows by Contract and run it")
    # Paint the real widget chain without putting a window on the reader's screen.
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    view.resize(520, 420)
    view.show()
    app.processEvents()

    image = view.grab().toImage()
    empty = image.pixelColor(8, image.height() - 8)
    assert empty.lightness() < 60, f"transcript painted light: {empty.name()}"

    bubble = next(w for w in view.findChildren(ChatBubble) if w.role == "user")
    point = bubble.mapTo(view, QPoint(6, bubble.height() - 6))
    backing = image.pixelColor(point.x(), point.y())
    assert _contrast(backing, QColor(DarkTheme.TEXT)) >= 4.5, (
        f"reader text on {backing.name()} only reaches "
        f"{_contrast(backing, QColor(DarkTheme.TEXT)):.1f}:1"
    )

def test_the_wheel_over_an_answer_still_scrolls_the_transcript() -> None:
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QWheelEvent

    from app.components.chat_view import MarkdownBody

    app = _app()
    view = ChatView()
    for index in range(8):
        view.add_message(
            "assistant",
            f"Answer {index} with a little prose to give it height.\n\n```sql\nSELECT {index};\n```",
        )
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    view.resize(520, 300)
    view.show()
    app.processEvents()

    bar = view.verticalScrollBar()
    assert bar.maximum() > 0
    body = view.findChildren(MarkdownBody)[0]
    wheel = QWheelEvent(
        QPointF(10, 10), QPointF(10, 10), QPoint(0, 0), QPoint(0, -120),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase, False,
    )
    QApplication.sendEvent(body, wheel)
    app.processEvents()

    assert bar.value() > 0, "the bubble swallowed the wheel and the transcript froze"
