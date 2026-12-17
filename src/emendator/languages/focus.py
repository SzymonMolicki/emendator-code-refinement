"""A bounded edit to propose to Llama and verify against the complete file."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Focus:
    category: str
    target: str
    line: int
    constraint: str
    accepts: Callable[[str], bool]

    def describe(self) -> dict:
        return {
            "category": self.category,
            "target": self.target,
            "line": self.line,
            "constraint": self.constraint,
        }


def unclear(name: str) -> bool:
    return (len(name) == 1 and name not in "_ijk") or name in {
        "temp",
        "tmp",
        "var",
        "val",
        "res",
        "obj",
        "foo",
        "bar",
    }


def rename_constraint(name: str) -> str:
    return (
        f"Rename only the local '{name}' and all its uses. "
        "Choose a meaningful name from its purpose. Keep every operation intact."
    )
