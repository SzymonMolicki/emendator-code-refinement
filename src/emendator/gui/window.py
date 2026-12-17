"""Two-screen, single-file desktop interface."""

from pathlib import Path
from queue import Empty

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from .. import EmendatorError
from ..files import Snapshot, write_new
from ..languages import LANGUAGES, for_path
from .editor import Editor
from .review import Review
from .theme import DARK, LIGHT, icon, stylesheet
from .widgets import Button, label, layout
from .worker import Job

FILE_TYPES = "Source files (" + " ".join(f"*{ext}" for ext in LANGUAGES) + ")"
NAMES = {"python": "Python", "javascript": "JavaScript", "typescript": "TypeScript"}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Emendator")
        self.resize(1060, 720)
        self.setMinimumSize(780, 480)
        self.setAcceptDrops(True)
        self.snapshot: Snapshot | None = None
        self.job: Job | None = None
        self.poll = QTimer(self, interval=50)
        self.poll.timeout.connect(self._receive)

        body = QWidget()
        self.setCentralWidget(body)
        box = layout(body, vertical=True, spacing=0)
        header = QWidget()
        bar = layout(header)
        bar.setContentsMargins(22, 14, 22, 14)
        self.logo = label()
        bar.addWidget(self.logo)
        bar.addWidget(label("Emendator", "brand"))
        self.filename = label(role="muted")
        self.filename.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        bar.addSpacing(15)
        bar.addWidget(self.filename, 1)
        self.theme_button = Button(
            "", self.toggle_theme, flat=True, hint="Switch theme"
        )
        bar.addWidget(self.theme_button)
        box.addWidget(header)
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        box.addWidget(rule)

        content = QWidget()
        inner = layout(content, vertical=True, padding=20, spacing=12)
        self.pages = QStackedWidget()
        self.input = self._input_page()
        self.review = Review(self.back, self.copy_result, self.save_as, self.apply)
        self.pages.addWidget(self.input)
        self.pages.addWidget(self.review)
        inner.addWidget(self.pages, 1)
        self.message = label()
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.message.hide()
        inner.addWidget(self.message)
        box.addWidget(content, 1)

        self.theme = LIGHT
        self.toggle_theme()
        self._changed()
        self.editor.setFocus()
        QShortcut(QKeySequence.StandardKey.Open, self.input, self.choose_file)
        QShortcut(QKeySequence("Ctrl+Return"), self.input, self.run)
        QShortcut(QKeySequence("Escape"), self.review, self.back)
        QShortcut(QKeySequence("Escape"), self.input, self.cancel)

    def _input_page(self):
        page = QWidget()
        box = layout(page, vertical=True, spacing=14)
        self.toolbar = QWidget()
        row = layout(self.toolbar)
        self.open_button = Button("Open file", self.choose_file, art="open")
        self.paste = Button("Paste from clipboard", self.paste_code, art="paste")
        self.detach = Button("Edit as text", self.edit_as_text)
        self.clear = Button("", self.reset, art="close", hint="Clear input", flat=True)
        for button in (self.open_button, self.paste, self.detach, self.clear):
            row.addWidget(button)
        row.addStretch()
        row.addWidget(label("Language", "muted"))
        self.language = QComboBox()
        self.language.setMaximumWidth(158)
        self.language.setAccessibleName("Source language")
        self.arrow = label()
        self.arrow.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        dropdown = layout(self.language)
        dropdown.setContentsMargins(0, 0, 8, 0)
        dropdown.addStretch()
        dropdown.addWidget(self.arrow)
        for suffix, language in LANGUAGES.items():
            name = NAMES.get(language.name, language.name)
            if self.language.findText(name) < 0:
                self.language.addItem(name, suffix)
        self.language.currentIndexChanged.connect(self._language_changed)
        row.addWidget(self.language)
        box.addWidget(self.toolbar)

        surface = QFrame()
        surface.setObjectName("surface")
        self.editor = Editor()
        self.editor.setAccessibleName("Source code")
        self.editor.paste_error.connect(lambda text: self.notify(text, error=True))
        self.editor.textChanged.connect(self._changed)
        layout(surface, padding=4).addWidget(self.editor)
        box.addWidget(surface, 1)

        self.hint = QWidget(self.editor)
        self.hint.setFont(self.font())
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.editor.installEventFilter(self)
        prompt = layout(self.hint, vertical=True, spacing=10)
        prompt.addStretch()
        self.symbol = label()
        for item in (
            self.symbol,
            label("Drop a source file here", "title"),
            label("or click to type or paste code", "muted"),
        ):
            prompt.addWidget(item, 0, Qt.AlignmentFlag.AlignCenter)
        prompt.addStretch()

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        box.addWidget(self.progress)
        footer = QWidget()
        row = layout(footer)
        self.details = label(role="muted")
        self.refine = Button("Refine code", self.run, art="next", primary=True)
        self.stop = Button("Cancel", self.cancel)
        self.stop.hide()
        row.addWidget(self.details)
        row.addStretch()
        row.addWidget(self.refine)
        row.addWidget(self.stop)
        box.addWidget(footer)
        return page

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and obj is self.editor:
            self.hint.setGeometry(obj.rect())
        return super().eventFilter(obj, event)

    def toggle_theme(self):
        self.theme = DARK if self.theme is LIGHT else LIGHT
        t = self.theme
        self.setStyleSheet(stylesheet(t))
        self.theme_button.art = "sun" if t is DARK else "moon"
        self.theme_button.setToolTip("Light theme" if t is DARK else "Dark theme")
        for button in self.findChildren(Button):
            button.paint_icon(t)
        for editor in self.findChildren(Editor):
            editor.set_theme(t)
        logo = icon("logo", t.accent)
        self.setWindowIcon(logo)
        self.logo.setPixmap(logo.pixmap(26, 26))
        self.symbol.setPixmap(icon("code", t.accent).pixmap(46, 46))
        self.arrow.setPixmap(icon("chevron", t.muted).pixmap(15, 15))

    def notify(self, text: str, *, error=False):
        self.message.setObjectName("error" if error else "muted")
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _language_changed(self):
        self.editor.set_language(LANGUAGES[self.language.currentData()].name)
        self.notify("")

    def _changed(self):
        self.notify("")
        file = self.snapshot
        empty = self.editor.document().isEmpty()
        self.hint.setVisible(empty)
        self.editor.gutter.setVisible(not empty)
        self.paste.setVisible(file is None)
        self.detach.setVisible(file is not None)
        self.language.setEnabled(file is None)
        self.clear.setVisible(not empty)
        self.refine.setEnabled(not empty and self.job is None)
        if self.job:
            self.details.setText("Refining code…")
            return
        if empty:
            self.details.setText("Python  ·  JavaScript  ·  TypeScript")
            return
        doc = self.editor.document()
        lines = doc.blockCount() - (not doc.lastBlock().text())
        info = f"{lines} line" if lines == 1 else f"{lines} lines"
        if file:
            ending = {"\n": "LF", "\r": "CR", "\r\n": "CRLF"}[file.newline]
            info += f"  ·  {file.encoding.upper()}  ·  {ending}  ·  Read only"
        self.details.setText(info)

    def _confirm_discard(self) -> bool:
        if self.snapshot is not None or self.editor.document().isEmpty():
            return True
        choice = QMessageBox.warning(
            self,
            "Unsaved code",
            "Discard the code in the input editor? This cannot be undone.",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return choice == QMessageBox.StandardButton.Discard

    def reset(self):
        if not self._confirm_discard():
            return
        self.snapshot = None
        self.filename.clear()
        self.filename.setToolTip("")
        self.editor.setReadOnly(False)
        self.editor.clear()
        self._changed()
        self.editor.setFocus()

    def edit_as_text(self):
        text = self.snapshot.source
        self.reset()
        self.editor.setPlainText(text)
        self.notify("Editing a separate copy. Save as a new file to keep the result.")

    def paste_code(self):
        self.editor.insertFromMimeData(QApplication.clipboard().mimeData())
        self.editor.setFocus()

    def choose_file(self):
        if self.job:
            return
        name, _ = QFileDialog.getOpenFileName(
            self,
            "Open source file",
            "",
            FILE_TYPES,
            options=QFileDialog.Option.DontResolveSymlinks,
        )
        if name:
            self.open_path(Path(name))

    def open_path(self, path: Path) -> bool:
        if self.job or self.pages.currentWidget() is self.review:
            return False
        try:
            path = path.absolute()
            language = for_path(path)
            file = Snapshot.load(path, language)
        except (EmendatorError, OSError, ValueError, LookupError) as exc:
            self.notify(str(exc), error=True)
            return False
        if not self._confirm_discard():
            return False
        self.snapshot = file
        self.filename.setText(path.name)
        self.filename.setToolTip(str(path))
        self.language.setCurrentText(NAMES.get(language.name, language.name))
        self.editor.setReadOnly(True)
        self.editor.setPlainText(file.source)
        self._changed()
        return True

    def _dropped_file(self, event) -> Path | None:
        urls = event.mimeData().urls()
        if (
            not self.job
            and self.pages.currentWidget() is self.input
            and event.possibleActions() & Qt.DropAction.CopyAction
            and len(urls) == 1
            and urls[0].isLocalFile()
        ):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return Path(urls[0].toLocalFile())
        event.ignore()
        return None

    def dragEnterEvent(self, event):
        self._dropped_file(event)

    def dropEvent(self, event):
        path = self._dropped_file(event)
        if path is not None and not self.open_path(path):
            event.ignore()

    def _busy(self, job: Job | None):
        self.job = job
        busy = job is not None
        self.toolbar.setDisabled(busy)
        self.editor.setReadOnly(busy or self.snapshot is not None)
        self.progress.setVisible(busy)
        self.refine.setVisible(not busy)
        self.stop.setVisible(busy)
        self._changed()
        if busy:
            self.poll.start()
        else:
            self.poll.stop()

    def run(self):
        if self.job or self.pages.currentWidget() is not self.input:
            return
        source = self.snapshot or self.editor.document().toRawText().replace(
            "\u2029", "\n"
        )
        if not source:
            return
        self._busy(Job())
        self.job.start(source, LANGUAGES[self.language.currentData()])

    def cancel(self):
        if self.job:
            self.job.cancel.set()
            self._busy(None)
            self.notify("Cancelled. No changes were saved.")

    def closeEvent(self, event):
        if not self._confirm_discard():
            event.ignore()
            return
        self.cancel()
        super().closeEvent(event)

    def _receive(self):
        if not self.job:
            return
        try:
            result = self.job.results.get_nowait()
        except Empty:
            return
        self._busy(None)
        if isinstance(result, str):
            self.notify(result, error=True)
        elif result is None:
            self.notify("No changes proposed.")
        else:
            self.pages.setCurrentWidget(self.review)
            language = LANGUAGES[self.language.currentData()]
            self.review.show_result(result, language.name, self.snapshot is not None)

    def back(self):
        self.review.clear()
        self.pages.setCurrentWidget(self.input)
        self.notify("")
        self.editor.setFocus()

    def copy_result(self):
        QApplication.clipboard().setText(self.review.proposal.code)
        self.notify("Refined code copied to the clipboard.")

    def save_as(self):
        file = self.snapshot
        suffix = file.path.suffix if file else self.language.currentData()
        suggested = (
            file.path.with_stem(file.path.stem + "_refined")
            if file
            else Path("refined" + suffix)
        )
        name, _ = QFileDialog.getSaveFileName(
            self,
            "Export to a new file",
            str(suggested),
            f"Source file (*{suffix})",
            options=QFileDialog.Option.DontConfirmOverwrite
            | QFileDialog.Option.DontResolveSymlinks,
        )
        if not name:
            return
        path = Path(name)
        try:
            if not path.suffix:
                path = path.with_suffix(suffix)
            if path.suffix != suffix:
                raise EmendatorError(f"Choose a filename ending in {suffix}.")
            if file and path.resolve() in (
                file.path.resolve(),
                file.path.with_stem(file.path.stem + "_backup").resolve(),
            ):
                raise EmendatorError(
                    "Choose a new file outside the source and backup paths."
                )
            write_new(path, self.review.proposal.raw)
        except FileExistsError:
            self.notify("This file already exists. Choose a new name.", error=True)
        except (EmendatorError, OSError, ValueError, RuntimeError) as exc:
            self.notify(str(exc), error=True)
        else:
            self.notify(f"Saved a copy to {path}")

    def apply(self):
        try:
            backup = self.review.proposal.apply()
        except (EmendatorError, OSError, ValueError) as exc:
            self.notify(str(exc), error=True)
            return
        path = self.snapshot.path
        self.back()
        self.reset()
        self.open_path(path)
        self.notify(f"Changes applied. Original saved to {backup}")
