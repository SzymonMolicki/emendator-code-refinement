"""Controls shared by the input and comparison screens."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .theme import Theme, icon


def label(text: str = "", role: str = "") -> QLabel:
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(role)
    return item


def layout(parent: QWidget, *, vertical=False, padding=0, spacing=8):
    box = QVBoxLayout(parent) if vertical else QHBoxLayout(parent)
    box.setContentsMargins(padding, padding, padding, padding)
    box.setSpacing(spacing)
    return box


class Button(QPushButton):
    def __init__(
        self, text: str, action, *, art="", hint="", primary=False, flat=False
    ):
        super().__init__(text)
        self.art = art
        self.setFlat(flat)
        if primary:
            self.setObjectName("primary")
        if hint:
            self.setToolTip(hint)
            self.setAccessibleName(hint)
        self.setIconSize(QSize(17, 17))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(action)

    def paint_icon(self, theme: Theme):
        if self.art:
            color = theme.ink if self.objectName() == "primary" else theme.text
            self.setIcon(icon(self.art, color))
