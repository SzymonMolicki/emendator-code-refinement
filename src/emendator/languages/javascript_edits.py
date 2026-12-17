"""Check focused JavaScript and TypeScript changes with their own grammars."""

from collections import Counter
from dataclasses import dataclass

from tree_sitter import Language, Node, Parser

from .focus import Change, Focus, rename_constraint, unclear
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


def _shape(node: Node, replacements=None):
    if not node.children:
        return node.type, (
            replacements.get(node, node.text) if replacements else node.text
        )
    return node.type, tuple(
        _shape(n, replacements)
        for n in node.children
        if n.type != ";" or node.type == "for_statement"
    )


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


def _negated(condition):
    if not condition:
        return None
    if condition.type in {"identifier", "member_expression", "call_expression"}:
        return b"!" + condition.text
    if condition.type == "binary_expression":
        op = condition.child_by_field_name("operator")
        inverse = {b"===": b"!==", b"!==": b"===", b"==": b"!=", b"!=": b"=="}
        if op and op.text in inverse:
            start = op.start_byte - condition.start_byte
            return (
                condition.text[:start]
                + inverse[op.text]
                + condition.text[start + len(op.text) :]
            )
        # A relational comparison and its apparent opposite can both fail for NaN.
        if _boolean(condition):
            return b"!(" + condition.text + b")"
    return None


def _merged_guards(first, second):
    tests = []
    literal = None
    for guard in (first, second):
        if (
            not guard
            or guard.type != "if_statement"
            or guard.child_by_field_name("alternative")
        ):
            return None
        condition = _single(guard.child_by_field_name("condition"))
        result = _returned(_single(guard.child_by_field_name("consequence")))
        if not result or result.type not in {
            "string",
            "number",
            "null",
            "true",
            "false",
        }:
            return None
        if not condition or not (
            _boolean(condition) or condition.type in {"identifier", "call_expression"}
        ):
            return None
        if literal is not None and result.text != literal:
            return None
        literal = result.text
        tests.append(condition.text)
    return b"if (%s || %s) { return %s; }" % (*tests, literal)


def _loop_edits(loop):
    body = loop.child_by_field_name("body")
    if not body or body.type != "statement_block":
        return
    statements = [s for s in body.named_children if s.type != "comment"]
    for stmt in statements:
        if stmt.type != "if_statement" or _functions(stmt):
            continue
        then = stmt.child_by_field_name("consequence")
        jump = _single(then)
        other = _single(stmt.child_by_field_name("alternative"))
        # Do not lift block-scoped declarations or move nested function edits.
        if (
            jump
            and jump.type == "continue_statement"
            and not jump.named_child_count
            and other
            and other.type == "expression_statement"
        ):
            # Preserve the statement boundary even if the next line starts with '('.
            expression = other.text if other.text.endswith(b";") else other.text + b";"
            yield (
                stmt,
                "flatten_loop",
                "Keep the conditional continue. Remove its else and move the expression after the if inside the loop.",
                stmt.text[: then.end_byte - stmt.start_byte] + b"\n" + expression,
            )
    if len(statements) > 1:
        last = statements[-1]
        if last.type == "continue_statement" and not last.named_child_count:
            yield (
                last,
                "remove_continue",
                "Remove only the unconditional continue at the very end of this loop.",
                b"",
            )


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


def _functions(root):
    return [n for n in _walk(root) if n.type in FUNCTIONS]


@dataclass(frozen=True)
class _Patch:
    start: int
    end: int
    function: int
    guard: int
    replacement: bytes
    with_else: bytes | None = None


def _reference(parser, raw, patches, functions):
    """Compose original byte ranges once, allowing either verified guard spelling."""
    chunks = []
    offset = 0
    for patch in patches:
        replacement = patch.replacement
        if patch.with_else is not None:
            if patch.function >= len(functions):
                return None
            body = functions[patch.function].child_by_field_name("body")
            if not body:
                return None
            guards = [n for n in body.named_children if n.type == "if_statement"]
            if patch.guard >= len(guards):
                return None
            if guards[patch.guard].child_by_field_name("alternative"):
                replacement = patch.with_else
        chunks.extend((raw[offset : patch.start], replacement))
        offset = patch.end
    chunks.append(raw[offset:])
    return parser.parse(b"".join(chunks)).root_node


def _accepts(parser, raw, patches, renames, code):
    candidate = parser.parse(code.encode()).root_node
    if candidate.has_error:
        return False
    functions = _functions(candidate)
    reference = _reference(parser, raw, patches, functions)
    if reference is None or reference.has_error:
        return False

    expected = _functions(reference)
    replacements = {}
    for index, (selected, reserved) in renames.items():
        if index >= min(len(expected), len(functions)):
            return False
        fn = expected[index]
        body = fn.child_by_field_name("body")
        target = functions[index].child_by_field_name("body")
        if not body or not target:
            return False
        bindings = _locals(fn, body)
        scopes = {}
        for old in selected:
            binding = bindings.get(old)
            if binding is None:
                return False
            parent = binding.parent
            scopes[old] = parent if parent.type == "for_in_statement" else body
        mapping = {}
        for before, after in zip(_walk(body), _walk(target)):
            if before.type != "identifier" or before.text not in scopes:
                continue
            scope = scopes[before.text]
            if not scope.start_byte <= before.start_byte < scope.end_byte:
                continue
            new = after.text
            if (
                after.type != "identifier"
                or new in reserved
                or new in {b"eval", b"arguments", b"await", b"yield"}
                or b"\\" in new
                or len(new.decode()) < 2
                or unclear(new.decode())
                or mapping.setdefault(before.text, new) != new
            ):
                return False
            replacements[before] = new
        if mapping.keys() != selected or len(set(mapping.values())) != len(selected):
            return False
    return _shape(candidate) == _shape(reference, replacements)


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
    changes = []
    patches = []
    renames = {}
    for index, fn in enumerate(_functions(root)):
        body = fn.child_by_field_name("body")
        name = fn.child_by_field_name("name") or fn.parent.child_by_field_name("name")
        if not name or not body or body.type != "statement_block":
            continue
        target = name.text.decode()
        bindings = _locals(fn, body)
        uses = Counter(n.text for n in _walk(body) if n.type == "identifier")

        def change(category, constraint, last, *replacements):
            changes.append(
                Change(category, target, stmt.start_point.row + 1, constraint)
            )
            patches.append(
                _Patch(stmt.start_byte, last.end_byte, index, guards - 1, *replacements)
            )

        guards = 0
        statements = body.named_children
        for i, stmt in enumerate(statements):
            if (
                patches
                and patches[-1].function == index
                and stmt.start_byte < patches[-1].end
            ):
                continue
            following = statements[i + 1] if i + 1 < len(statements) else None
            if stmt.type in {
                "for_statement",
                "for_in_statement",
                "while_statement",
                "do_statement",
            }:
                for node, category, constraint, replacement in _loop_edits(stmt):
                    changes.append(
                        Change(category, target, node.start_point.row + 1, constraint)
                    )
                    patches.append(
                        _Patch(node.start_byte, node.end_byte, index, -1, replacement)
                    )
                continue
            if stmt.type == "if_statement":
                guards += 1
                # A nested function gets its own edits. Keep byte ranges disjoint.
                if _functions(stmt) or (
                    following
                    and following.type == "return_statement"
                    and _functions(following)
                ):
                    continue
                merged = _merged_guards(stmt, following)
                if merged and not _functions(following):
                    change(
                        "merge_guards",
                        "Join both adjacent if tests with || in order. Keep one return in braces.",
                        following,
                        merged,
                    )
                    continue
                condition = _single(stmt.child_by_field_name("condition"))
                then = stmt.child_by_field_name("consequence")
                alt = stmt.child_by_field_name("alternative")
                other = _single(alt) if alt else following
                inner = _single(then)
                combined = _combined_guard(condition, inner, other)
                if combined:
                    change(
                        "reduce_nesting",
                        "Combine the conditions with && in order. Keep one fallback return.",
                        stmt if alt else following,
                        *combined,
                    )
                    continue
                yes, no = _returned(inner), _returned(other)
                if not (condition and yes and no):
                    continue
                if yes.type == "false" and no.type == "true":
                    negated = _negated(condition)
                    if negated:
                        change(
                            "negate_condition",
                            "Replace the false/true branches with return "
                            + negated.decode()
                            + ";",
                            stmt if alt else following,
                            b"return " + negated + b";",
                        )
                        guards -= 1
                        continue
                if _boolean(condition) and yes.type == "true" and no.type == "false":
                    change(
                        "simplify_condition",
                        "Return the exact boolean test directly.",
                        stmt if alt else following,
                        b"return " + condition.text + b";",
                    )
                    guards -= 1
                    continue
                if alt:
                    change(
                        "reduce_nesting",
                        "Remove the else after return and dedent its return.",
                        stmt,
                        raw[stmt.start_byte : then.end_byte] + b"\n" + other.text,
                    )
            value = _returned(stmt)
            if value and value.type == "ternary_expression" and not _functions(value):
                test = value.child_by_field_name("condition")
                if (
                    value.child_by_field_name("consequence").type == "false"
                    and value.child_by_field_name("alternative").type == "true"
                ):
                    negated = _negated(test)
                    if negated:
                        change(
                            "negate_condition",
                            "Replace the false/true ternary with return "
                            + negated.decode()
                            + ";",
                            stmt,
                            b"return " + negated + b";",
                        )
                        continue
                if (
                    _boolean(test)
                    and value.child_by_field_name("consequence").type == "true"
                    and value.child_by_field_name("alternative").type == "false"
                ):
                    change(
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
                    change(
                        "remove_redundancy",
                        f"Remove '{result.text.decode()}' and return its exact initializer directly, once.",
                        following,
                        b"return " + expr.text + b";",
                    )
                    bindings.pop(result.text)
        selected = {key for key in bindings if unclear(key.decode()) and uses[key] > 1}
        if selected:
            renames[index] = selected, _identifiers(fn)
            for key, binding in bindings.items():
                if key in selected:
                    changes.append(
                        Change(
                            "rename",
                            target,
                            binding.start_point.row + 1,
                            rename_constraint(key.decode()),
                        )
                    )
    if not changes:
        return None
    patches.sort(key=lambda patch: patch.start)
    return Focus(
        tuple(changes), lambda code: _accepts(parser, raw, patches, renames, code)
    )
