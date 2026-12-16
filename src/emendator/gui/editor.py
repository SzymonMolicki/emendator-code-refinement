"""Plain text editor and read-only review panes with a line-number gutter."""

from functools import cache

from pygments.lexers.javascript import JavascriptLexer, TypeScriptLexer
from pygments.lexers.python import PythonLexer
from pygments.token import Comment, Keyword, Name, Number, String
from PySide6.QtCore import Signal
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QPainter,
    QSyntaxHighlighter,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from ..files import MAX_SOURCE_BYTES
from .diff import Row
from .theme import DARK, Theme


@cache
def _code_font():
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    families = QFontDatabase.families()
    for name in ("JetBrains Mono", "Menlo", "Consolas", "DejaVu Sans Mono"):
        if name in families:
            font.setFamily(name)
            break
    return font


@cache
def _lexer(language: str):
    return {
        "python": PythonLexer,
        "javascript": JavascriptLexer,
        "typescript": TypeScriptLexer,
    }[language]()


def _units(text: str) -> int:
    # QTextCursor and QSyntaxHighlighter address UTF-16 code units.
    return len(text.encode("utf-16-le")) // 2


class Highlighter(QSyntaxHighlighter):
    language = "python"
    theme = DARK

    def highlightBlock(self, text: str) -> None:
        if not text or len(text) > 4096:
            return
        colors = (
            (Comment, self.theme.muted),
            (Keyword, self.theme.accent),
            (String, self.theme.string),
            (Number, self.theme.number),
            (Name.Function, self.theme.function),
            (Name.Builtin, self.theme.function),
            (Name.Class, self.theme.function),
        )
        offset = 0
        for _, token, value in _lexer(self.language).get_tokens_unprocessed(text):
            length = _units(value)
            for category, color in colors:
                if token in category:
                    self.setFormat(offset, length, QColor(color))
                    break
            offset += length


class Gutter(QWidget):
    def __init__(self, editor: "Editor"):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event):
        editor = self.editor
        theme = editor.theme
        with QPainter(self) as painter:
            painter.fillRect(event.rect(), QColor(theme.paper))
            painter.setFont(editor.font())
            painter.setPen(QColor(theme.border))
            painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
            block = editor.firstVisibleBlock()
            while block.isValid():
                rect = editor.blockBoundingGeometry(block).translated(
                    editor.contentOffset()
                )
                if rect.top() > event.rect().bottom():
                    break
                index = block.blockNumber()
                row = editor.rows[index] if index < len(editor.rows) else None
                if row and row.sign:
                    color = theme.addition if row.sign == "+" else theme.deletion
                    painter.fillRect(
                        0,
                        int(rect.top()),
                        self.width() - 1,
                        int(rect.height()),
                        QColor(color),
                    )
                painter.setPen(QColor(theme.muted))
                numbers = [index + 1]
                if row:
                    numbers = [row.old, row.new]
                    if editor.side:
                        numbers = [row.old if editor.side == "left" else row.new]
                baseline = int(rect.top()) + editor.fontMetrics().ascent()
                x = 0
                for number in numbers:
                    x += editor.column_width
                    if number is not None:
                        painter.drawText(
                            x - editor.fontMetrics().horizontalAdvance(str(number)),
                            baseline,
                            str(number),
                        )
                if row and row.sign:
                    painter.setPen(
                        QColor(theme.added if row.sign == "+" else theme.removed)
                    )
                    painter.drawText(x + 12, baseline, row.sign)
                block = block.next()


class Editor(QPlainTextEdit):
    paste_error = Signal(str)

    def __init__(self, *, readonly: bool = False):
        super().__init__()
        self.theme = DARK
        self.rows: list[Row] = []
        self.side = ""
        self.gutter = Gutter(self)
        self.highlighter = Highlighter(self.document())
        self.setFont(_code_font())
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setReadOnly(readonly)
        self.setAcceptDrops(False)
        self.viewport().setAcceptDrops(False)
        self.setTabChangesFocus(readonly)
        self.document().setDocumentMargin(12)
        self.blockCountChanged.connect(self.layout_gutter)
        self.updateRequest.connect(lambda rect, dy: self.gutter.update())
        self.layout_gutter()

    def insertFromMimeData(self, source):
        # Use the same plain-text path for the toolbar, keyboard and context menu.
        text = source.text() if source is not None else ""
        if not text:
            self.paste_error.emit("The clipboard contains no text.")
        elif len(text) > MAX_SOURCE_BYTES or len(text.encode()) > MAX_SOURCE_BYTES:
            self.paste_error.emit("Clipboard text exceeds the 1 MiB limit.")
        else:
            self.insertPlainText(text)

    def layout_gutter(self):
        digits = max(2, len(str(self.blockCount())))
        width = self.fontMetrics().horizontalAdvance("9")
        self.setTabStopDistance(4 * width)
        self.column_width = digits * width + 14
        columns = 2 if self.rows and not self.side else 1
        margin = columns * self.column_width + (33 if self.rows else 14)
        self.setViewportMargins(margin, 0, 0, 0)
        self.gutter.setGeometry(0, 0, margin, self.height())
        self.gutter.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout_gutter()

    def set_language(self, language: str):
        self.highlighter.language = language
        self.highlighter.rehighlight()

    def set_theme(self, theme: Theme):
        self.theme = self.highlighter.theme = theme
        self.highlighter.rehighlight()
        self.layout_gutter()
        self._mark()

    def show_code(self, text: str, rows: list[Row] | None = None, side: str = ""):
        self.rows = []
        self.setPlainText(text)
        self.rows = rows or []
        self.side = side
        self.layout_gutter()
        self._mark()

    def show_rows(self, rows: list[Row], side: str = ""):
        self.show_code("\n".join(row.text for row in rows), rows, side)

    def _mark(self):
        marks = []
        for index, row in enumerate(self.rows):
            if not row.sign:
                continue
            block = self.document().findBlockByNumber(index)
            line = QTextEdit.ExtraSelection()
            line.cursor = QTextCursor(block)
            plus = row.sign == "+"
            line.format.setBackground(
                QColor(self.theme.addition if plus else self.theme.deletion)
            )
            line.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            marks.append(line)
            for start, end in row.spans:
                part = QTextEdit.ExtraSelection()
                part.cursor = QTextCursor(block)
                part.cursor.setPosition(block.position() + _units(row.text[:start]))
                part.cursor.setPosition(
                    block.position() + _units(row.text[:end]),
                    QTextCursor.MoveMode.KeepAnchor,
                )
                color = QColor(self.theme.added if plus else self.theme.removed)
                color.setAlpha(63)
                part.format.setBackground(color)
                marks.append(part)
        self.setExtraSelections(marks)
