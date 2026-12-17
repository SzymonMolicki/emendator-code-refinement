"""Budget each chat turn with the model's bundled, offline BPE vocabulary."""

import json
from functools import cache

from splintr import Tokenizer

from . import EmendatorError

LLAMA = "llama3.2:3b"
QWEN = "qwen2.5-coder:7b"
VOCABULARIES = {LLAMA: "llama3", QWEN: "qwen2.5"}
TEMPLATE_RESERVE = 256
DIRECTIVE_LIMIT = 256
EDIT_HEADROOM = 128


@cache
def _tokenizer(model: str) -> Tokenizer:
    return Tokenizer.from_pretrained(VOCABULARIES[model])


def count_tokens(model: str, text: str) -> int:
    return len(_tokenizer(model).encode_ordinary(text))


def reply_limit(
    model: str,
    context_size: int,
    system: str,
    user: str,
    *,
    source: str | None,
    changes: int = 1,
) -> int:
    """Reserve the chat template and enough output for a complete JSON reply."""
    prompt = count_tokens(model, system) + count_tokens(model, user)
    available = context_size - prompt - TEMPLATE_RESERVE
    minimum = DIRECTIVE_LIMIT + 64 * (changes - 1)
    if source is not None:
        replacement = json.dumps({"code": source}, ensure_ascii=False)
        minimum = count_tokens(model, replacement) + EDIT_HEADROOM + 32 * (changes - 1)
    if available < minimum:
        required = prompt + TEMPLATE_RESERVE + minimum
        raise EmendatorError(
            f"{model} needs an estimated {required} tokens including the reply "
            f"and template reserve. The configured context is {context_size} tokens."
        )
    return available if source is not None else minimum
