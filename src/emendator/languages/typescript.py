"""Compare TypeScript declarations without running a TypeScript engine."""

import tree_sitter_typescript
from tree_sitter import Language, Parser

from .. import EmendatorError
from .javascript import encoding, _walk, _structure


GRAMMAR = Language(tree_sitter_typescript.language_typescript())


def signature(source: str) -> tuple:
    root = Parser(GRAMMAR).parse(source.encode()).root_node

    if root.has_error:
        error = next(
            n
            for n in _walk(root)
            if n.has_error
            and not any(c.has_error for c in n.named_children)
        )

        raise EmendatorError(
            f"Invalid TypeScript near line {error.start_point.row + 1}."
        )

    comments = tuple(
        n.text for n in _walk(root)
        if n.type == "comment"
    )

    return _structure(root), comments