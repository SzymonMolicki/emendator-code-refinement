"""Check the numbers and the printed table without a server."""

import io
import unittest

from emendator.diagnostics import Diagnostics, count_changes

SECOND = 1_000_000_000
REPLY = {
    "total_duration": 5 * SECOND,
    "load_duration": 1 * SECOND,
    "prompt_eval_count": 900,
    "eval_count": 100,
    "eval_duration": 2 * SECOND,
}


def printed(diagnostics):
    stream = io.StringIO()
    diagnostics.show(stream)
    return stream.getvalue()


class DiagnosticsTests(unittest.TestCase):
    def test_table_uses_the_numbers_from_ollama(self):
        diagnostics = Diagnostics()
        diagnostics.start("plan", "llama3.2:3b").measure(REPLY, 10_000)
        diagnostics.mark("ok")
        diagnostics.start("edit 1", "qwen2.5-coder:7b").measure(REPLY, 2_000)
        _, title, _, plan, edit, total = printed(diagnostics).splitlines()
        self.assertIn("Diagnostics", title)
        self.assertRegex(
            plan, r"^plan +llama3.2:3b +5.0 s +1.0 s +50 tok/s +900 +100 +10% +ok$"
        )
        self.assertRegex(edit, r"^edit 1 +qwen2.5-coder:7b +5.0 s .* 50% +failed$")
        self.assertEqual(total, "Total: 10.0 s, 2.0 s of it loading models")

    def test_missing_or_invalid_numbers_become_dashes(self):
        for reply in ({}, [], None, {"eval_count": -1, "total_duration": "5"}):
            with self.subTest(reply=reply):
                diagnostics = Diagnostics()
                diagnostics.start("plan", "llama3.2:3b").measure(reply, 4096)
                row = printed(diagnostics).splitlines()[3]
                self.assertRegex(row, r"^plan +llama3.2:3b( +-){6} +failed$")

    def test_nothing_is_printed_without_a_model_call(self):
        self.assertEqual(printed(Diagnostics()), "")

    def test_a_note_stays_on_one_line_without_control_characters(self):
        diagnostics = Diagnostics()
        diagnostics.start("plan", "llama3.2:3b")
        diagnostics.mark("ok", "Rename 'x'.\n\x1b[31mRed")
        lines = printed(diagnostics).splitlines()
        self.assertEqual(lines[-1], r"- plan: Rename 'x'.\n\x1b[31mRed")
        self.assertTrue(lines[-2].startswith("Total:"))

    def test_count_changes_counts_lines_like_git(self):
        self.assertEqual(
            count_changes("a\nb\n", "a\nb\n"), "lines added: 0, removed: 0"
        )
        self.assertEqual(
            count_changes("a\nb\n", "a\nc\n"), "lines added: 1, removed: 1"
        )
        self.assertEqual(count_changes("--x\n", "++x\n"), "lines added: 1, removed: 1")
