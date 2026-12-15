"""Language selection, review rules and structural checks."""

from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from .. import EmendatorError
from . import javascript, python, typescript


@dataclass(frozen=True)
class Language:
    name: str
    signature: Callable[[str], tuple]
    encoding: Callable[[bytes], str]
    project_rules: Callable[[Path], str] = lambda path: ""

    def instructions(self) -> str:
        directory = files("emendator").joinpath("instructions")

        rule_file = ["general.md"]

        if self.name == "typescript":
            rule_file.extend(["javascript.md", "typescript.md"])
        elif self.name in ("python", "javascript"):
            rule_file.append(f"{self.name}.md")
        else:
            raise EmendatorError(f"Unsupported file {self.name}")

        instructions = []

        for filename in rule_file:
            resource = directory.joinpath(filename)

            if not resource.is_file():
                raise EmendatorError(f"Missing instructions: {filename}.")

            rules = resource.read_text(encoding="utf-8").strip()

            if not rules:
                raise EmendatorError(f"Empty instructions: {filename}.")

            instructions.append(rules)

        return "\n\n".join(instructions)


PYTHON = Language("python", python.signature, python.encoding, python.ruff_rules)
JAVASCRIPT = Language("javascript", javascript.signature, javascript.encoding)
TYPESCRIPT = Language("typescript", typescript.signature, typescript.encoding)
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
