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
        self.assertEqual(title, "Diagnostics (Read and Write count tokens)")
        self.assertRegex(
            plan, r"^plan +llama3.2:3b +5.0 s +1.0 s +50 tok/s +900 +100 +10% +ok$"
        )
        self.assertRegex(edit, r"^edit 1 +qwen2.5-coder:7b +5.0 s .* 50% +failed$")
        self.assertEqual(total, "Total: 10.0 s  Loading: 2.0 s")

    def test_missing_or_invalid_numbers_become_dashes(self):
        for reply in ({}, [], None, {"eval_count": -1, "total_duration": "5"}):
            with self.subTest(reply=reply):
                diagnostics = Diagnostics()
                diagnostics.start("plan", "llama3.2:3b").measure(reply, 4096)
                row = printed(diagnostics).splitlines()[3]
                self.assertRegex(row, r"^plan +llama3.2:3b( +-){6} +failed$")

    def test_nothing_is_printed_without_a_model_call(self):
        self.assertEqual(printed(Diagnostics()), "")

    def test_time_and_loading_are_independent(self):
        diagnostics = Diagnostics()
        plan = diagnostics.start("plan", "llama3.2:3b")
        plan.measure({"total_duration": SECOND}, 4096)
        self.assertEqual(plan.row()[2:4], ("1.0 s", "-"))
        edit = diagnostics.start("edit 1", "qwen2.5-coder:7b")
        edit.measure({"load_duration": 2 * SECOND}, 4096)
        self.assertEqual(edit.row()[2:4], ("-", "2.0 s"))
        self.assertIn(
            "Total: 1.0 s (partial)  Loading: 2.0 s (partial)", printed(diagnostics)
        )

    def test_zero_is_distinct_from_missing(self):
        diagnostics = Diagnostics()
        call = diagnostics.start("plan", "llama3.2:3b")
        call.measure(dict.fromkeys(REPLY, 0), 4096)
        self.assertEqual(call.row()[2:-1], ("0.0 s", "0.0 s", "-", "0", "0", "0%"))
        self.assertIn("Total: 0.0 s  Loading: 0.0 s", printed(diagnostics))

    def test_derived_metrics_need_their_inputs(self):
        for reply, speed, context in [
            ({"eval_count": 8, "eval_duration": SECOND}, "8 tok/s", "-"),
            ({"prompt_eval_count": 100, "eval_duration": SECOND}, "-", "-"),
            ({"prompt_eval_count": 100, "eval_count": 0}, "-", "10%"),
        ]:
            with self.subTest(reply=reply):
                call = Diagnostics().start("plan", "llama3.2:3b")
                call.measure(reply, 1000)
                self.assertEqual((call.row()[4], call.row()[7]), (speed, context))

    def test_untrusted_metrics_cannot_break_the_report(self):
        for value in (True, False, -1, 0.5, "invalid", 10**400):
            with self.subTest(value=value):
                diagnostics = Diagnostics()
                call = diagnostics.start("plan", "llama3.2:3b")
                call.measure(dict.fromkeys(REPLY, value), 4096)
                self.assertEqual(call.row()[2:-1], ("-",) * 6)
                self.assertIn("Total: -  Loading: -", printed(diagnostics))

    def test_change_notes_store_only_counts(self):
        diagnostics = Diagnostics()
        diagnostics.start("edit 1", "qwen2.5-coder:7b")
        diagnostics.record_changes("private\n", "private\x1b[31m\n")
        self.assertEqual(diagnostics.calls[0].note, "lines added: 1, removed: 1")
        self.assertNotIn("private", printed(diagnostics))

    def test_count_changes_handles_replacements_and_diff_prefixes(self):
        self.assertEqual(
            count_changes("a\nb\n", "a\nb\n"), "lines added: 0, removed: 0"
        )
        self.assertEqual(
            count_changes("a\nb\n", "a\nc\n"), "lines added: 1, removed: 1"
        )
        self.assertEqual(count_changes("--x\n", "++x\n"), "lines added: 1, removed: 1")
