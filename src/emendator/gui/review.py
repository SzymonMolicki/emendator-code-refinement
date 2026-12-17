"""Read-only comparison with unified and aligned layouts."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QFrame, QSplitter, QWidget

from ..workflow import Proposal
from .diff import Diff
from .editor import Editor
from .widgets import Button, label, layout


class Review(QWidget):
    def __init__(self, back, copy, save, apply):
        super().__init__()
        self.proposal: Proposal | None = None
        self.diff: Diff | None = None
        self.index = 0
        box = layout(self, vertical=True, spacing=14)
        toolbar = QWidget()
        row = layout(toolbar)
        row.addWidget(Button("Back", back, art="back"))
        row.addSpacing(10)
        self.tabs = QButtonGroup(self)
        for tab, name in enumerate(("Changes", "Original", "Refined")):
            button = Button(name, self.render, flat=True)
            button.setCheckable(True)
            self.tabs.addButton(button, tab)
            row.addWidget(button)
        self.tabs.button(0).setChecked(True)
        row.addStretch()
        self.added = label(role="added")
        self.removed = label(role="removed")
        row.addWidget(self.added)
        row.addWidget(self.removed)
        self.previous = Button(
            "", lambda: self.jump(-1), art="up", hint="Previous change"
        )
        self.next = Button("", lambda: self.jump(1), art="down", hint="Next change")
        self.split = Button("", self.render, art="split", hint="Side by side")
        self.split.setCheckable(True)
        for button in (self.previous, self.next, self.split):
            row.addWidget(button)
        box.addWidget(toolbar)

        surface = QFrame()
        surface.setObjectName("surface")
        panes = QSplitter(Qt.Orientation.Horizontal)
        panes.setChildrenCollapsible(False)
        panes.setHandleWidth(1)
        self.left, self.right = Editor(readonly=True), Editor(readonly=True)
        for editor in (self.left, self.right):
            panes.addWidget(editor)
        self.left.setAccessibleName("Code preview")
        self.right.setAccessibleName("Refined code")
        self.left.verticalScrollBar().valueChanged.connect(
            lambda value: self.sync(self.right, value)
        )
        self.right.verticalScrollBar().valueChanged.connect(
            lambda value: self.sync(self.left, value)
        )
        layout(surface, padding=4).addWidget(panes)
        box.addWidget(surface, 1)
        footer = QWidget()
        row = layout(footer)
        self.info = label(role="muted")
        row.addWidget(self.info)
        row.addStretch()
        self.copy = Button("Copy code", copy, art="copy")
        self.save = Button("Save as…", save, art="save")
        self.apply = Button("Apply", apply, art="check", primary=True)
        for button in (self.copy, self.save, self.apply):
            row.addWidget(button)
        box.addWidget(footer)

    def sync(self, target: Editor, value: int):
        if not self.right.isHidden():
            target.verticalScrollBar().setValue(value)

    def show_result(self, proposal: Proposal, language: str, from_file: bool):
        self.proposal = proposal
        self.diff = Diff(proposal.original.source, proposal.code)
        self.added.setText(f"+{self.diff.added}")
        self.removed.setText(f"−{self.diff.removed}")
        self.apply.setVisible(from_file)
        self.info.setText(
            "Original unchanged  ·  Backup on apply" if from_file else "Pasted code"
        )
        self.left.set_language(language)
        self.right.set_language(language)
        self.tabs.button(0).setChecked(True)
        self.index = 0
        self.render()

    def clear(self):
        self.proposal = self.diff = None
        for editor in (self.left, self.right):
            editor.show_code("")

    def render(self):
        tab = self.tabs.checkedId()
        split = tab == 0 and self.split.isChecked()
        for button in (self.previous, self.next, self.split):
            button.setVisible(tab == 0)
        self.right.setVisible(split)
        if tab:
            self.left.show_code(
                self.proposal.original.source if tab == 1 else self.proposal.code
            )
            return
        if split:
            self.left.show_rows(self.diff.left, "left")
            self.right.show_rows(self.diff.right, "right")
        else:
            self.left.show_rows(self.diff.unified)
        self.jump(0)

    def jump(self, delta: int):
        starts = (
            self.diff.split_starts
            if self.split.isChecked()
            else self.diff.unified_starts
        )
        self.previous.setEnabled(len(starts) > 1)
        self.next.setEnabled(len(starts) > 1)
        if starts:
            self.index = (self.index + delta) % len(starts)
            self.left.verticalScrollBar().setValue(max(0, starts[self.index] - 3))
