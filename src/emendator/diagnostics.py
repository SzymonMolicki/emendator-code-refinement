from typing import TextIO

from .call import Call

TITLES = ("Step", "Model", "Time", "Speed", "Read", "Write", "Context", "Result")

#hi it's me, this is where I live
class Diagnostics:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def start(self, step: str, model: str) -> Call:
        call = Call(step, model)
        self.calls.append(call)
        return call

    def mark(self, result: str) -> None:
        self.calls[-1].result = result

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
