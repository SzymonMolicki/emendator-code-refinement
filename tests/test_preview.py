"""Write-free proposals, exclusive export and the GUI's pure diff model."""

import json
import os
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from emendator import EmendatorError
from emendator.diagnostics import Diagnostics
from emendator.files import MAX_SOURCE_BYTES, Snapshot, Source, write_new
from emendator.gui.diff import Diff
from emendator.languages import PYTHON
from emendator.workflow import propose

BEFORE = "def fee(price):\n    n = price / 2\n    return n + 1\n"
AFTER = BEFORE.replace("n =", "cost =").replace("return n", "return cost")


def reply(**fields):
    return {
        "done": True,
        "done_reason": "stop",
        "message": {"content": json.dumps(fields)},
    }


class PreviewTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(folder))
        self.enterContext(
            patch.dict(
                os.environ,
                OLLAMA_HOST="http://localhost:11434",
                EMENDATOR_CONTEXT_SIZE="16384",
            )
        )
        self.post = self.enterContext(patch("emendator.ollama._post"))
        self.post.side_effect = [
            reply(action="edit", instructions=["Rename the local variable."]),
            reply(code=AFTER),
            reply(decision="approve", feedback=""),
        ]

    def test_preview_keeps_the_loaded_snapshot(self):
        path = Path("folder with spaces/bill.py")
        path.parent.mkdir()
        raw = BEFORE.replace("\n", "\r\n").encode("utf-8-sig")
        path.write_bytes(raw)
        original = Snapshot.load(path, PYTHON)
        result = propose(original, PYTHON, Diagnostics())
        self.assertEqual(result.code, AFTER)
        self.assertEqual(result.raw, AFTER.replace("\n", "\r\n").encode("utf-8-sig"))
        self.assertEqual(path.read_bytes(), raw)
        backup = path.with_stem("bill_backup")
        self.assertFalse(backup.exists())
        self.assertEqual(result.apply(), backup)
        self.assertEqual(backup.read_bytes(), raw)
        self.assertEqual(path.read_bytes(), result.raw)

    def test_two_functions_share_a_single_read_only_preview(self):
        before = (
            BEFORE + "def check(value):\n    return True if value is None else False\n"
        )
        after = AFTER + "def check(value):\n    return value is None\n"
        original = Source.from_text(before, PYTHON)
        self.post.side_effect = [
            reply(action="edit", instructions=["Rename n.", "Simplify the condition."]),
            reply(code=after),
            reply(decision="approve", feedback=""),
        ]
        result = propose(original, PYTHON, Diagnostics())
        self.assertEqual(result.original.source, before)
        self.assertEqual(result.code, after)
        self.assertEqual(self.post.call_count, 3)
        self.assertEqual(list(Path.cwd().iterdir()), [])

    def test_preview_ignores_invalid_project_configuration(self):
        path = Path("bill.py")
        path.write_bytes(BEFORE.encode())
        Path("pyproject.toml").write_text("[broken")
        result = propose(Snapshot.load(path, PYTHON), PYTHON, Diagnostics())
        self.assertEqual(result.code, AFTER)
        self.assertEqual(path.read_bytes(), BEFORE.encode())

    def test_paste_is_in_memory_and_cannot_apply(self):
        original = Source.from_text(BEFORE, PYTHON)
        result = propose(original, PYTHON, Diagnostics())
        self.assertEqual(result.code, AFTER)
        with self.assertRaises(EmendatorError):
            result.apply()
        self.assertEqual(list(Path.cwd().iterdir()), [])

    def test_invalid_or_overflowing_paste_never_reaches_ollama(self):
        for text in (" ", "def broken(:", "#" * (MAX_SOURCE_BYTES + 1)):
            with self.assertRaises(EmendatorError):
                propose(Source.from_text(text, PYTHON), PYTHON, Diagnostics())
        self.post.assert_not_called()

    def test_export_is_exclusive_and_removes_incomplete_writes(self):
        target = Path("export.py")
        with (
            patch("emendator.files.os.fsync", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            write_new(target, b"example")
        self.assertFalse(target.exists())
        write_new(target, b"original")
        with self.assertRaises(FileExistsError):
            write_new(target, b"replacement")
        self.assertEqual(target.read_bytes(), b"original")

    def test_export_does_not_follow_links(self):
        target = Path("export.py")
        target.write_bytes(b"untouched")
        link = Path("link.py")
        try:
            link.symlink_to(target)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows did not grant permission to create symlinks.")
            raise
        with self.assertRaises(OSError):
            write_new(link, b"replacement")
        self.assertEqual(target.read_bytes(), b"untouched")


class DiffTests(unittest.TestCase):
    def test_line_numbers_highlights_and_alignment(self):
        diff = Diff("n = 1\nstay\nlast\n", "cost = 1\nnew\nstay\n")
        self.assertEqual((diff.added, diff.removed), (2, 2))
        self.assertEqual(diff.unified_starts, [0, 4])
        self.assertEqual(diff.split_starts, [0, 3])
        self.assertEqual([r.sign for r in diff.unified], ["-", "+", "+", "", "-"])
        self.assertEqual(diff.unified[1].spans, ((0, 4),))
        self.assertEqual([r.old for r in diff.left], [1, None, 2, 3])
        self.assertEqual([r.new for r in diff.right], [1, 2, 3, None])
        self.assertEqual(diff.left[2].text, diff.right[2].text)

    def test_unicode_and_blank_lines_round_trip(self):
        before, after = "# 🇵🇱\n\nx = 0", "# 🇵🇱\nvalue = 0"
        rows = Diff(before, after).unified
        self.assertEqual("\n".join(r.text for r in rows if r.old), before)
        self.assertEqual("\n".join(r.text for r in rows if r.new), after)
