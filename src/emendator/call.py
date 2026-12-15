"""One request to one model, with its numbers."""

from dataclasses import dataclass

SEC = 1_000_000_000  #mucho nanoseconds.

def _number(reply: dict, key: str) -> int:
    value = reply.get(key) if isinstance(reply, dict) else None
    return value if type(value) is int and value > 0 else 0

@dataclass
class Call:
    step: str
    model: str
    seconds: float = 0
    loading: float = 0
    speed: float = 0
    tokens_in: int = 0
    tokens_out: int = 0
    context: float = 0
    result: str = "failed"
    note: str = ""

    def measure(self, reply: dict, context_size: int) -> None:
        self.seconds = _number(reply, "total_duration") / SEC
        self.loading = _number(reply, "load_duration") / SEC
        self.tokens_in = _number(reply, "prompt_eval_count")
        self.tokens_out = _number(reply, "eval_count")
        self.context = (self.tokens_in + self.tokens_out) / context_size
        writing = _number(reply, "eval_duration") / SEC
        if writing:
            self.speed = self.tokens_out / writing

    def row(self) -> tuple[str, ...]:
        return (
            self.step,
            self.model,
            f"{self.seconds:.1f} s" if self.seconds else "-",
            f"{self.loading:.1f} s" if self.seconds else "-",
            f"{self.speed:.0f} tok/s" if self.speed else "-",
            str(self.tokens_in or "-"),
            str(self.tokens_out or "-"),
            f"{self.context:.0%}" if self.context else "-",
            self.result,
        )