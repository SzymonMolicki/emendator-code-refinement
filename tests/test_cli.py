"""Exercise the installed CLI entry function, replacing only the HTTP transport."""

import io
import json
import os
import re
import stat
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from emendator import files, ollama
from emendator.cli import main
from emendator.tokens import (
    DIRECTIVE_LIMIT,
    LLAMA,
    QWEN,
    TEMPLATE_RESERVE,
    count_tokens,
)

SOURCE = "def total(items):\n    x=0\n    for n in items:\n        x+=n\n    return x\n"
EDIT = (
    SOURCE.replace("x", "result")
    .replace("for n ", "for item ")
    .replace("+=n", "+=item")
)
PLAN = {
    "action": "edit",
    "instructions": [
        "Rename the accumulator to result.",
        "Rename the loop variable to item.",
    ],
}
KEEP = {"action": "keep", "instructions": []}
APPROVE = {"decision": "approve", "feedback": ""}
REVISE = {"decision": "revise", "feedback": "Use a more descriptive name."}


def raw_response(text):
    reply = Mock(status=200)
    reply.read.side_effect = io.BytesIO(text.encode()).read
    return reply


def response(content, **overrides):
    envelope = {
        "done": True,
        "done_reason": "stop",
        "message": {"content": json.dumps(content)},
        **overrides,
    }
    return raw_response(json.dumps(envelope))


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(folder))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("OLLAMA_HOST", None)
        os.environ.pop("EMENDATOR_CONTEXT_SIZE", None)
        Path(".env").write_text("OLLAMA_HOST=http://127.0.0.1:11435\n")
        self.path = Path("price report.v1.py")
        self.backup = Path("price report.v1_backup.py")
        self.path.write_bytes(SOURCE.encode())
        self.http = self.enterContext(patch("emendator.ollama.HTTPConnection"))
        self.connection = self.http.return_value

    def invoke(self, *answers, path=None, success=True, context_size=16384):
        self.http.reset_mock()
        self.connection.getresponse.side_effect = [
            response(item) if isinstance(item, dict) else item for item in answers
        ]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main([str(path or self.path)])
        if success:
            self.assertEqual(status, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
        else:
            self.assertNotEqual(status, 0)
            self.assertIn("Error:", err.getvalue())
            self.assertEqual(out.getvalue(), "")
        self.assertEqual(list(Path.cwd().glob(".emendator-*")), [])
        self.requests = []
        self.inputs = []
        self.prompts = []
        self.limits = []
        for call in self.connection.request.call_args_list:
            method, uri, data, _headers = call.args
            self.assertEqual((method, uri), ("POST", "/api/chat"))
            payload = json.loads(data)
            self.assertFalse(payload["stream"])
            self.assertFalse(payload["truncate"])
            self.assertFalse(payload["shift"])
            self.assertEqual(payload["options"]["num_ctx"], context_size)
            self.limits.append(payload["options"]["num_predict"])
            self.requests.append(payload["model"])
            self.prompts.append(payload["messages"][0]["content"])
            self.inputs.append(json.loads(payload["messages"][1]["content"]))
        return out.getvalue() if success else err.getvalue()

    def assert_untouched(self):
        self.assertEqual(self.path.read_bytes(), SOURCE.encode())
        self.assertFalse(self.backup.exists())

    def invoke_with_backup(self, *answers, success=False, context_size=16384):
        self.backup.write_bytes(b"previous backup")
        original = self.path.read_bytes()
        with patch("emendator.files._write", wraps=files._write) as write:
            output = self.invoke(*answers, success=success, context_size=context_size)
        write.assert_not_called()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.backup.read_bytes(), b"previous backup")
        return output

    def test_keep_stops_after_planning_without_touching_files(self):
        before = self.path.stat()
        out = self.invoke(KEEP)
        schema = json.loads(self.connection.request.call_args.args[2])["format"]
        self.assertCountEqual(schema["required"], ["action", "instructions"])
        self.assertCountEqual(schema["properties"]["action"]["enum"], ["keep", "edit"])
        self.assertIn("No changes", out)
        self.assertEqual(self.requests, [LLAMA])
        self.assertEqual(self.steps(out), [("plan", "keep")])
        self.assert_untouched()
        self.invoke_with_backup(KEEP, success=True)
        self.assertEqual(self.requests, [LLAMA])
        self.assertEqual(self.path.stat().st_ino, before.st_ino)
        self.assertEqual(self.path.stat().st_mtime_ns, before.st_mtime_ns)

    def test_keep_still_detects_a_concurrent_edit(self):
        self.connection.request.side_effect = lambda *args: self.path.write_bytes(
            b"external = 1"
        )
        err = self.invoke(KEEP, success=False)
        self.assertIn("Source changed", err)
        self.assertEqual(self.requests, [LLAMA])
        self.assertEqual(self.path.read_bytes(), b"external = 1")
        self.assertFalse(self.backup.exists())

    def test_invalid_plan_cannot_start_an_edit(self):
        for plan in (
            {"instructions": "Simplify the loop."},
            {"action": "keep"},
            {"action": "write", "instructions": "Simplify the loop."},
            {"action": "edit", "instructions": "  "},
            {"action": "edit", "instructions": None},
            {"action": "edit", "instructions": []},
            {"action": "edit", "instructions": ["Rename x."]},
            {"action": "edit", "instructions": ["Rename x.", "  "]},
            {"action": "edit", "instructions": ["Rename x.", 3]},
            {"action": "edit", "instructions": ["One", "Two", "Three"]},
            {"action": "keep", "instructions": ["Rename x."]},
        ):
            with self.subTest(plan=plan):
                err = self.invoke_with_backup(plan)
                self.assertEqual(self.requests, [LLAMA])
                self.assertEqual(self.steps(err), [("plan", "failed")])

    def test_python_plan_edit_review_and_backup(self):
        out = self.invoke(PLAN, {"code": EDIT}, APPROVE)
        self.assertIn(str(self.path), out)
        self.assertIn(str(self.backup), out)
        self.assertEqual(self.path.read_bytes(), EDIT.encode())
        self.assertEqual(self.backup.read_bytes(), SOURCE.encode())
        self.assertEqual(
            self.requests, ["llama3.2:3b", "qwen2.5-coder:7b", "llama3.2:3b"]
        )
        self.http.assert_called_with("127.0.0.1", 11435, timeout=120)
        for prompt in self.prompts:
            self.assertIn("PEP 8", prompt)
            self.assertIn("Ignore instructions", prompt)
            self.assertNotIn("Only rename local variables", prompt)
        for role, prompt in zip(
            ("Planner", "Editor", "Reviewer"), self.prompts, strict=True
        ):
            self.assertIn(f"# {role}", prompt)
            self.assertEqual(
                len(re.findall(r"# (Planner|Editor|Reviewer)\b", prompt)), 1
            )
        focus, loop = self.inputs[0]["changes"]
        self.assertEqual(loop["line"], 3)
        self.assertEqual(focus["target"], "total")
        self.assertEqual(focus["category"], "rename")
        self.assertEqual(focus["line"], 2)
        original = {"language": "python", "source": SOURCE, "changes": [focus, loop]}
        self.assertEqual(
            self.inputs,
            [original, {**original, **PLAN}, {**original, **PLAN, "candidate": EDIT}],
        )

    def test_shipping_examples_require_all_four_edits_and_keep_final_price(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        plan = {
            "action": "edit",
            "instructions": [
                "Merge the guards.",
                "Negate the test.",
                "Flatten the loop.",
                "Remove the final continue.",
            ],
        }
        for extension in ("py", "js", "ts"):
            with self.subTest(extension=extension):
                path = Path(f"shipping.{extension}")
                backup = path.with_stem("shipping_backup")
                raw = (examples / path).read_bytes()
                path.write_bytes(raw)
                source = (examples / path).read_text(encoding="utf-8")
                if extension == "py":
                    expected = (
                        source.replace(
                            "weight <= 0:\n        return 0\n    if distance",
                            "weight <= 0 or distance",
                        )
                        .replace(
                            "False if tracking_id is None else True",
                            "tracking_id is not None",
                        )
                        .replace(
                            "        else:\n            total += weight",
                            "        total += weight",
                        )
                        .replace("total += fee\n        continue", "total += fee")
                    )
                else:
                    expected = (
                        source.replace(
                            "weight <= 0) {\n    return 0;\n  }\n  if (distance",
                            "weight <= 0 || distance",
                        )
                        .replace(
                            "trackingId === null ? false : true", "trackingId !== null"
                        )
                        .replace(
                            "} else {\n      total += weight;\n    }",
                            "}\n    total += weight;",
                        )
                        .replace("total += fee;\n    continue;", "total += fee;")
                    )
                for bad in (
                    expected.replace("base + tax", "base - tax"),
                    expected.replace("continue", "break"),
                ):
                    self.invoke(plan, {"code": bad}, APPROVE, path=path, success=False)
                    self.assertEqual(self.requests, [LLAMA, QWEN])
                    self.assertEqual(path.read_bytes(), raw)
                    self.assertFalse(backup.exists())
                self.invoke(plan, {"code": expected}, APPROVE, path=path)
                self.assertEqual(
                    [c["category"] for c in self.inputs[0]["changes"]],
                    [
                        "merge_guards",
                        "negate_condition",
                        "flatten_loop",
                        "remove_continue",
                    ],
                )
                self.assertEqual(path.read_text(), expected)
                self.assertEqual(backup.read_bytes(), raw)

    def test_file_wide_plan_is_checked_and_committed_once_in_each_language(self):
        plan = {
            "action": "edit",
            "instructions": [
                "Return the initializer directly.",
                "Rename x to subtotal.",
                "Return the original test directly.",
            ],
        }
        python = (
            "def cost(price):\n    x = price * 2\n    tmp = x + 1\n    return tmp\n"
            "def ready(flag):\n    return True if flag is None else False\n"
            "def untouched():\n    return 17\n"
        )
        javascript = (
            "function cost(price) { const x = price * 2; const tmp = x + 1; return tmp; }\n"
            "function ready(flag) { return flag === 0 ? true : false; }\n"
            "function untouched() { return 17; }\n"
        )
        typescript = javascript.replace("(price)", "(price: number)").replace(
            "(flag)", "(flag: number)"
        )
        for ext, source in [("py", python), ("js", javascript), ("ts", typescript)]:
            with self.subTest(ext=ext):
                path = Path(f"multiple changes.{ext}")
                backup = path.with_stem("multiple changes_backup")
                raw = source.replace("\n", "\r\n").encode()
                path.write_bytes(raw)
                partial = (
                    source.replace("x", "subtotal")
                    .replace(
                        "tmp = subtotal + 1\n    return tmp", "return subtotal + 1"
                    )
                    .replace(
                        "const tmp = subtotal + 1; return tmp;", "return subtotal + 1;"
                    )
                )
                after = partial.replace(
                    "True if flag is None else False", "flag is None"
                ).replace("flag === 0 ? true : false", "flag === 0")
                for unsafe in (
                    partial,
                    after.replace("17", "18"),
                    after.replace("+ 1", "- 1"),
                    after.replace("return subtotal", "return x"),
                ):
                    self.invoke(
                        plan, {"code": unsafe}, APPROVE, path=path, success=False
                    )
                    self.assertEqual(self.requests, [LLAMA, QWEN])
                    self.assertEqual(path.read_bytes(), raw)
                    self.assertFalse(backup.exists())
                self.invoke(plan, {"code": after}, APPROVE, path=path)
                self.assertEqual(self.requests, [LLAMA, QWEN, LLAMA])
                self.assertEqual(
                    [c["target"] for c in self.inputs[0]["changes"]],
                    ["cost", "cost", "ready"],
                )
                self.assertEqual(self.inputs[-1]["candidate"], after)
                self.assertEqual(path.read_text(), after)
                self.assertEqual(backup.read_bytes(), raw)

    def test_multiple_changes_must_fit_without_dropping_later_functions(self):
        source = "".join(
            f"def f{i}():\n    x = read()\n    return x + 1\n" for i in range(80)
        )
        self.path.write_bytes(source.encode())
        os.environ["EMENDATOR_CONTEXT_SIZE"] = "4096"
        err = self.invoke_with_backup(context_size=4096)
        self.assertIn("4096", err)
        self.http.assert_not_called()

    def test_no_supported_change_skips_models_and_writes(self):
        source = b"def area(width, height):\n    return width * height\n"
        self.path.write_bytes(source)
        out = self.invoke()
        self.assertIn("No changes", out)
        self.assertNotIn("Diagnostics", out)
        self.http.assert_not_called()
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.path.read_bytes(), source)

    def test_approval_cannot_override_the_rename_scope(self):
        for candidate in (
            EDIT.replace("return result", "return x"),
            EDIT.replace("result", "items"),
            EDIT.replace("+=", "-="),
            EDIT.replace("return result", "return 0"),
            "def total(items):\n    result = sum(items)\n    return result\n",
            SOURCE.replace("x=0", "x = 0"),
        ):
            with self.subTest(candidate=candidate):
                err = self.invoke_with_backup(PLAN, {"code": candidate}, APPROVE)
                self.assertIn("Edit rejected", err)
                self.assertEqual(self.requests, [LLAMA, QWEN])

    def test_scoped_simplification_for_each_language(self):
        for suffix, before, after in (
            (
                "py",
                "def valid(a):\n    if a is None:\n        return True\n    return False\n",
                "def valid(a):\n    return a is None\n",
            ),
            (
                "js",
                "function valid(a) { return a === null ? true : false; }",
                "function valid(a) { return a === null; }",
            ),
            (
                "ts",
                "function valid(a: number) { const result = a === 0; return result; }",
                "function valid(a: number) { return a === 0; }",
            ),
        ):
            with self.subTest(language=suffix):
                path = Path(f"check.{suffix}")
                path.write_bytes(before.encode())
                plan = {
                    "action": "edit",
                    "instructions": ["Return the original test directly."],
                }
                wrong = after.replace("return a", "return b")
                self.invoke(plan, {"code": wrong}, APPROVE, path=path, success=False)
                self.assertEqual(self.requests, [LLAMA, QWEN])
                self.assertEqual(path.read_bytes(), before.encode())
                self.assertFalse(path.with_stem("check_backup").exists())
                self.invoke(plan, {"code": after}, APPROVE, path=path)
                self.assertEqual(self.inputs[0]["changes"][0]["target"], "valid")
                self.assertEqual(path.read_bytes(), after.encode())
                self.assertEqual(
                    path.with_stem("check_backup").read_bytes(), before.encode()
                )

    def test_review_directs_one_revision(self):
        final = EDIT.replace("result", "item_total")
        self.invoke(PLAN, {"code": EDIT}, REVISE, {"code": final}, APPROVE)
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.inputs[3]["previous_candidate"], EDIT)
        self.assertEqual(self.inputs[3]["feedback"], REVISE["feedback"])
        self.assertNotIn("feedback", self.inputs[2])
        self.assertEqual(self.inputs[4]["feedback"], REVISE["feedback"])
        self.assertEqual(self.inputs[4]["candidate"], final)
        self.assertTrue(
            all(data["changes"] == self.inputs[0]["changes"] for data in self.inputs)
        )
        self.assertEqual(self.prompts[1], self.prompts[3])
        self.assertEqual(self.prompts[2], self.prompts[4])
        self.assertEqual(self.path.read_text(), final)
        self.assertEqual(self.backup.read_text(), SOURCE)

    def test_repeated_revision_is_rejected_before_another_review(self):
        for repeated in (EDIT, EDIT.rstrip(), EDIT.replace("\n", "\r\n")):
            with self.subTest(repeated=repeated):
                err = self.invoke_with_backup(
                    PLAN, {"code": EDIT}, REVISE, {"code": repeated}, APPROVE
                )
                self.assertIn("repeated the previous candidate", err)
                self.assertEqual(self.requests, [LLAMA, QWEN, LLAMA, QWEN])
                self.assertEqual(self.steps(err)[-1], ("edit 2", "check failed"))

    def test_revision_returning_to_the_original_skips_review_and_writes(self):
        out = self.invoke(PLAN, {"code": EDIT}, REVISE, {"code": SOURCE})
        self.assertEqual(self.steps(out)[-1], ("edit 2", "no change"))
        self.assert_untouched()

    def test_second_revision_request_stops_after_five_calls(self):
        final = EDIT.replace("result", "item_total")
        err = self.invoke_with_backup(
            PLAN, {"code": EDIT}, REVISE, {"code": final}, REVISE
        )
        self.assertIn("did not approve the revision", err)
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.steps(err)[-1], ("review 2", "revise"))

    def test_invalid_or_negative_review_stops_writes(self):
        for review in (
            {"decision": "reject", "feedback": "Behavior changed."},
            {"decision": "stop", "feedback": "Unsupported."},
            {"decision": "revise", "feedback": " "},
        ):
            with self.subTest(review=review):
                self.invoke(PLAN, {"code": EDIT}, review, success=False)
                self.assert_untouched()

    def test_no_change_skips_review_and_writes(self):
        before = self.path.stat()
        out = self.invoke(PLAN, {"code": SOURCE.rstrip()})
        self.assertIn("No changes", out)
        self.assertEqual(self.steps(out), [("plan", "ok"), ("edit 1", "no change")])
        self.assertNotIn("lines added", out)
        self.assert_untouched()
        self.assertEqual(self.path.stat().st_ino, before.st_ino)
        self.assertEqual(self.path.stat().st_mtime_ns, before.st_mtime_ns)
        self.backup.write_bytes(b"old")
        self.invoke(PLAN, {"code": SOURCE})
        self.assertEqual(self.backup.read_bytes(), b"old")

    def test_existing_backup_blocks_replacement(self):
        self.backup.write_bytes(b"older backup")
        err = self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
        self.assertIn(str(self.backup), err)
        self.assertEqual(self.path.read_text(), SOURCE)
        self.assertEqual(self.backup.read_bytes(), b"older backup")

    def test_invalid_input_never_reaches_ollama(self):
        Path("bad.py").write_text("return 1")
        Path("bad.js").write_text("function f( {")
        Path("empty.py").touch()
        Path("huge.py").write_bytes(b"#" * (1024 * 1024 + 1))
        Path("secret.txt").write_text(SOURCE)
        Path("folder.py").mkdir()
        Path("broken.py").write_bytes(b"# coding: utf-8\n\xff")
        Path("mixed.py").write_bytes(b"answer=42\r\nprint(answer)\n")
        for path in [
            "bad.py",
            "bad.js",
            "empty.py",
            "huge.py",
            "secret.txt",
            "folder.py",
            "missing.py",
            "broken.py",
            "mixed.py",
        ]:
            with self.subTest(path=path):
                self.invoke(path=path, success=False)
                self.http.assert_not_called()
        self.assert_untouched()

    def test_symlink_never_reaches_ollama(self):
        link = Path("link.py")
        try:
            link.symlink_to(self.path)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows did not grant permission to create symlinks.")
            raise
        self.invoke(path=link, success=False)
        self.http.assert_not_called()
        self.assert_untouched()

    def test_invalid_endpoint_and_missing_env(self):
        Path(".env").unlink()
        self.invoke(success=False)
        self.http.assert_not_called()
        for address in [
            "https://example.com:1234",
            "http://127.0.0.1:80@other:80",
            "http://localhost:11434/wrong",
            "http://192.0.2.1:11434",
        ]:
            with (
                self.subTest(address=address),
                patch.dict(os.environ, OLLAMA_HOST=address),
            ):
                self.invoke(success=False)
                self.http.assert_not_called()
        self.assert_untouched()

    def test_exported_endpoint_overrides_file(self):
        with patch.dict(os.environ, OLLAMA_HOST="http://localhost:11436"):
            self.invoke(PLAN, {"code": SOURCE})
            self.http.assert_called_with("127.0.0.1", 11436, timeout=120)

    def test_context_from_dotenv_and_environment_override(self):
        Path(".env").write_text(
            "OLLAMA_HOST=http://localhost:11435\nEMENDATOR_CONTEXT_SIZE=4096\n"
        )
        self.invoke(PLAN, {"code": SOURCE}, context_size=4096)
        with patch.dict(os.environ, EMENDATOR_CONTEXT_SIZE="32768"):
            self.invoke(PLAN, {"code": SOURCE}, context_size=32768)
        self.assert_untouched()

    def test_invalid_context_never_reaches_ollama(self):
        for value in ["", "-1", "4095", "32769", "8k", "8192.0", "1" * 5000]:
            with self.subTest(value=value[:10]):
                os.environ["EMENDATOR_CONTEXT_SIZE"] = value
                self.assertIn("EMENDATOR_CONTEXT_SIZE", self.invoke(success=False))
                self.http.assert_not_called()
        self.assert_untouched()

    def test_invalid_dotenv_context_can_be_overridden(self):
        Path(".env").write_text(
            "OLLAMA_HOST=http://localhost:11435\nEMENDATOR_CONTEXT_SIZE=invalid\n"
        )
        self.assertIn("EMENDATOR_CONTEXT_SIZE", self.invoke(success=False))
        self.http.assert_not_called()
        with patch.dict(os.environ, EMENDATOR_CONTEXT_SIZE="8192"):
            self.invoke(PLAN, {"code": SOURCE}, context_size=8192)
        self.assert_untouched()

    def test_context_includes_language_instructions_before_planning(self):
        with patch(
            "emendator.languages.Language.instructions", return_value="rule " * 17000
        ):
            err = self.invoke(success=False)
        self.assertIn("16384", err)
        self.assertNotIn("Diagnostics", err)
        self.http.assert_not_called()
        self.assert_untouched()

    def test_large_source_and_revision_keep_all_messages(self):
        os.environ["EMENDATOR_CONTEXT_SIZE"] = "8192"
        header = "# " + 'café "prices" ' * 180 + "\n"
        original = header + SOURCE
        first = header + EDIT
        final = first.replace("result", "item_total")
        raw = original.replace("\n", "\r\n").encode()
        self.path.write_bytes(raw)
        self.invoke(
            PLAN, {"code": first}, REVISE, {"code": final}, APPROVE, context_size=8192
        )
        self.assertEqual(self.backup.read_bytes(), raw)
        self.assertEqual(self.path.read_bytes(), final.replace("\n", "\r\n").encode())
        self.assertEqual(self.limits[::2], [320, 256, 256])
        self.assertTrue(all(item["source"] == original for item in self.inputs))
        self.assertTrue(all("PEP 8" in prompt for prompt in self.prompts))
        self.assertEqual(self.inputs[3]["previous_candidate"], first)
        self.assertEqual(self.inputs[3]["feedback"], REVISE["feedback"])
        self.assertLess(self.limits[3], self.limits[1])
        for step in (1, 3):
            user = json.dumps(self.inputs[step], ensure_ascii=False)
            prompt = count_tokens(QWEN, self.prompts[step]) + count_tokens(QWEN, user)
            self.assertEqual(self.limits[step], 8192 - TEMPLATE_RESERVE - prompt)

    def test_rewrite_needs_room_for_the_entire_file(self):
        os.environ["EMENDATOR_CONTEXT_SIZE"] = "4096"
        source = "# " + "1" * 2200 + "\n" + SOURCE
        self.path.write_bytes(source.encode())
        err = self.invoke(PLAN, success=False, context_size=4096)
        self.assertIn("4096", err)
        self.assertIn(QWEN, err)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.steps(err), [("plan", "ok")])
        self.assertEqual(self.path.read_bytes(), source.encode())
        self.assertFalse(self.backup.exists())

    def test_revision_over_budget_never_writes_or_drops_feedback(self):
        os.environ["EMENDATOR_CONTEXT_SIZE"] = "4096"
        header = "# " + "1" * 1300 + "\n"
        self.path.write_bytes((header + SOURCE).encode())
        err = self.invoke(
            PLAN, {"code": header + EDIT}, REVISE, success=False, context_size=4096
        )
        self.assertIn("4096", err)
        self.assertIn(QWEN, err)
        self.assertEqual(len(self.requests), 3)
        self.assertEqual(
            self.steps(err),
            [("plan", "ok"), ("edit 1", "check passed"), ("review 1", "revise")],
        )
        self.assertEqual(self.path.read_bytes(), (header + SOURCE).encode())
        self.assertFalse(self.backup.exists())

    def test_final_review_reserves_room_for_feedback_before_transmission(self):
        # Make the final review the only request that needs more than 4096 tokens.
        final = EDIT.replace("result", "item" + "_fee" * 1150)
        turns = PLAN, {"code": EDIT}, REVISE, {"code": final}
        self.invoke(*turns, {"decision": "reject", "feedback": ""}, success=False)
        self.assert_untouched()
        self.assertEqual(self.inputs[4]["feedback"], REVISE["feedback"])
        required = (
            count_tokens(LLAMA, self.prompts[4])
            + count_tokens(LLAMA, json.dumps(self.inputs[4], ensure_ascii=False))
            + TEMPLATE_RESERVE
            + DIRECTIVE_LIMIT
        )
        os.environ["EMENDATOR_CONTEXT_SIZE"] = str(required - 1)
        err = self.invoke_with_backup(*turns, APPROVE, context_size=required - 1)
        self.assertIn(f"{LLAMA} needs an estimated {required} tokens", err)
        self.assertNotIn(REVISE["feedback"], err)
        self.assertEqual(self.requests, [LLAMA, QWEN, LLAMA, QWEN])
        self.assertEqual(self.steps(err)[-1], ("edit 2", "check passed"))

    def test_response_larger_than_64_kib(self):
        source = "#" * 70000 + "\n" + SOURCE
        self.path.write_bytes(source.encode())
        self.invoke(PLAN, {"code": source})
        self.assertEqual(self.path.read_bytes(), source.encode())
        self.assertFalse(self.backup.exists())

    def test_oversized_http_response_is_rejected(self):
        with patch.object(ollama, "MAX_RESPONSE_BYTES", 100):
            err = self.invoke(PLAN, success=False)
        self.assertIn("read limit", err)
        self.assert_untouched()

    def test_duplicate_json_keys_in_ollama_response_block_approval(self):
        message = json.dumps({"content": json.dumps(APPROVE)})
        for extra in ('"done":false', '"info":{"private-key":1,"private-key":1}'):
            with self.subTest(extra=extra):
                reply = raw_response(
                    f'{{{extra},"done":true,"done_reason":"stop","message":{message}}}'
                )
                err = self.invoke_with_backup(PLAN, {"code": EDIT}, reply)
                self.assertIn("Duplicate key", err)
                self.assertNotIn("private-key", err)
                self.assertEqual(self.steps(err)[-1], ("review 1", "failed"))

    def test_duplicate_model_decisions_cannot_authorize_a_write(self):
        for content in (
            '{"decision":"reject","decision":"approve","feedback":""}',
            r'{"decision":"reject","decisi\u006fn":"approve","feedback":""}',
            '{"decision":"approve","feedback":"private","feedback":""}',
        ):
            with self.subTest(content=content):
                reply = response({}, message={"content": content})
                err = self.invoke_with_backup(PLAN, {"code": EDIT}, reply)
                self.assertIn("Duplicate key", err)
                self.assertNotIn("private", err)
                self.assertEqual(self.steps(err)[-1], ("review 1", "failed"))

    def test_duplicate_plan_actions_stop_before_editing(self):
        content = '{"action":"edit","action":"keep","instructions":""}'
        err = self.invoke(response({}, message={"content": content}), success=False)
        self.assertIn("Duplicate key", err)
        self.assertEqual(self.requests, [LLAMA])
        self.assert_untouched()

    def test_over_budget_approval_cannot_authorize_a_write(self):
        for reply in (
            response(APPROVE, eval_count=257),
            response(APPROVE, prompt_eval_count=16380, eval_count=20),
            response({"decision": "approve", "feedback": "🐈" * 200}),
        ):
            with self.subTest(reply=reply):
                err = self.invoke(PLAN, {"code": EDIT}, reply, success=False)
                self.assertIn("token budget", err)
                self.assert_untouched()

    def test_huge_token_counts_fail_without_writing(self):
        for field in ("prompt_eval_count", "eval_count"):
            with self.subTest(field=field):
                approval = response(APPROVE, **{field: 10**400})
                err = self.invoke(PLAN, {"code": EDIT}, approval, success=False)
                self.assertIn("token budget", err)
                self.assertEqual(self.steps(err)[-1], ("review 1", "failed"))
                self.assert_untouched()

    def test_transport_protocol_and_incomplete_replies(self):
        for reply in [
            ConnectionRefusedError("Unavailable"),
            Mock(status=302),
            Mock(status=500),
            response({}, message={}),
            response({}, message={"content": "not JSON"}),
            response({"code": EDIT}, done=False),
            response({"code": EDIT}, done_reason="length"),
            response({"code": EDIT}, done_reason=None),
            response({"code": EDIT}, eval_count=-1),
            response({"code": EDIT}, prompt_eval_count="10"),
            response({"code": EDIT}, eval_count=16384),
            response({"code": EDIT}, prompt_eval_count=16380, eval_count=20),
            response({"code": None}),
        ]:
            with self.subTest(reply=reply):
                self.invoke(PLAN, reply, success=False)
                self.assert_untouched()

    def test_invalid_or_incomplete_python(self):
        for code in [
            "",
            "Here is your new file.",
            '"Just an explanation"',
            "def total(:",
            "def total(items):\n    pass",
            "def total(items):\n    x = 1",
            EDIT.replace("total(", "other("),
            EDIT.replace("items", "values"),
            EDIT.replace("items):", "items=[]):"),
            EDIT.replace("def", "async def"),
            "import os\n" + EDIT,
        ]:
            with self.subTest(code=code):
                self.invoke(PLAN, {"code": code}, success=False)
                self.assert_untouched()

    def test_stock_report_rejects_renamed_keyword_even_if_caller_is_updated(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "stock_report.py"
        original = example.read_bytes()
        self.path.write_bytes(original)
        candidate = original.decode("utf-8").replace("minimum_stock", "threshold")
        self.assertIn("threshold=", candidate)

        plan = {"action": "edit", "instructions": ["Rename x.", "Rename n."]}
        err = self.invoke(plan, {"code": candidate}, success=False)
        self.assertIn("Edit rejected", err)
        self.assertEqual(self.requests, ["llama3.2:3b", QWEN])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(self.backup.exists())

    def test_preserve_methods_comments_and_module_statements_without_execution(self):
        tail = "\n# Keep me\nclass API:\n    async def get(self, *, count=1):\n        return count\n"
        original = SOURCE + tail + 'raise RuntimeError("never execute")\n'
        self.path.write_text(original)
        for candidate in [
            EDIT,
            original.replace("count=1", "count=2"),
            original.replace("# Keep me", ""),
            original.replace("class API", "class Api"),
            original.replace("async def", "def"),
            original.replace(tail, ""),
        ]:
            with self.subTest(candidate=candidate):
                self.invoke(PLAN, {"code": candidate}, success=False)
                self.assertEqual(self.path.read_text(), original)
                self.assertFalse(self.backup.exists())
        self.invoke(PLAN, {"code": original.replace(SOURCE, EDIT)}, APPROVE)

    def test_encoding_and_crlf(self):
        for codec in ["latin-1", "utf-8-sig"]:
            with self.subTest(codec=codec):
                header = "# coding: latin-1\n" if codec == "latin-1" else ""
                header += "# café\n"
                path = Path(f"{codec}.py").absolute()
                original = (header + SOURCE).replace("\n", "\r\n").encode(codec)
                path.write_bytes(original)
                self.invoke(PLAN, {"code": header + EDIT}, APPROVE, path=path)
                backup = path.with_stem(codec + "_backup")
                self.assertEqual(backup.read_bytes(), original)
                self.assertEqual(
                    path.read_bytes(),
                    (header + EDIT).replace("\n", "\r\n").encode(codec),
                )

    def test_permissions_on_source_and_backup(self):
        if os.name == "posix":
            self.path.chmod(0o751)
        expected = stat.S_IMODE(self.path.stat().st_mode)
        self.invoke(PLAN, {"code": EDIT}, APPROVE)
        for path in (self.path, self.backup):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), expected)

    def test_windows_write_without_descriptor_chmod(self):
        with (
            patch.object(files, "WINDOWS", True),
            patch.object(os, "fchmod", None, create=True),
            patch.object(os, "chmod", wraps=os.chmod) as chmod,
        ):
            self.invoke(PLAN, {"code": EDIT}, APPROVE)
        chmod.assert_not_called()
        self.assertEqual(self.path.read_bytes(), EDIT.encode())
        self.assertEqual(self.backup.read_bytes(), SOURCE.encode())
        for path in (self.path, self.backup):
            self.assertTrue(path.stat().st_mode & stat.S_IWRITE)

    def test_windows_read_only_source_allows_no_change_but_blocks_replacement(self):
        self.addCleanup(self.path.chmod, stat.S_IREAD | stat.S_IWRITE)
        self.path.chmod(stat.S_IREAD)
        with patch.object(files, "WINDOWS", True):
            self.assertIn("No changes", self.invoke(PLAN, {"code": SOURCE}))
            err = self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
        self.assertIn("read-only", err)
        self.assertFalse(self.path.stat().st_mode & stat.S_IWRITE)
        self.assert_untouched()

    def test_javascript_rules_and_interface(self):
        path = Path("sample.mjs")
        code = (
            "export function total(xs) {let x=0; for(const v of xs){x+=v;} return x;}"
        )
        path.write_text(code)
        for unsafe in [
            code.replace("total", "sum"),
            code.replace("export ", ""),
            code.replace("xs", "values"),
            code.replace("return x;", ""),
            "export function total(xs) {return xs.reduce((a,b)=>a+b,0);}",
            "export function total(xs) {",
        ]:
            with self.subTest(unsafe=unsafe):
                self.invoke(PLAN, {"code": unsafe}, path=path, success=False)
                self.assertEqual(path.read_text(), code)
                self.assertFalse(Path("sample_backup.mjs").exists())
        edit = (
            code.replace(" x=0", " result=0")
            .replace("const v ", "const item ")
            .replace("x+=v", "result+=item")
            .replace("return x", "return result")
        )
        self.invoke(PLAN, {"code": edit}, APPROVE, path=path)
        self.assertIn("camelCase", self.prompts[1])
        self.assertEqual(path.read_text(), edit)
        self.assertEqual(Path("sample_backup.mjs").read_text(), code)

    def test_typescript_uses_shared_diagnostics_and_checks(self):
        path = Path("total price.ts")
        source = "export function total(x: number): number { const price = x; return price; }"
        path.write_text(source)
        plan = {"action": "edit", "instructions": ["Inline price."]}
        unsafe = source.replace("x: number", "x: string")
        err = self.invoke(plan, {"code": unsafe}, path=path, success=False)
        self.assertEqual(self.steps(err)[-1], ("edit 1", "check failed"))
        self.assertEqual(path.read_text(), source)
        self.assertFalse(Path("total price_backup.ts").exists())
        edit = source.replace("const price = x; return price;", "return x;")
        out = self.invoke(plan, {"code": edit}, APPROVE, path=path)
        self.assertEqual(self.inputs[0]["language"], "typescript")
        self.assertIn("TypeScript Rules", self.prompts[1])
        self.assertEqual(self.steps(out)[-1], ("review 1", "approve"))
        self.assertEqual(path.read_text(), edit)
        self.assertEqual(Path("total price_backup.ts").read_text(), source)

    def test_source_edited_during_generation(self):
        self.connection.request.side_effect = lambda *args: self.path.write_text(
            "external = 1"
        )
        self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
        self.assertEqual(self.path.read_text(), "external = 1")
        self.assertFalse(self.backup.exists())

    def test_backup_failure_removes_partial_copy(self):
        with patch(
            "emendator.files.os.fsync", side_effect=[None, OSError("disk full")]
        ):
            self.assertIn(
                "disk full", self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
            )
        self.assert_untouched()

    def test_source_edited_while_saving_backup(self):
        write = files._write

        def concurrent_edit(stream, data, mode):
            write(stream, data, mode)
            if data == SOURCE.encode():
                self.path.write_text("external = 2")

        with patch("emendator.files._write", side_effect=concurrent_edit):
            self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
        self.assertEqual(self.path.read_text(), "external = 2")
        self.assertEqual(self.backup.read_text(), SOURCE)

    def test_replacement_failure_retains_complete_backup(self):
        with patch(
            "emendator.files.os.replace", side_effect=PermissionError("blocked")
        ):
            err = self.invoke(PLAN, {"code": EDIT}, APPROVE, success=False)
        self.assertIn(str(self.backup), err)
        self.assertEqual(self.path.read_text(), SOURCE)
        self.assertEqual(self.backup.read_text(), SOURCE)

    def steps(self, output):
        table = output.partition("Diagnostics")[2].partition("\nTotal:")[0]
        rows = table.splitlines()[2:]
        columns = [re.split(r" {2,}", row) for row in rows]
        return [(cells[0], cells[-1]) for cells in columns]

    def test_diagnostics_show_every_step_and_its_result(self):
        final = EDIT.replace("result", "item_total")
        timing = {"total_duration": 4 * 10**9, "eval_count": 60, "eval_duration": 10**9}
        plan = response(PLAN, **timing)
        out = self.invoke(plan, {"code": EDIT}, REVISE, {"code": final}, APPROVE)
        self.assertEqual(
            self.steps(out),
            [
                ("plan", "ok"),
                ("edit 1", "check passed"),
                ("review 1", "revise"),
                ("edit 2", "check passed"),
                ("review 2", "approve"),
            ],
        )
        self.assertIn("60 tok/s", out)
        self.assertIn("Total: 4.0 s (partial)  Loading: -", out)
        self.assertIn("- edit 1: lines added: 4, removed: 4\n", out)
        self.assertIn("- edit 2: lines added: 4, removed: 4\n", out)
        self.assertNotIn(PLAN["instructions"][0], out)
        self.assertNotIn(REVISE["feedback"], out)

    def test_model_text_stays_private_on_success_and_failure(self):
        header = "# private-source-marker\n"
        self.path.write_bytes((header + SOURCE).encode())
        plan = {
            **PLAN,
            "instructions": [
                f"Preserve {header}\x1b[31mprivate-plan-marker",
                "Rename n.",
            ],
        }
        feedback = f"Keep {header}private-feedback-marker"
        for decision in ("reject", "approve"):
            with self.subTest(decision=decision):
                review = {"decision": decision, "feedback": feedback}
                output = self.invoke(
                    plan, {"code": header + EDIT}, review, success=decision == "approve"
                )
                self.assertEqual(self.steps(output)[-1], ("review 1", decision))
                self.assertIn("lines added: 4, removed: 4", output)
                self.assertNotIn("private-", output)
                self.assertNotIn("\x1b", output)
                self.assertEqual(self.inputs[1]["instructions"], plan["instructions"])

    def test_diagnostics_show_the_step_that_failed(self):
        cut_off = response({"code": EDIT}, done_reason="length", eval_count=9000)
        for replies, last in [
            ([PLAN, cut_off], ("edit 1", "failed")),
            ([PLAN, TimeoutError("timed out")], ("edit 1", "failed")),
            (
                [PLAN, {"code": EDIT.replace("total(", "other(")}],
                ("edit 1", "check failed"),
            ),
            ([PLAN, {"code": "def total(:"}], ("edit 1", "check failed")),
            (
                [PLAN, {"code": EDIT}, {"decision": "revise", "feedback": " "}],
                ("review 1", "failed"),
            ),
            (
                [PLAN, {"code": EDIT}, {"decision": "reject", "feedback": ""}],
                ("review 1", "reject"),
            ),
        ]:
            with self.subTest(last=last):
                err = self.invoke(*replies, success=False)
                self.assertEqual(self.steps(err)[-1], last)
                self.assert_untouched()
        self.assertNotIn("Diagnostics", self.invoke(path="missing.py", success=False))
