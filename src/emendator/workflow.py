"""Llama plans and reviews. Qwen edits. Local checks govern each write."""

from concurrent.futures import CancelledError
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from . import EmendatorError
from .diagnostics import Diagnostics
from .files import Snapshot, Source
from .languages import Language, for_path
from .ollama import chat, load_settings
from .tokens import LLAMA, QWEN

TEXT = {"type": "string"}
DIRECTIVE = {"type": "string", "maxLength": 240}


@dataclass(frozen=True)
class Proposal:
    """The exact text and bytes that passed validation and review."""

    original: Source
    code: str
    raw: bytes

    def apply(self) -> Path | None:
        if not isinstance(self.original, Snapshot):
            raise EmendatorError("Pasted code has no original file. Use Save as.")
        return self.original.commit(self.raw)


def refine(path: Path, diagnostics: Diagnostics) -> Path | None:
    """The CLI applies approved changes immediately."""
    language = for_path(path)
    original = Snapshot.load(path, language)
    proposal = propose(original, language, diagnostics)
    if proposal is None:
        return original.commit(original.raw)
    return proposal.apply()


def propose(
    original: Source,
    language: Language,
    diagnostics: Diagnostics,
    cancel: Event | None = None,
) -> Proposal | None:
    """Prepare a reviewed replacement without writing any files."""
    signature = language.signature(original.source)
    settings = load_settings()
    rules = language.instructions()

    def ask(*args, **kwargs) -> dict:
        if cancel is not None and cancel.is_set():
            raise CancelledError
        reply = chat(settings, rules, diagnostics, *args, **kwargs)
        if cancel is not None and cancel.is_set():
            raise CancelledError
        return reply

    context = {"language": language.name, "source": original.source}
    if isinstance(original, Snapshot):
        project = language.project_rules(original.path)
        if project:
            context["project_settings"] = project

    plan = ask(
        "plan",
        LLAMA,
        "You direct Qwen. Write one short English instruction, without examples. "
        "First identify unclear local variables and propose better names. "
        "If names are already clear, look for redundant work inside functions. "
        "If no safe improvement exists, say 'Keep unchanged'.",
        context,
        {"instructions": DIRECTIVE},
    )
    if not plan["instructions"].strip():
        raise EmendatorError("Llama returned an empty plan.")
    diagnostics.mark("ok")

    assignment = {**context, **plan}
    for attempt in range(2):
        edit = ask(
            f"edit {attempt + 1}",
            QWEN,
            "Apply Llama's instructions and any review feedback to the source. "
            "Return the entire file in the code field, without Markdown or explanation. "
            "If a change is unsafe, keep the original code.",
            assignment,
            {"code": TEXT},
            code=True,
        )
        candidate = edit["code"]
        if not candidate.strip():
            raise EmendatorError("Qwen returned an empty file.")
        diagnostics.mark("check failed")
        candidate, result = original.render(candidate, language)
        if result == original.raw:
            diagnostics.mark("no change")
            return None
        diagnostics.record_changes(original.source, candidate)
        if language.signature(candidate) != signature:
            raise EmendatorError(
                "Edit rejected. Check signatures, parameter use, missing code or comments."
            )
        diagnostics.mark("check passed")

        review = ask(
            f"review {attempt + 1}",
            LLAMA,
            "Review Qwen's candidate against the original source and instructions. "
            "Approve a complete, safe improvement. Request revision for a fixable "
            "problem and give specific feedback. Reject unsafe edits. Use decision "
            "approve, revise or reject. Give at most one short sentence of English feedback.",
            {**context, **plan, "candidate": candidate},
            {
                "decision": {"type": "string", "enum": ["approve", "revise", "reject"]},
                "feedback": DIRECTIVE,
            },
        )
        decision = review["decision"]
        if decision == "revise" and not review["feedback"].strip():
            raise EmendatorError("Llama requested a revision without feedback.")
        diagnostics.mark(decision)
        if decision == "approve":
            return Proposal(original, candidate, result)
        if decision == "reject":
            raise EmendatorError("Llama rejected the proposed changes.")
        if attempt == 0:
            assignment.update(previous_candidate=candidate, feedback=review["feedback"])

    raise EmendatorError("Llama did not approve the revision. No changes written.")
