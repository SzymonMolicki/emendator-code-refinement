"""Language selection, review rules and structural checks."""

from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from .. import EmendatorError
from . import javascript, python


@dataclass(frozen=True)
class Language:
    name: str
    signature: Callable[[str], tuple]
    encoding: Callable[[bytes], str]
    project_rules: Callable[[Path], str] = lambda path: ""

    def instructions(self) -> str:
        resource = files("emendator").joinpath("instructions", f"{self.name}.md")
        rules = resource.read_text(encoding="utf-8").strip()
        if not rules:
            raise EmendatorError(f"Missing instructions for {self.name}.")
        return rules


PYTHON = Language("python", python.signature, python.encoding, python.ruff_rules)
JAVASCRIPT = Language("javascript", javascript.signature, javascript.encoding)
LANGUAGES = {".py": PYTHON, ".js": JAVASCRIPT, ".mjs": JAVASCRIPT}


def for_path(path: Path) -> Language:
    if path.suffix not in LANGUAGES:
        raise EmendatorError(
            f"Unsupported file {path}. Expected {', '.join(LANGUAGES)}."
        )
    return LANGUAGES[path.suffix]
