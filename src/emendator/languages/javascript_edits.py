"""Check focused JavaScript and TypeScript changes with their own grammars."""

from collections import Counter

from tree_sitter import Language, Node, Parser

from .focus import Focus, rename_constraint, unclear
from .javascript import FUNCTIONS, _walk

COMPLEX_BINDINGS = FUNCTIONS | {
    "class",
    "class_declaration",
    "catch_clause",
    "with_statement",
    "object_pattern",
    "array_pattern",
    "shorthand_property_identifier",
}


def _shape(node: Node, rename=None):
    if not node.children:
        value = node.text
        if rename and node.type == "identifier":
            scope, old, new = rename
            if scope.start_byte <= node.start_byte < scope.end_byte and value == old:
                value = new
        return node.type, value
    return node.type, tuple(_shape(n, rename) for n in node.children if n.type != ";")


def _boolean(node):
    if node.type == "binary_expression":
        op = node.child_by_field_name("operator")
        return op and op.text in {
            b"==",
            b"!=",
            b"===",
            b"!==",
            b"<",
            b">",
            b"<=",
            b">=",
            b"in",
            b"instanceof",
        }
    return node.type == "unary_expression" and node.children[0].text == b"!"


def _single(node):
    if node and node.type in {
        "statement_block",
        "else_clause",
        "parenthesized_expression",
    }:
        return _single(node.named_children[0]) if node.named_child_count == 1 else None
    return node


def _returned(node):
    if node and node.type == "return_statement" and node.named_child_count == 1:
        return node.named_children[0]
    return None


def _locals(fn, body):
    nodes = list(_walk(body))
    if any(
        n.type in COMPLEX_BINDINGS or (n.type == "identifier" and n.text == b"eval")
        for n in nodes
    ):
        return {}
    params = fn.child_by_field_name("parameters") or fn.child_by_field_name("parameter")
    reserved = {n.text for n in _walk(params) if n.type == "identifier"}
    bindings = Counter()
    locals_ = {}
    for node in nodes:
        if node.type == "variable_declarator":
            name = node.child_by_field_name("name")
            if name and name.type == "identifier":
                bindings[name.text] += 1
                if node.parent.parent == body:
                    locals_[name.text] = name
        elif node.type == "for_in_statement":
            left = node.child_by_field_name("left")
            kind = node.child_by_field_name("kind")
            if left and left.type == "identifier" and kind:
                bindings[left.text] += 1
                if kind.text in (b"let", b"const"):
                    locals_[left.text] = left
    return {k: v for k, v in locals_.items() if bindings[k] == 1 and k not in reserved}


def _identifiers(node):
    return {n.text for n in _walk(node) if n.type == "identifier"}


def _rename(parser, root, fn, body, target, binding):
    old = binding.text
    used = _identifiers(fn)
    if binding.parent.type == "for_in_statement":
        body = binding.parent
    # Match the binding by its position in the syntax tree, independent of spacing.
    index = next(i for i, n in enumerate(_walk(root)) if n == binding)

    def accepts(code):
        candidate = parser.parse(code.encode()).root_node
        renamed = next((n for i, n in enumerate(_walk(candidate)) if i == index), None)
        if not renamed or renamed.type != "identifier":
            return False
        new = renamed.text
        if (
            new in used
            or new in {b"eval", b"arguments", b"await", b"yield"}
            or b"\\" in new
            or len(new.decode()) < 2
            or unclear(new.decode())
        ):
            return False
        return _shape(candidate) == _shape(root, (body, old, new))

    return Focus(
        "rename",
        target,
        binding.start_point.row + 1,
        rename_constraint(old.decode()),
        accepts,
    )


def _combined_guard(condition, inner, other):
    """Combine two guards only when both failure paths return the same expression."""
    if not inner or inner.type != "if_statement" or not _returned(other):
        return None
    child = _single(inner.child_by_field_name("condition"))
    yes = _single(inner.child_by_field_name("consequence"))
    no = _single(inner.child_by_field_name("alternative"))
    if not (_returned(yes) and _returned(no) and _shape(no) == _shape(other)):
        return None
    if not all(
        n and (n.type == "identifier" or _boolean(n)) for n in (condition, child)
    ):
        return None
    guard = b"if (%s && %s) { %s }" % (condition.text, child.text, yes.text)
    return guard + b"\n" + other.text, guard + b" else { " + other.text + b" }"


def focus(source: str, grammar: Language) -> Focus | None:
    parser = Parser(grammar)
    raw = source.encode()
    root = parser.parse(raw).root_node
    rename = None
    for fn in _walk(root):
        if fn.type not in FUNCTIONS:
            continue
        body = fn.child_by_field_name("body")
        name = fn.child_by_field_name("name") or fn.parent.child_by_field_name("name")
        if not name or not body or body.type != "statement_block":
            continue
        target = name.text.decode()
        bindings = _locals(fn, body)
        uses = Counter(n.text for n in _walk(body) if n.type == "identifier")

        def change(category, constraint, last, *replacements):
            expected = []
            for replacement in replacements:
                reference = raw[: stmt.start_byte] + replacement + raw[last.end_byte :]
                parsed = parser.parse(reference).root_node
                if not parsed.has_error:
                    expected.append(_shape(parsed))
            return Focus(
                category,
                target,
                stmt.start_point.row + 1,
                constraint,
                lambda code: _shape(parser.parse(code.encode()).root_node) in expected,
            )

        statements = body.named_children
        for i, stmt in enumerate(statements):
            following = statements[i + 1] if i + 1 < len(statements) else None
            if stmt.type == "if_statement":
                condition = _single(stmt.child_by_field_name("condition"))
                then = stmt.child_by_field_name("consequence")
                alt = stmt.child_by_field_name("alternative")
                other = _single(alt) if alt else following
                inner = _single(then)
                combined = _combined_guard(condition, inner, other)
                if combined:
                    return change(
                        "reduce_nesting",
                        "Combine the conditions with && in order. Keep one fallback return.",
                        stmt if alt else following,
                        *combined,
                    )
                yes, no = _returned(inner), _returned(other)
                if not (condition and yes and no):
                    continue
                if _boolean(condition) and yes.type == "true" and no.type == "false":
                    return change(
                        "simplify_condition",
                        "Return the exact boolean test directly.",
                        stmt if alt else following,
                        b"return " + condition.text + b";",
                    )
                if alt:
                    return change(
                        "reduce_nesting",
                        "Remove the else after return and dedent its return.",
                        stmt,
                        raw[stmt.start_byte : then.end_byte] + b"\n" + other.text,
                    )
            value = _returned(stmt)
            if value and value.type == "ternary_expression":
                test = value.child_by_field_name("condition")
                if (
                    _boolean(test)
                    and value.child_by_field_name("consequence").type == "true"
                    and value.child_by_field_name("alternative").type == "false"
                ):
                    return change(
                        "simplify_expression",
                        "Replace the ternary with its boolean test.",
                        stmt,
                        b"return " + test.text + b";",
                    )
            result = _returned(following)
            if (
                stmt.type == "lexical_declaration"
                and stmt.named_child_count == 1
                and result
                and result.type == "identifier"
                and uses[result.text] == 2
            ):
                declarator = stmt.named_children[0]
                expr = declarator.child_by_field_name("value")
                if (
                    expr
                    and expr.type not in FUNCTIONS | {"class"}
                    and not declarator.child_by_field_name("type")
                    and bindings.get(result.text)
                    == declarator.child_by_field_name("name")
                ):
                    return change(
                        "remove_redundancy",
                        f"Remove '{result.text.decode()}' and return its exact initializer directly, once.",
                        following,
                        b"return " + expr.text + b";",
                    )
        if rename is None:
            for key, binding in bindings.items():
                if unclear(key.decode()) and uses[key] > 1:
                    rename = fn, body, target, binding
                    break
    return _rename(parser, root, *rename) if rename else None
