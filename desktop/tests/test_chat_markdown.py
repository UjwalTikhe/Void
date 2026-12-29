from __future__ import annotations

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QLabel

from app.components.chat_view import BUBBLE_WIDTH, ChatBubble, ChatView, MarkdownBody

QUERY = "SELECT Contract, COUNT(*) AS RowCount FROM data GROUP BY Contract ORDER BY RowCount DESC;"
ANSWER = (
    "Two things to fix:\n\n"
    "1. **Impute** the ages.\n"
    "2. Drop the duplicates.\n\n"
    "| Contract | Rows |\n| --- | --- |\n| One year | 272 |\n\n"
    f"```sql\n{QUERY}\n```"
)

# Dropping the last reference to QApplication destroys the widgets the test still
# holds, which takes the interpreter down with it. The app must outlive them.
_APP: QApplication | None = None


def _app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _drawn(bubble: ChatBubble) -> ChatBubble:
    app = _app()
    bubble.resize(bubble.sizeHint())
    bubble.show()
    app.processEvents()
    return bubble


def test_the_assistant_answer_is_markdown_and_the_reader_words_are_left_alone() -> None:
    _app()
    assistant = _drawn(ChatBubble("assistant", ANSWER))
    reader = _drawn(ChatBubble("user", ANSWER))

    body = assistant._body
    assert isinstance(body, MarkdownBody)
    rendered = body.toPlainText()
    assert "**" not in rendered
    assert "```" not in rendered
    assert QUERY in rendered

    bold = body.document().find("Impute")
    assert not bold.isNull()
    assert bold.charFormat().fontWeight() >= QFont.Weight.DemiBold

    cell = body.document().find("272")
    assert not cell.isNull()
    assert cell.currentTable() is not None

    assert isinstance(reader._body, QLabel)
    assert reader._body.text() == ANSWER


def test_a_long_query_wraps_instead_of_widening_the_bubble() -> None:
    bubble = _drawn(ChatBubble("assistant", f"Here is the query:\n\n```sql\n{QUERY}\n```"))

    assert bubble.width() <= BUBBLE_WIDTH
    body = bubble._body
    assert QUERY in body.toPlainText()
    assert body.document().size().width() <= body.width()

    block = body.document().firstBlock()
    lines = 0
    while block.isValid():
        assert not block.blockFormat().nonBreakableLines()
        if QUERY[:20] in block.text():
            lines += 1
        block = block.next()
    assert lines == 1, "the query must stay one line of text, wrapped for display"
    assert body.document().size().height() > 2 * body.fontMetrics().lineSpacing()


def test_an_unbroken_token_cannot_push_the_bubble_out_of_the_column() -> None:
    bubble = _drawn(ChatBubble("assistant", "x" * 300))

    assert bubble.width() <= BUBBLE_WIDTH
    assert bubble._body.document().size().width() <= bubble._body.width()


def test_the_drawn_bubble_grows_with_the_answer() -> None:
    app = _app()
    bubble = _drawn(ChatBubble("assistant", "The North region leads."))
    before = bubble.grab().toImage()
    height_before = bubble.height()

    bubble.set_text(ANSWER)
    bubble.resize(bubble.sizeHint())
    app.processEvents()
    after = bubble.grab().toImage()

    assert not before.isNull()
    assert before != after
    assert bubble.height() > height_before
    assert bubble.height() >= bubble._body.height()


def test_a_streaming_answer_keeps_rendering_markdown() -> None:
    app = _app()
    view = ChatView()
    view.begin_stream()
    view.append_stream("Two things to fix:\n\n1. **Impute** the ages.")
    app.processEvents()

    body = view._stream_bubble._body
    assert isinstance(body, MarkdownBody)
    assert "**" not in body.toPlainText()
    assert "**Impute**" in view.toPlainText()
    bold = body.document().find("Impute")
    assert not bold.isNull()
    assert bold.charFormat().fontWeight() >= QFont.Weight.DemiBold

    view.end_stream()
    assert view._stream_bubble is None