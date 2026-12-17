"""Recognize small Python rewrites without evaluating the source."""

import ast
from collections import Counter

from .focus import Change, Focus, rename_constraint, unclear

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPLEX_BINDINGS = FUNCTIONS + (
    ast.ClassDef,
    ast.Lambda,
    ast.comprehension,
    ast.Match,
    ast.ExceptHandler,
    ast.Global,
    ast.Nonlocal,
    ast.Import,
    ast.ImportFrom,
    ast.NamedExpr,
)


def _boolean(test: ast.expr) -> bool:
    # A user-defined rich comparison can return a non-boolean object.
    return (
        isinstance(test, ast.Compare)
        and all(
            isinstance(op, (ast.Is, ast.IsNot, ast.In, ast.NotIn)) for op in test.ops
        )
    ) or (isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not))


def _truth_pair(first, second) -> bool:
    return (
        isinstance(first, ast.Constant)
        and first.value is True
        and isinstance(second, ast.Constant)
        and second.value is False
    )


def _functions(tree):
    return [node for node in ast.walk(tree) if isinstance(node, FUNCTIONS)]


def _negated(test):
    # Only these comparison pairs are complements even for user-defined types.
    inverse = {
        ast.Is: ast.IsNot,
        ast.IsNot: ast.Is,
        ast.In: ast.NotIn,
        ast.NotIn: ast.In,
    }
    if isinstance(test, ast.Compare) and len(test.ops) == 1:
        op = inverse.get(type(test.ops[0]))
        if op:
            return ast.Compare(left=test.left, ops=[op()], comparators=test.comparators)
    if isinstance(test, (ast.Name, ast.Call, ast.Attribute, ast.Compare)):
        return ast.UnaryOp(op=ast.Not(), operand=test)
    return None


def _merged_guards(first, second):
    for guard in (first, second):
        if not (
            isinstance(guard, ast.If)
            and not guard.orelse
            and len(guard.body) == 1
            and isinstance(guard.body[0], ast.Return)
            and isinstance(guard.body[0].value, ast.Constant)
            and isinstance(guard.test, (ast.Name, ast.Compare, ast.Call, ast.UnaryOp))
        ):
            return None
    if ast.dump(first.body[0]) != ast.dump(second.body[0]):
        return None
    return ast.If(
        test=ast.BoolOp(op=ast.Or(), values=[first.test, second.test]),
        body=first.body,
        orelse=[],
    )


def _simplify_loop(loop, target, changes):
    body = []
    for stmt in loop.body:
        if (
            isinstance(stmt, ast.If)
            and len(stmt.body) == 1
            and isinstance(stmt.body[0], ast.Continue)
            and stmt.orelse
            and all(
                isinstance(s, (ast.Expr, ast.Assign, ast.AugAssign))
                for s in stmt.orelse
            )
        ):
            changes.append(
                Change(
                    "flatten_loop",
                    target,
                    stmt.lineno,
                    "Keep the conditional continue. Remove its else and dedent the else body inside the loop.",
                )
            )
            body.extend([stmt, *stmt.orelse])
            stmt.orelse = []
        else:
            body.append(stmt)
    if len(body) > 1 and isinstance(body[-1], ast.Continue):
        changes.append(
            Change(
                "remove_continue",
                target,
                body[-1].lineno,
                "Remove only the unconditional continue at the very end of this loop.",
            )
        )
        body.pop()
    loop.body = body


def _local_names(fn):
    """Skip scopes where simple name substitution cannot prove binding identity."""
    nodes = list(ast.walk(fn))
    for node in nodes:
        if node is fn:
            continue
        if isinstance(node, COMPLEX_BINDINGS):
            return {}
        if isinstance(node, ast.Name) and node.id in {
            "locals",
            "vars",
            "eval",
            "exec",
            "dir",
            "globals",
            "super",
        }:
            return {}
    parameters = {n.arg for n in nodes if isinstance(n, ast.arg)}
    names = {}
    for node in nodes:
        if (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Store)
            and node.id not in parameters
        ):
            names.setdefault(node.id, node.lineno)
    return names


def _body_nodes(fn):
    # Decorators, annotations and defaults are outside the local binding scope.
    return ast.walk(ast.Module(body=fn.body, type_ignores=[]))


def _identifiers(fn):
    return {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}


def _accepts(tree, renames, code):
    """Undo only the planned, collision-free renames before comparing both files."""
    candidate = ast.parse(code)
    functions = _functions(candidate)
    for index, (fn, selected, reserved) in renames.items():
        if index >= len(functions):
            return False
        target = functions[index]
        mapping = {}
        for old, new in zip(_body_nodes(fn), _body_nodes(target)):
            if not isinstance(old, ast.Name) or old.id not in selected:
                continue
            if not isinstance(new, ast.Name):
                return False
            name = new.id
            if (
                name in reserved
                or len(name) < 2
                or unclear(name)
                or name.startswith("__")
            ):
                return False
            if mapping.setdefault(old.id, name) != name:
                return False
            new.id = old.id
        if mapping.keys() != selected or len(set(mapping.values())) != len(selected):
            return False
    return ast.dump(candidate) == ast.dump(tree)


def focus(source: str) -> Focus | None:
    tree = ast.parse(source)
    changes = []
    renames = {}
    for index, fn in enumerate(_functions(tree)):
        names = _local_names(fn)
        uses = Counter(n.id for n in _body_nodes(fn) if isinstance(n, ast.Name))
        reserved = _identifiers(fn) | {
            n.arg for n in ast.walk(fn) if isinstance(n, ast.arg)
        }
        body = fn.body
        replacements = {}

        def change(category, constraint, replacement, count=1):
            changes.append(Change(category, fn.name, stmt.lineno, constraint))
            replacements[i] = replacement
            if count == 2:
                replacements[i + 1] = []

        for i, stmt in enumerate(body):
            if i in replacements:
                continue
            following = body[i + 1] if i + 1 < len(body) else None
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
                _simplify_loop(stmt, fn.name, changes)
                continue
            if isinstance(stmt, ast.If) and len(stmt.body) == 1:
                merged = _merged_guards(stmt, following)
                if merged:
                    change(
                        "merge_guards",
                        "Join the two adjacent if tests with or in original order. Keep one identical return.",
                        [merged],
                        2,
                    )
                    continue
                first = stmt.body[0]
                if len(stmt.orelse) > 1:
                    continue
                other = stmt.orelse[0] if stmt.orelse else following
                if not isinstance(other, ast.Return):
                    continue
                if (
                    isinstance(first, ast.If)
                    and len(first.body) == 1
                    and isinstance(first.body[0], ast.Return)
                    and len(first.orelse) == 1
                    and ast.dump(first.orelse[0]) == ast.dump(other)
                ):
                    combined = ast.If(
                        test=ast.BoolOp(op=ast.And(), values=[stmt.test, first.test]),
                        body=first.body,
                        orelse=[],
                    )
                    change(
                        "reduce_nesting",
                        "Combine the two conditions with and in order. Keep one fallback return.",
                        [combined, other],
                        1 if stmt.orelse else 2,
                    )
                    continue
                if not isinstance(first, ast.Return):
                    continue
                if _truth_pair(other.value, first.value):
                    negated = _negated(stmt.test)
                    if negated:
                        change(
                            "negate_condition",
                            "Replace the False/True branches with return "
                            + ast.unparse(negated),
                            [ast.Return(value=negated)],
                            1 if stmt.orelse else 2,
                        )
                        continue
                if _boolean(stmt.test) and _truth_pair(first.value, other.value):
                    change(
                        "simplify_condition",
                        "Replace both branches with one return of the original test. Remove the if and else.",
                        [ast.Return(value=stmt.test)],
                        1 if stmt.orelse else 2,
                    )
                    continue
                if stmt.orelse:
                    stmt.orelse = []
                    change(
                        "reduce_nesting",
                        "Remove the else after return and dedent its return.",
                        [stmt, other],
                    )
            if isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.IfExp):
                expr = stmt.value
                if _truth_pair(expr.orelse, expr.body):
                    negated = _negated(expr.test)
                    if negated:
                        change(
                            "negate_condition",
                            "Replace the False/True expression with return "
                            + ast.unparse(negated),
                            [ast.Return(value=negated)],
                        )
                        continue
                if _boolean(expr.test) and _truth_pair(expr.body, expr.orelse):
                    change(
                        "simplify_expression",
                        "Replace the conditional expression with its boolean test.",
                        [ast.Return(value=expr.test)],
                    )
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and isinstance(following, ast.Return)
                and isinstance(following.value, ast.Name)
            ):
                name = stmt.targets[0].id
                if name in names and following.value.id == name and uses[name] == 2:
                    change(
                        "remove_redundancy",
                        f"Remove '{name}' and return its exact initializer directly, once.",
                        [ast.Return(value=stmt.value)],
                        2,
                    )
                    names.pop(name)

        # Apply disjoint replacements together so all indices refer to the original.
        fn.body = [
            node for i, stmt in enumerate(body) for node in replacements.get(i, [stmt])
        ]
        selected = {name for name in names if unclear(name) and uses[name] > 1}
        if selected:
            renames[index] = fn, selected, reserved
            for name, line in names.items():
                if name in selected:
                    changes.append(
                        Change("rename", fn.name, line, rename_constraint(name))
                    )

    if not changes:
        return None
    return Focus(tuple(changes), lambda code: _accepts(tree, renames, code))
