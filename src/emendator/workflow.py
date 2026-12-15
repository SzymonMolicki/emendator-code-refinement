"""Llama plans and reviews. Qwen edits. Local checks govern each write."""

from functools import partial
from pathlib import Path

from . import EmendatorError
from .diagnostics import Diagnostics, count_changes
from .files import Snapshot
from .languages import for_path
from .ollama import chat, load_settings
from .tokens import LLAMA, QWEN

TEXT = {"type": "string"}
DIRECTIVE = {"type": "string", "maxLength": 240}


def refine(path: Path, diagnostics: Diagnostics) -> Path | None:
    language = for_path(path)
    original = Snapshot.load(path, language)
    signature = language.signature(original.source)
    ask = partial(chat, load_settings(), language.instructions(), diagnostics)
    context = {"language": language.name, "source": original.source}
    if settings := language.project_rules(path):
        context["project_settings"] = settings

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
    diagnostics.mark("ok", plan["instructions"])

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
        candidate, result = original.render(candidate, language)
        if result == original.raw:
            diagnostics.mark("no change")
            return original.commit(result)
        changes = count_changes(original.source, candidate)
        diagnostics.mark("check failed", changes)
        if language.signature(candidate) != signature:
            raise EmendatorError(
                "Edit rejected. Check signatures, parameter use, missing code or comments."
            )
        diagnostics.mark("check passed", changes)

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
        diagnostics.mark(review["decision"], review["feedback"])
        if review["decision"] == "approve":
            return original.commit(result)
        if review["decision"] == "reject":
            raise EmendatorError("Llama rejected the proposed changes.")
        if not review["feedback"].strip():
            raise EmendatorError("Llama requested a revision without feedback.")
        if attempt == 0:
            assignment.update(previous_candidate=candidate, feedback=review["feedback"])

    raise EmendatorError("Llama did not approve the revision. No changes written.")
