"""Language selection, review rules and structural checks."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from importlib.resources import files
from pathlib import Path

from .. import EmendatorError
from . import javascript, javascript_edits, python, python_edits, typescript
from .focus import Focus


def instruction(name: str) -> str:
    resource = files("emendator").joinpath("instructions", f"{name}.md")
    if not resource.is_file():
        raise EmendatorError(f"Missing instructions: {name}.md.")
    text = resource.read_text(encoding="utf-8").strip()
    if not text:
        raise EmendatorError(f"Empty instructions: {name}.md.")
    return text


@dataclass(frozen=True)
class Language:
    name: str
    signature: Callable[[str], tuple]
    encoding: Callable[[bytes], str]
    focus: Callable[[str], Focus | None]

    def instructions(self) -> str:
        rules = ["general"]
        if self.name == "typescript":
            rules.append("javascript")
        return "\n\n".join(instruction(name) for name in (*rules, self.name))


PYTHON = Language("python", python.signature, python.encoding, python_edits.focus)
JAVASCRIPT = Language(
    "javascript",
    javascript.signature,
    javascript.encoding,
    partial(javascript_edits.focus, grammar=javascript.GRAMMAR),
)
TYPESCRIPT = Language(
    "typescript",
    typescript.signature,
    typescript.encoding,
    partial(javascript_edits.focus, grammar=typescript.GRAMMAR),
)
LANGUAGES = {
    ".py": PYTHON,
    ".js": JAVASCRIPT,
    ".mjs": JAVASCRIPT,
    ".ts": TYPESCRIPT,
}


def for_path(path: Path) -> Language:
    if path.suffix not in LANGUAGES:
        raise EmendatorError(
            f"Unsupported file {path}. Expected {', '.join(LANGUAGES)}."
        )
    return LANGUAGES[path.suffix]
