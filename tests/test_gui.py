"""Exercise the desktop UI with a real Qt event loop and simulated Ollama."""

import json
import os
import tempfile
import time
import unittest
from contextlib import chdir
from importlib.util import find_spec
from pathlib import Path
from threading import Event
from unittest.mock import patch

HAS_GUI = find_spec("PySide6") is not None and find_spec("pygments") is not None
if HAS_GUI:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

    from emendator.gui.window import MainWindow

BEFORE = "def fee(price):\n    n = price / 2\n    return n + 1\n"
AFTER = "def fee(price):\n    cost = price / 2\n    return cost + 1\n"
PLAN = {"action": "edit", "instructions": ["Rename n to cost."]}
APPROVE = {"decision": "approve", "feedback": ""}


def response(fields):
    return {
        "done": True,
        "done_reason": "stop",
        "message": {"content": json.dumps(fields)},
    }


@unittest.skipUnless(HAS_GUI, "Install the gui extra to run Qt tests.")
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["emendator-gui"])
        cls.app.setStyle("Fusion")

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(folder))
        self.enterContext(
            patch.dict(
                os.environ,
                OLLAMA_HOST="http://127.0.0.1:11434",
                EMENDATOR_CONTEXT_SIZE="16384",
            )
        )
        self.post = self.enterContext(patch("emendator.ollama._post"))
        self.confirm = self.enterContext(
            patch.object(
                QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel
            )
        )
        self.path = Path("price report.v1.py").absolute()
        self.backup = self.path.with_stem("price report.v1_backup")
        self.raw = BEFORE.replace("\n", "\r\n").encode()
        self.path.write_bytes(self.raw)
        self.window = MainWindow()
        self.addCleanup(self.close_window)
        self.window.show()
        self.app.processEvents()

    def close_window(self):
        self.confirm.return_value = QMessageBox.StandardButton.Discard
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def wait_for(self, condition):
        limit = time.monotonic() + 5
        while not condition():
            self.assertLess(time.monotonic(), limit, "GUI did not finish in time")
            self.app.processEvents()
            time.sleep(0.005)

    def simulate(self, *answers):
        self.post.side_effect = [response(data) for data in answers]
        self.window.refine.click()
        self.wait_for(lambda: self.window.job is None)
        self.app.processEvents()

    def preview(self):
        self.window.open_path(self.path)
        self.simulate(PLAN, {"code": AFTER}, APPROVE)
        self.assertIs(self.window.pages.currentWidget(), self.window.review)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), self.raw)

    def export(self, target):
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(target), "")
        ):
            self.window.review.save.click()

    def test_preview_navigation_theme_and_apply(self):
        self.preview()
        window = self.window
        review = window.review
        self.assertTrue(review.apply.isVisible())
        self.assertTrue(review.left.isReadOnly())
        self.assertEqual(review.added.text(), "+2")
        self.assertEqual(review.removed.text(), "−2")
        self.assertTrue(review.left.extraSelections())
        review.split.click()
        self.assertTrue(review.right.isVisible())
        self.assertEqual(review.left.blockCount(), review.right.blockCount())
        theme = window.theme
        window.theme_button.click()
        self.assertIsNot(window.theme, theme)
        review.tabs.button(1).click()
        self.assertEqual(review.left.toPlainText(), BEFORE)
        review.tabs.button(2).click()
        self.assertEqual(review.left.toPlainText(), AFTER)
        review.apply.click()
        self.confirm.assert_not_called()
        self.assertEqual(self.backup.read_bytes(), self.raw)
        self.assertEqual(self.path.read_bytes(), AFTER.replace("\n", "\r\n").encode())
        self.assertIs(window.pages.currentWidget(), window.input)
        self.assertIsNone(review.proposal)
        self.assertIn(self.backup.name, window.message.text())

    def test_paste_language_clipboard_export_and_back(self):
        window = self.window
        source = "function fee(x: number) { const n = x; return n + 1; }"
        edited = source.replace("n =", "cost =").replace("return n", "return cost")
        window.language.setCurrentText("TypeScript")
        with patch.object(QApplication, "clipboard") as clipboard:
            clipboard.return_value.mimeData.return_value.text.return_value = source
            window.paste.click()
            self.simulate(PLAN, {"code": edited}, APPROVE)
            self.assertFalse(window.review.apply.isVisible())
            self.assertIn(
                "typescript", self.post.call_args.args[1]["messages"][1]["content"]
            )
            window.review.copy.click()
            clipboard.return_value.setText.assert_called_once_with(edited)
        self.export("new file")
        self.assertEqual(Path("new file.ts").read_bytes(), edited.encode())
        self.assertFalse(window.close())
        self.confirm.assert_called_once()
        self.assertIs(window.pages.currentWidget(), window.review)
        self.assertEqual(window.review.proposal.code, edited)
        window.back()
        self.assertEqual(window.editor.toPlainText(), source)
        self.assertFalse(window.editor.isReadOnly())
        self.assertIsNone(window.review.proposal)

    def test_file_export_cannot_overwrite_source_backup_or_other_files(self):
        self.preview()
        target = Path("new copy.py")
        self.export(target)
        self.assertEqual(target.read_bytes(), AFTER.replace("\n", "\r\n").encode())
        self.assertFalse(self.backup.exists())
        target.write_bytes(b"other")
        for path in (self.path, self.backup, target):
            self.export(path)
            self.assertEqual(self.window.message.objectName(), "error")
        self.assertEqual(target.read_bytes(), b"other")
        self.assertEqual(self.path.read_bytes(), self.raw)
        self.assertFalse(self.backup.exists())
        self.window.back()
        self.assertIsNone(self.window.review.proposal)
        self.window.detach.click()
        self.assertIsNone(self.window.snapshot)
        self.assertEqual(self.window.editor.toPlainText(), BEFORE)

    def test_apply_refuses_concurrent_changes(self):
        self.preview()
        self.path.write_bytes(b"# external edit")
        self.window.review.apply.click()
        self.assertIn("Source changed", self.window.message.text())
        self.assertEqual(self.path.read_bytes(), b"# external edit")
        self.assertFalse(self.backup.exists())

    def test_apply_keeps_existing_backup(self):
        self.preview()
        self.backup.write_bytes(b"keep")
        self.window.review.apply.click()
        self.assertIn("Backup already exists", self.window.message.text())
        self.assertEqual(self.path.read_bytes(), self.raw)
        self.assertEqual(self.backup.read_bytes(), b"keep")

    def test_failed_replace_reports_complete_backup_and_keeps_preview(self):
        self.preview()
        with patch("emendator.files.os.replace", side_effect=OSError("blocked")):
            self.window.review.apply.click()
        self.assertIn(self.backup.name, self.window.message.text())
        self.assertEqual(self.backup.read_bytes(), self.raw)
        self.assertEqual(self.path.read_bytes(), self.raw)
        self.assertTrue(self.window.review.isVisible())
        self.assertEqual(list(self.path.parent.glob(".emendator-*")), [])

    def test_empty_and_oversized_clipboard_preserve_existing_text(self):
        window = self.window
        window.editor.setPlainText(BEFORE)
        with patch.object(QApplication, "clipboard") as clipboard:
            clipboard.return_value.mimeData.return_value = None
            window.paste.click()
        self.assertIn("no text", window.message.text())
        mime = QMimeData()
        mime.setText("x" * (1024 * 1024 + 1))
        window.editor.insertFromMimeData(mime)
        self.assertIn("1 MiB", window.message.text())
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        self.post.assert_not_called()

    def test_clear_requires_explicit_discard_and_cancel_keeps_undo(self):
        window = self.window
        window.editor.insertPlainText(BEFORE)
        window.clear.click()
        self.confirm.assert_called_once()
        self.assertEqual(
            self.confirm.call_args.args[-1], QMessageBox.StandardButton.Cancel
        )
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        window.editor.undo()
        self.assertTrue(window.editor.document().isEmpty())
        window.editor.redo()
        self.confirm.return_value = QMessageBox.StandardButton.Discard
        window.clear.click()
        self.assertTrue(window.editor.document().isEmpty())
        self.assertTrue(window.close())
        self.assertEqual(self.confirm.call_count, 2)

    def test_open_preserves_draft_until_a_readable_file_and_discard(self):
        window = self.window
        window.language.setCurrentText("JavaScript")
        window.editor.insertPlainText("let price = 3;")
        window.editor.selectAll()
        window.open_path(Path("missing.py"))
        self.confirm.assert_not_called()
        with patch.object(
            QFileDialog, "getOpenFileName", return_value=(str(self.path), "")
        ):
            window.open_button.click()
            self.confirm.assert_called_once()
            self.assertIsNone(window.snapshot)
            self.assertEqual(window.language.currentText(), "JavaScript")
            self.assertEqual(
                window.editor.textCursor().selectedText(), "let price = 3;"
            )
            self.assertTrue(window.editor.document().isUndoAvailable())
            self.confirm.return_value = QMessageBox.StandardButton.Discard
            window.open_button.click()
        self.assertEqual(window.snapshot.path, self.path)
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        self.assertTrue(window.editor.isReadOnly())
        window.clear.click()
        self.assertEqual(self.confirm.call_count, 2)
        self.assertTrue(window.editor.document().isEmpty())

    def test_close_only_cancels_active_refinement_after_discard(self):
        window = self.window
        window.open_path(self.path)
        window.detach.click()
        window.editor.insertPlainText("# draft\n")
        self.confirm.assert_not_called()
        with patch("emendator.gui.worker.Job.start"):
            window.refine.click()
        job = window.job
        self.assertFalse(window.close())
        self.assertTrue(window.isVisible())
        self.assertIs(window.job, job)
        self.assertFalse(job.cancel.is_set())
        self.assertEqual(window.editor.toPlainText(), "# draft\n" + BEFORE)
        self.confirm.return_value = QMessageBox.StandardButton.Discard
        self.assertTrue(window.close())
        self.assertTrue(job.cancel.is_set())
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_external_url_or_move_drop_cannot_replace_input(self):
        window = self.window
        window.editor.setPlainText(BEFORE)
        for url, action in (
            (QUrl("https://example.org/code.py"), Qt.DropAction.CopyAction),
            (QUrl.fromLocalFile(str(self.path)), Qt.DropAction.MoveAction),
        ):
            mime = QMimeData()
            mime.setUrls([url])
            drop = QDropEvent(
                QPointF(10, 10),
                action,
                mime,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            window.dropEvent(drop)
            self.assertFalse(drop.isAccepted())
            self.assertIsNone(window.snapshot)
            self.assertEqual(window.editor.toPlainText(), BEFORE)

    def test_invalid_input_and_rejection_preserve_the_editor(self):
        window = self.window
        window.editor.setPlainText("def invalid(:")
        self.simulate()
        self.post.assert_not_called()
        self.assertIn("Invalid Python", window.message.text())
        window.editor.setPlainText(BEFORE)
        window.open_path(Path("unsupported.txt"))
        self.assertIn("Unsupported", window.message.text())
        self.simulate(
            PLAN, {"code": AFTER}, {"decision": "reject", "feedback": "private"}
        )
        self.assertIs(window.pages.currentWidget(), window.input)
        self.assertIn("rejected", window.message.text())
        self.assertNotIn("private", window.message.text())
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        self.assertIsNone(window.review.proposal)

    def drop_file(self):
        window = self.window
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.path))])
        args = (
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        try:
            enter = QDragEnterEvent(QPointF(10, 10), *args)
        except TypeError:  # Qt versions with only the integer position overload
            enter = QDragEnterEvent(QPoint(10, 10), *args)
        QApplication.sendEvent(window, enter)
        self.assertTrue(enter.isAccepted())
        drop = QDropEvent(QPointF(10, 10), *args)
        QApplication.sendEvent(window, drop)
        return drop.isAccepted()

    def test_drop_requires_confirmation_before_replacing_pasted_text(self):
        window = self.window
        mime = QMimeData()
        mime.setText(AFTER)
        window.editor.insertFromMimeData(mime)
        self.assertFalse(self.drop_file())
        self.confirm.assert_called_once()
        self.assertIsNone(window.snapshot)
        self.assertEqual(window.editor.toPlainText(), AFTER)
        self.confirm.return_value = QMessageBox.StandardButton.Discard
        self.assertTrue(self.drop_file())
        self.assertEqual(window.snapshot.path, self.path)
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        self.post.assert_not_called()

    def test_keep_leaves_the_pasted_input_available_without_a_preview(self):
        window = self.window
        window.editor.insertPlainText(BEFORE)
        self.simulate({"action": "keep", "instructions": []})
        self.assertEqual(self.post.call_count, 1)
        self.assertIn("No changes", window.message.text())
        self.assertIs(window.pages.currentWidget(), window.input)
        self.assertIsNone(window.review.proposal)
        self.assertEqual(window.editor.toPlainText(), BEFORE)
        self.assertFalse(window.editor.isReadOnly())

    def test_drop_single_local_file_and_no_change(self):
        window = self.window
        self.assertTrue(self.drop_file())
        self.confirm.assert_not_called()
        self.assertEqual(window.snapshot.path, self.path)
        self.assertTrue(window.editor.isReadOnly())
        self.simulate(PLAN, {"code": BEFORE})
        self.assertIs(window.pages.currentWidget(), window.input)
        self.assertIn("No changes", window.message.text())
        self.assertEqual(self.post.call_count, 2)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_cancel_drops_late_responses_and_stops_followup_calls(self):
        started, release, finished = Event(), Event(), Event()

        def wait_for_plan(*args):
            started.set()
            release.wait(5)
            return response(PLAN)

        window = self.window
        self.post.side_effect = wait_for_plan
        window.editor.setPlainText(BEFORE)
        from emendator.gui.worker import Job

        run = Job._run

        def observed_run(*args):
            try:
                run(*args)
            finally:
                finished.set()

        with patch.object(Job, "_run", observed_run):
            window.refine.click()
            self.wait_for(started.is_set)
            self.assertTrue(window.editor.isReadOnly())
            self.assertFalse(window.toolbar.isEnabled())
            self.assertTrue(window.progress.isVisible())
            window.stop.click()
            window.editor.setPlainText("new_input = True")
            release.set()
            self.wait_for(finished.is_set)
        self.assertIsNone(window.job)
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual(window.editor.toPlainText(), "new_input = True")
        self.assertFalse(window.editor.isReadOnly())
        self.assertIsNone(window.review.proposal)

    def test_split_navigation_and_unicode_highlights(self):
        window = self.window
        gap = "# context\n" * 100
        source = 'def f():\n    x = "💡"\n' + gap + "    return x * 2\n"
        edited = source.replace("x =", "light =").replace("return x", "return light")
        window.editor.setPlainText(source)
        self.simulate(PLAN, {"code": edited}, APPROVE)
        review = window.review
        review.split.click()
        self.app.processEvents()
        review.next.click()
        self.assertGreater(review.left.firstVisibleBlock().blockNumber(), 0)
        self.assertEqual(
            review.left.firstVisibleBlock().blockNumber(),
            review.right.firstVisibleBlock().blockNumber(),
        )
        review.previous.click()
        self.assertEqual(review.left.firstVisibleBlock().blockNumber(), 0)
