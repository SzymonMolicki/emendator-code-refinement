"""Exercise the installed CLI entry function, replacing only the HTTP transport."""

import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from emendator import files
from emendator.cli import main

SOURCE = "def total(items):\n    x=0\n    for n in items:\n        x+=n\n    return x\n"
EDIT = "def total(items):\n    result = sum(items)\n    return result\n"
PLAN = {"instructions": "Simplify the loop."}
APPROVE = {"decision": "approve", "feedback": ""}
REVISE = {"decision": "revise", "feedback": "Use a more descriptive name."}


def response(content, **overrides):
    envelope = {
        "done": True,
        "done_reason": "stop",
        "message": {"content": json.dumps(content)},
        **overrides,
    }
    reply = Mock(status=200)
    reply.read.return_value = json.dumps(envelope).encode()
    return reply


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(folder))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("OLLAMA_HOST", None)
        Path(".env").write_text("OLLAMA_HOST=http://127.0.0.1:11435\n")
        self.path = Path("price report.v1.py")
        self.backup = Path("price report.v1_backup.py")
        self.path.write_bytes(SOURCE.encode())
        self.http = self.enterContext(patch("emendator.ollama.HTTPConnection"))
        self.connection = self.http.return_value

    def invoke(self, *answers, path=None, success=True):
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
        for call in self.connection.request.call_args_list:
            method, uri, data, _headers = call.args
            self.assertEqual((method, uri), ("POST", "/api/chat"))
            payload = json.loads(data)
            self.assertFalse(payload["stream"])
            self.assertEqual(payload["options"]["num_ctx"], 4096)
            self.requests.append(payload["model"])
            self.prompts.append(payload["messages"][0]["content"])
            self.inputs.append(json.loads(payload["messages"][1]["content"]))
        return out.getvalue() if success else err.getvalue()

    def assert_untouched(self):
        self.assertEqual(self.path.read_bytes(), SOURCE.encode())
        self.assertFalse(self.backup.exists())

    def test_python_plan_edit_review_and_backup(self):
        Path("pyproject.toml").write_text(
            '[project]\nname = "private"\n[tool.ruff]\nline-length = 92'
        )
        out = self.invoke(PLAN, {"code": EDIT}, APPROVE)
        self.assertIn(str(self.path), out)
        self.assertIn(str(self.backup), out)
        self.assertEqual(self.path.read_bytes(), EDIT.encode())
        self.assertEqual(self.backup.read_bytes(), SOURCE.encode())
        self.assertEqual(
            self.requests, ["llama3.2:3b", "qwen2.5-coder:7b", "llama3.2:3b"]
        )
        self.http.assert_called_with("127.0.0.1", 11435, timeout=120)
        for data, prompt in zip(self.inputs, self.prompts, strict=True):
            self.assertEqual(data["source"], SOURCE)
            self.assertIn("PEP 8", prompt)
            self.assertIn('"line-length": 92', data["project_settings"])
            self.assertNotIn("private", data["project_settings"])
        self.assertEqual(self.inputs[1]["instructions"], PLAN["instructions"])
        self.assertEqual(self.inputs[2]["candidate"], EDIT)

    def test_review_directs_one_revision(self):
        final = EDIT.replace("result", "item_total")
        self.invoke(PLAN, {"code": EDIT}, REVISE, {"code": final}, APPROVE)
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.inputs[3]["previous_candidate"], EDIT)
        self.assertEqual(self.inputs[3]["feedback"], REVISE["feedback"])
        self.assertEqual(self.inputs[4]["candidate"], final)
        self.assertEqual(self.path.read_text(), final)
        self.assertEqual(self.backup.read_text(), SOURCE)

    def test_rejection_or_revision_limit_stops_writes(self):
        for review in [
            [{"decision": "reject", "feedback": "Behavior changed."}],
            [{"decision": "stop", "feedback": "Unsupported."}],
            [{"decision": "revise", "feedback": " "}],
            [REVISE, {"code": EDIT}, REVISE],
        ]:
            with self.subTest(review=review):
                self.invoke(PLAN, {"code": EDIT}, *review, success=False)
                self.assert_untouched()

    def test_no_change_skips_review_and_writes(self):
        before = self.path.stat()
        self.assertIn("No changes", self.invoke(PLAN, {"code": SOURCE.rstrip()}))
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
        Path("huge.py").write_text("#" * 1201)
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

    def test_combined_context_limit(self):
        Path("ruff.toml").write_text('ignore = ["' + "F" * 4100 + '"]')
        self.assertIn("4096", self.invoke(success=False))
        self.http.assert_not_called()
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
            response({"code": None}),
        ]:
            with self.subTest(reply=reply):
                self.invoke(PLAN, reply, success=False)
                self.assert_untouched()
        self.invoke({"instructions": ""}, success=False)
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
        edit = code.replace("v of", "value of").replace("+=v", "+=value")
        self.invoke(PLAN, {"code": edit}, APPROVE, path=path)
        self.assertIn("camelCase", self.prompts[1])
        self.assertEqual(path.read_text(), edit)
        self.assertEqual(Path("sample_backup.mjs").read_text(), code)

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
