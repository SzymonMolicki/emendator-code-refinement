"""File-wide edit constraints and their joint structural validator."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    category: str
    target: str
    line: int
    constraint: str

    def describe(self) -> dict:
        return {
            "category": self.category,
            "target": self.target,
            "line": self.line,
            "constraint": self.constraint,
        }


@dataclass(frozen=True)
class Focus:
    changes: tuple[Change, ...]
    accepts: Callable[[str], bool]

    def describe(self) -> list[dict]:
        return [change.describe() for change in self.changes]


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
