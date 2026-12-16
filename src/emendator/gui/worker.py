"""A cancellable, write-free refinement job with no references to widgets."""

from concurrent.futures import CancelledError
from queue import SimpleQueue
from threading import Event, Thread

from .. import EmendatorError
from ..diagnostics import Diagnostics
from ..files import Snapshot, Source
from ..languages import Language
from ..workflow import Proposal, propose


class Job:
    def __init__(self) -> None:
        self.cancel = Event()
        self.results: SimpleQueue[Proposal | None | str] = SimpleQueue()

    def start(self, source: Snapshot | str, language: Language) -> None:
        # A cancelled HTTP request may still be waiting for its timeout at exit.
        Thread(target=self._run, args=(source, language), daemon=True).start()

    def _run(self, source: Snapshot | str, language: Language) -> None:
        try:
            if isinstance(source, str):
                source = Source.from_text(source, language)
            result = propose(source, language, Diagnostics(), self.cancel)
        except CancelledError:
            return
        except (
            EmendatorError,
            OSError,
            ValueError,
            LookupError,
            RecursionError,
        ) as exc:
            self.results.put(str(exc) or type(exc).__name__)
        except Exception:  # noqa: BLE001 - resolve the job without logging input data
            self.results.put("Refinement failed unexpectedly. The source is unchanged.")
        else:
            self.results.put(result)
