"""Recognize small Python rewrites without evaluating the source."""

import ast
from collections import Counter

from .focus import Focus, rename_constraint, unclear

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


def _identifiers(fn):
    return {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}


def _rename(tree, fn, index, name, line):
    before = ast.dump(tree)
    used = _identifiers(fn) | {n.arg for n in ast.walk(fn) if isinstance(n, ast.arg)}

    def accepts(code: str) -> bool:
        candidate = ast.parse(code)
        functions = _functions(candidate)
        if index >= len(functions):
            return False
        target = functions[index]
        names = _identifiers(target)
        added = names - used
        if len(added) != 1 or name in names:
            return False
        new = added.pop()
        if len(new) < 2 or unclear(new) or new.startswith("__"):
            return False
        for node in ast.walk(target):
            if isinstance(node, ast.Name) and node.id == new:
                node.id = name
        return ast.dump(candidate) == before

    return Focus("rename", fn.name, line, rename_constraint(name), accepts)


def focus(source: str) -> Focus | None:
    tree = ast.parse(source)
    rename = None
    for index, fn in enumerate(_functions(tree)):
        names = _local_names(fn)
        uses = Counter(n.id for n in ast.walk(fn) if isinstance(n, ast.Name))
        body = fn.body

        def change(category, constraint, replacement, count=1):
            # Build a reference tree only for comparison. Qwen supplies the file.
            body[i : i + count] = replacement
            expected = ast.dump(tree)
            return Focus(
                category,
                fn.name,
                stmt.lineno,
                constraint,
                lambda code: ast.dump(ast.parse(code)) == expected,
            )

        for i, stmt in enumerate(body):
            following = body[i + 1] if i + 1 < len(body) else None
            if isinstance(stmt, ast.If) and len(stmt.body) == 1:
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
                    return change(
                        "reduce_nesting",
                        "Combine the two conditions with and in order. Keep one fallback return.",
                        [combined, other],
                        1 if stmt.orelse else 2,
                    )
                if not isinstance(first, ast.Return):
                    continue
                if _boolean(stmt.test) and _truth_pair(first.value, other.value):
                    return change(
                        "simplify_condition",
                        "Replace both branches with one return of the original test. Remove the if and else.",
                        [ast.Return(value=stmt.test)],
                        1 if stmt.orelse else 2,
                    )
                if stmt.orelse:
                    stmt.orelse = []
                    return change(
                        "reduce_nesting",
                        "Remove the else after return and dedent its return.",
                        [stmt, other],
                    )
            if isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.IfExp):
                expr = stmt.value
                if _boolean(expr.test) and _truth_pair(expr.body, expr.orelse):
                    return change(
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
                    return change(
                        "remove_redundancy",
                        f"Remove '{name}' and return its exact initializer directly, once.",
                        [ast.Return(value=stmt.value)],
                        2,
                    )
        if rename is None:
            for name, line in names.items():
                if unclear(name) and uses[name] > 1:
                    rename = fn, index, name, line
                    break
    return _rename(tree, *rename) if rename else None
