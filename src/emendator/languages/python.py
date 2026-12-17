"""Inspect Python without importing the module or evaluating its annotations."""

import ast
import io
import tokenize

from .. import EmendatorError


def encoding(data: bytes) -> str:
    try:
        return tokenize.detect_encoding(io.BytesIO(data).readline)[0]
    except SyntaxError as exc:
        raise EmendatorError(f"Invalid Python encoding: {exc.msg}") from exc


def signature(source: str) -> tuple:
    try:
        compile(source, "<source>", "exec", dont_inherit=True)
        tree = ast.parse(source)
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        comments = tuple(t.string for t in tokens if t.type == tokenize.COMMENT)
    except SyntaxError as exc:
        raise EmendatorError(f"Invalid Python at line {exc.lineno}: {exc.msg}") from exc
    except tokenize.TokenError as exc:
        raise EmendatorError(f"Invalid Python tokens: {exc.args[0]}") from exc

    nodes = list(ast.walk(tree))
    imports = tuple(
        ast.dump(n) for n in nodes if isinstance(n, (ast.Import, ast.ImportFrom))
    )
    functions = []
    for fn in nodes:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        doc = ast.get_docstring(fn, clean=False)
        body = fn.body[1:] if doc is not None else fn.body
        stub = all(
            isinstance(s, ast.Pass)
            or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
            for s in body
        )
        exits = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Return):
                exits.add("return value" if node.value is not None else "return")
            if isinstance(node, (ast.Yield, ast.YieldFrom)):
                exits.add("yield")

        fn.body = []
        functions.append((ast.dump(fn), doc, stub, exits))
    return ast.dump(tree), functions, imports, comments
