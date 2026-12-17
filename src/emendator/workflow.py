"""Llama plans and reviews. Qwen edits. Local checks govern each write."""

from concurrent.futures import CancelledError
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from . import EmendatorError
from .diagnostics import Diagnostics
from .files import Snapshot, Source
from .languages import Language, for_path, instruction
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
    focus = language.focus(original.source)
    if focus is None:
        return None
    rules = language.instructions()
    tasks = {role: instruction(role) for role in ("planner", "editor", "reviewer")}

    def ask(*args, **kwargs) -> dict:
        if cancel is not None and cancel.is_set():
            raise CancelledError
        reply = chat(settings, rules, diagnostics, *args, **kwargs)
        if cancel is not None and cancel.is_set():
            raise CancelledError
        return reply

    context = {
        "language": language.name,
        "source": original.source,
        "changes": focus.describe(),
    }
    plan = ask(
        "plan",
        LLAMA,
        tasks["planner"],
        context,
        {
            "action": {"type": "string", "enum": ["keep", "edit"]},
            "instructions": {
                "type": "array",
                "items": DIRECTIVE,
                "maxItems": len(focus.changes),
            },
        },
    )
    directives = plan["instructions"]
    if plan["action"] == "keep":
        if directives:
            raise EmendatorError("Llama returned conflicting plan instructions.")
        diagnostics.mark("keep")
        return None
    if len(directives) != len(focus.changes) or not all(d.strip() for d in directives):
        raise EmendatorError("Llama must give one instruction per planned change.")
    diagnostics.mark("ok")

    assignment = {**context, **plan}
    for attempt in range(2):
        edit = ask(
            f"edit {attempt + 1}",
            QWEN,
            tasks["editor"],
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
        if candidate == assignment.get("previous_candidate"):
            raise EmendatorError("Qwen repeated the previous candidate after revision.")
        if language.signature(candidate) != signature:
            raise EmendatorError(
                "Edit rejected. Check signatures, parameter use, missing code or comments."
            )
        if not focus.accepts(candidate):
            raise EmendatorError(
                "Edit rejected. The file does not match the complete plan."
            )
        diagnostics.mark("check passed")

        review_input = {**context, **plan, "candidate": candidate}
        if attempt:
            review_input["feedback"] = assignment["feedback"]
        review = ask(
            f"review {attempt + 1}",
            LLAMA,
            tasks["reviewer"],
            review_input,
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
