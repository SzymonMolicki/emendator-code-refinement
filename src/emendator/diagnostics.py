"""Report attempted model calls without including source or free-form replies."""

from difflib import SequenceMatcher
from typing import TextIO

from .call import Call

TITLES = (
    "Step", "Model", "Time", "Loading", "Speed", "Read", "Write", "Context", "Result"
)


def count_changes(before: str, after: str) -> str:
    """Count replaced lines as both removals and additions."""
    diff = SequenceMatcher(None, before.splitlines(), after.splitlines())
    added = removed = 0
    for tag, start, end, new_start, new_end in diff.get_opcodes():
        if tag != "equal":
            added += new_end - new_start
            removed += end - start
    return f"lines added: {added}, removed: {removed}"


def _total(values: list[float | None]) -> str:
    reported = [value for value in values if value is not None]
    if not reported:
        return "-"
    suffix = " (partial)" if len(reported) < len(values) else ""
    return f"{sum(reported):.1f} s{suffix}"


class Diagnostics:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def start(self, step: str, model: str) -> Call:
        call = Call(step, model)
        self.calls.append(call)
        return call

    def mark(self, result: str) -> None:
        self.calls[-1].result = result

    def record_changes(self, before: str, after: str) -> None:
        self.calls[-1].note = count_changes(before, after)

    def show(self, stream: TextIO) -> None:
        if not self.calls:
            return
        rows = [TITLES, *(call.row() for call in self.calls)]
        widths = [max(map(len, column)) for column in zip(*rows, strict=True)]
        print("\nDiagnostics (Read and Write count tokens)", file=stream)
        for row in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths, strict=True)]
            print("  ".join(cells).rstrip(), file=stream)
        total = _total([call.seconds for call in self.calls])
        loading = _total([call.loading for call in self.calls])
        print(f"Total: {total}  Loading: {loading}", file=stream)
        for call in self.calls:
            if call.note:
                print(f"- {call.step}: {call.note}", file=stream)
