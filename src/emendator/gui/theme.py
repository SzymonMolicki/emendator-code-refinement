"""Light and dark color roles and scalable toolbar artwork."""

from dataclasses import dataclass

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


@dataclass(frozen=True)
class Theme:
    window: str
    paper: str
    border: str
    hover: str
    text: str
    muted: str
    accent: str
    ink: str
    added: str
    removed: str
    addition: str
    deletion: str
    string: str
    function: str
    number: str


DARK = Theme(
    "#202126",
    "#17181d",
    "#373940",
    "#30323b",
    "#f0f0f4",
    "#a3a6b3",
    "#a5a2ff",
    "#17172a",
    "#7ee6ad",
    "#ff999e",
    "#1a322d",
    "#38232c",
    "#a3d8b2",
    "#f6d290",
    "#f7ab86",
)
LIGHT = Theme(
    "#f5f6fa",
    "#ffffff",
    "#d9dce6",
    "#e7e9f4",
    "#222433",
    "#606579",
    "#5548cf",
    "#ffffff",
    "#087248",
    "#ab2f43",
    "#def6e8",
    "#ffeaee",
    "#197041",
    "#85600e",
    "#ae470a",
)


# Single-color paths in a 24 x 24 view box.
PATHS = {
    "open": "M3 18V5h7l2 3h8v3 M3 19l3-8h16l-3 8Z",
    "paste": "M9 5H5v16h14V5h-4 M9 3h6v4H9Z M9 12h6 M9 16h4",
    "copy": "M9 9h12v12H9Z M5 15H3V3h12v2",
    "save": "M12 3v12 M7 10l5 5 5-5 M4 16v5h16v-5",
    "back": "M20 12H4 M10 6l-6 6 6 6",
    "next": "M4 12h16 M14 6l6 6-6 6",
    "up": "M12 20V4 M6 10l6-6 6 6",
    "down": "M12 4v16 M6 14l6 6 6-6",
    "chevron": "M5 9l7 7 7-7",
    "close": "M6 6l12 12 M18 6L6 18",
    "check": "M4 12l5 5 11-11",
    "split": "M3 4h18v16H3Z M12 4v16",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 1v2 M12 21v2 "
    "M1 12h2 M21 12h2 M4 4l1.5 1.5 M18.5 18.5L20 20 M4 20l1.5-1.5 M18.5 5.5L20 4",
    "moon": "M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z",
    "code": "M7 6l-6 6 6 6 M17 6l6 6-6 6 M14 3l-4 18",
    "logo": "M6 3H23L20 7H3Z M4 10H19L16 14H1Z M2 17H20L17 21H0Z",
}


def icon(name: str, color: str) -> QIcon:
    paint = (
        f'fill="{color}"'
        if name == "logo"
        else f'fill="none" stroke="{color}" stroke-width="1.8"'
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path {paint} stroke-linejoin="round" stroke-linecap="round" '
        f'd="{PATHS[name]}"/></svg>'
    )
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        QSvgRenderer(QByteArray(svg.encode())).render(painter)
    return QIcon(pixmap)


def stylesheet(t: Theme) -> str:
    return f"""
    QWidget {{ color: {t.text}; font-size: 14px; }}
    QMainWindow, QDialog {{ background: {t.window}; }}
    QLabel#brand {{ font-size: 19px; font-weight: 650; }}
    QLabel#muted {{ color: {t.muted}; }}
    QLabel#title {{ font-size: 21px; font-weight: 600; }}
    QLabel#added {{ color: {t.added}; font-weight: bold; }}
    QLabel#removed {{ color: {t.removed}; font-weight: bold; }}
    QLabel#error {{ background: {t.deletion}; color: {t.removed};
        padding: 9px 14px; border-radius: 6px; }}
    QFrame#rule, QSplitter::handle {{ background: {t.border}; }}
    QFrame#surface {{ border: 1px solid {t.border}; background: {t.paper};
        border-radius: 9px; }}
    QPlainTextEdit {{ background: {t.paper}; border: 0; font-size: 16px;
        selection-background-color: #514ca4; selection-color: white; }}
    QPushButton, QComboBox {{ border: 1px solid {t.border}; background: {t.window};
        border-radius: 7px; padding: 7px 12px; min-height: 18px; font-weight: 500; }}
    QPushButton[flat="true"] {{ border-color: transparent; padding: 7px 8px; }}
    QPushButton:hover, QComboBox:hover {{ background: {t.hover}; }}
    QPushButton:checked {{ color: {t.accent}; background: {t.hover}; }}
    QPushButton#primary {{ background-color: {t.accent}; color: {t.ink};
        border-color: transparent; font-weight: 600; padding: 9px 17px; }}
    QPushButton#primary:hover {{ border-color: {t.text}; }}
    QPushButton:pressed, QPushButton#primary:pressed {{ border-color: {t.muted}; }}
    QPushButton:disabled, QComboBox:disabled {{ color: {t.muted}; }}
    QPushButton#primary:disabled {{ background: {t.hover}; color: {t.muted}; }}
    QPushButton:focus, QComboBox:focus {{ border-color: {t.accent}; }}
    QComboBox {{ padding-right: 22px; }}
    QComboBox::drop-down {{ border: 0; width: 23px; }}
    QComboBox QAbstractItemView {{ background: {t.window}; color: {t.text};
        selection-background-color: {t.hover}; selection-color: {t.accent}; }}
    QProgressBar {{ border: 0; border-radius: 2px; background: {t.border}; }}
    QProgressBar::chunk {{ background: {t.accent}; border-radius: 2px; }}
    QScrollBar {{ background: {t.paper}; border: none; }}
    QScrollBar:vertical {{ width: 12px; }}
    QScrollBar:horizontal {{ height: 12px; }}
    QScrollBar::handle {{ background: {t.border}; border-radius: 4px; margin: 2px;
        min-width: 24px; min-height: 24px; }}
    QScrollBar::handle:hover {{ background: {t.muted}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    """
