"""Compare JavaScript declarations without running a JavaScript engine."""

import codecs

import tree_sitter_javascript
from tree_sitter import Language, Node, Parser

from .. import EmendatorError

GRAMMAR = Language(tree_sitter_javascript.language())
FUNCTIONS = {
    "function_declaration",
    "function_expression",
    "arrow_function",
    "generator_function",
    "generator_function_declaration",
    "method_definition",
}


def encoding(data: bytes) -> str:
    return "utf-8-sig" if data.startswith(codecs.BOM_UTF8) else "utf-8"


def _walk(node: Node):
    yield node
    for child in node.named_children:
        yield from _walk(child)


def _parameter_properties(function: Node, body: Node) -> set:
    """Prevent edits that require a new method, e.g. iterable.reduce()."""
    args = function.child_by_field_name("parameters") or function.child_by_field_name(
        "parameter"
    )
    names = {n.text for n in _walk(args) if n.type == "identifier"}
    properties = set()
    for node in _walk(body):
        if node.type in {"member_expression", "subscript_expression"}:
            obj = node.child_by_field_name("object")
            prop = node.child_by_field_name("property") or node.child_by_field_name(
                "index"
            )
            if obj.text in names:
                properties.add((obj.text, prop.text))
    return properties


def _structure(node: Node) -> tuple:
    """Keep declarations and top-level tokens, allowing function internals to change."""
    if not node.children:
        return node.type, node.text

    body = node.child_by_field_name("body") if node.type in FUNCTIONS else None
    parts = []
    for child in node.children:
        if child == body:
            parts.append(_parameter_properties(node, child))
            statements = [n for n in child.named_children if n.type != "comment"]
            if child.type == "statement_block":
                exits = {
                    n.type
                    for n in _walk(child)
                    if n.type
                    in {"return_statement", "yield_expression", "throw_statement"}
                }
                parts.append(("block", bool(statements), exits))
            else:
                parts.append(("expression",))
        elif child.type not in ("comment", ";"):
            parts.append(_structure(child))
    return node.type, parts


def signature(source: str) -> tuple:
    root = Parser(GRAMMAR).parse(source.encode()).root_node
    if root.has_error:
        error = next(
            n
            for n in _walk(root)
            if n.has_error and not any(c.has_error for c in n.named_children)
        )
        raise EmendatorError(
            f"Invalid JavaScript near line {error.start_point.row + 1}."
        )
    comments = tuple(n.text for n in _walk(root) if n.type == "comment")
    return _structure(root), comments
