"""Measurements and outcome of one attempted Ollama request."""

from dataclasses import dataclass

NANOSECONDS_PER_SECOND = 1_000_000_000


def _number(reply: dict, key: str) -> int | None:
    """Bound untrusted counters before conversion to floating point."""
    value = reply.get(key)
    if type(value) is int and 0 <= value < 2**63:
        return value
    return None


def _seconds(reply: dict, key: str) -> float | None:
    duration = _number(reply, key)
    return None if duration is None else duration / NANOSECONDS_PER_SECOND


@dataclass
class Call:
    step: str
    model: str
    seconds: float | None = None
    loading: float | None = None
    speed: float | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    context: float | None = None
    result: str = "failed"
    note: str = ""

    def measure(self, reply: object, context_size: int) -> None:
        """Read optional metrics independently of response validation."""
        if not isinstance(reply, dict):
            return
        self.seconds = _seconds(reply, "total_duration")
        self.loading = _seconds(reply, "load_duration")
        self.tokens_in = _number(reply, "prompt_eval_count")
        self.tokens_out = _number(reply, "eval_count")
        writing = _seconds(reply, "eval_duration")
        if self.tokens_out is not None and writing:
            self.speed = self.tokens_out / writing
        if self.tokens_in is not None and self.tokens_out is not None:
            self.context = (self.tokens_in + self.tokens_out) / context_size

    def row(self) -> tuple[str, ...]:
        return (
            self.step,
            self.model,
            f"{self.seconds:.1f} s" if self.seconds is not None else "-",
            f"{self.loading:.1f} s" if self.loading is not None else "-",
            f"{self.speed:.0f} tok/s" if self.speed is not None else "-",
            str(self.tokens_in) if self.tokens_in is not None else "-",
            str(self.tokens_out) if self.tokens_out is not None else "-",
            f"{self.context:.0%}" if self.context is not None else "-",
            self.result,
        )
