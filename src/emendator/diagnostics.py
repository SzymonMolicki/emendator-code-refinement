"""Collect every model call of one run and print a table at the end."""

from difflib import unified_diff
from typing import TextIO

from .call import Call

TITLES = ("Step", "Model", "Time", "Loading", "Speed", "Read", "Write", "Context", "Result")

def count_changes(before: str, after: str) -> str:
    diff = unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0)
    lines = list(diff)[2:] #frist two are headers
    added = sum(line.startswith("+") for line in lines)
    removed = sum(line.startswith("-") for line in lines)
    return f"lines added: {added}, removed: {removed}"

#hi it's me, this is where I live
class Diagnostics:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def start(self, step: str, model: str) -> Call:
        call = Call(step, model)
        self.calls.append(call)
        return call

    def mark(self, result: str, note: str = "") -> None:
        self.calls[-1].result = result
        self.calls[-1].note = note

    def show(self, stream: TextIO) -> None:
        #if model called, print me
        if not self.calls:
            return
        rows = [TITLES, *(call.row() for call in self.calls)]
        widths = [max(len(cell) for cell in column) for column in zip(*rows)]
        print("\nDiagnostics (In and Out count tokens)", file=stream)
        for row in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths)]
            print("  ".join(cells).rstrip(), file=stream)
        total = sum(call.seconds for call in self.calls)
        loading = sum(call.loading for call in self.calls)
        print(
            f"Total: {total:.1f} s, {loading:.1f} s of it loading models", file=stream
        )
        for call in self.calls:
            if call.note:
                print(f"- {call.step}: {ascii(call.note)[1:-1]}", file=stream)
