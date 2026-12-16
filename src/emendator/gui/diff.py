"""Map source lines to unified or aligned review rows."""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import accumulate, zip_longest


@dataclass(frozen=True)
class Row:
    text: str
    old: int | None = None
    new: int | None = None
    sign: str = ""
    spans: tuple[tuple[int, int], ...] = ()


def _words(left: str, right: str):
    """Match identifiers as units. Bound the work on long, repetitive lines."""
    if len(left) + len(right) > 4000:
        return (), ()
    tokens = [re.findall(r"\w+|\s+|[^\w\s]", line) for line in (left, right)]
    offsets = [[0, *accumulate(map(len, words))] for words in tokens]
    removed, added = [], []
    for tag, a, b, c, d in SequenceMatcher(None, *tokens).get_opcodes():
        if tag != "equal":
            if a < b:
                removed.append((offsets[0][a], offsets[0][b]))
            if c < d:
                added.append((offsets[1][c], offsets[1][d]))
    return tuple(removed), tuple(added)


def _lines(text: str) -> list[str]:
    return text.removesuffix("\n").split("\n")


class Diff:
    def __init__(self, before: str, after: str):
        old, new = _lines(before), _lines(after)
        self.unified: list[Row] = []
        self.left: list[Row] = []
        self.right: list[Row] = []
        self.unified_starts: list[int] = []
        self.split_starts: list[int] = []
        self.added = self.removed = 0

        for tag, a, b, c, d in SequenceMatcher(None, old, new).get_opcodes():
            if tag == "equal":
                rows = [Row(old[i], i + 1, c + i - a + 1) for i in range(a, b)]
                self.unified.extend(rows)
                self.left.extend(rows)
                self.right.extend(rows)
                continue

            self.unified_starts.append(len(self.unified))
            self.split_starts.append(len(self.left))
            self.removed += b - a
            self.added += d - c
            for i, j in zip_longest(range(a, b), range(c, d)):
                left = right = Row("")
                cuts = inserts = ()
                if i is not None and j is not None:
                    cuts, inserts = _words(old[i], new[j])
                if i is not None:
                    left = Row(old[i], old=i + 1, sign="-", spans=cuts)
                if j is not None:
                    right = Row(new[j], new=j + 1, sign="+", spans=inserts)
                self.left.append(left)
                self.right.append(right)
            start = self.split_starts[-1]
            self.unified.extend(self.left[start : start + b - a])
            self.unified.extend(self.right[start : start + d - c])
