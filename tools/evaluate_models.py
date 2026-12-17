"""Compare read-only model proposals against small, fixed reference edits."""

import ast
from collections import Counter
from time import monotonic

from tree_sitter import Parser

from emendator import EmendatorError
from emendator.diagnostics import Diagnostics
from emendator.files import Source
from emendator.languages import JAVASCRIPT, PYTHON, TYPESCRIPT, javascript, typescript
from emendator.workflow import propose


def examples(language):
    """Use equivalent cases in all three languages. An empty tuple means keep."""
    python = language is PYTHON
    typed = language is TYPESCRIPT

    def function(name, parameters, body):
        if python:
            return f"def {name}({parameters}):\n" + "".join(
                f"    {line}\n" for line in body.splitlines()
            )
        if typed and parameters:
            parameters = ", ".join(
                f"{p}: " + ("number[]" if p == "prices" else "number")
                for p in parameters.split(", ")
            )
        return f"function {name}({parameters}) {{\n  {body}\n}}\n"

    end = "" if python else ";"
    const = "" if python else "const "
    for name, params, value in (
        ("identity", "value", "value"),
        ("area", "width, height", "width * height"),
        ("sample", "", "read() + read()"),
    ):
        yield name, function(name, params, f"return {value}{end}"), ()

    def total(name):
        body = (
            f"{name} = 0\nfor price in prices:\n    {name} += price\nreturn {name}"
            if python
            else f"let {name} = 0;\n  for (const price of prices) {{\n    {name} += price;\n  }}\n  return {name};"
        )
        return function("totalPrice", "prices", body)

    yield "accumulator", total("x"), tuple(
        total(name)
        for name in (
            "total",
            "sum",
            "totalPriceSum",
            "total_price",
            "totalCost",
            "total_cost",
        )
    )

    newline = "\n" if python else "\n  "

    def discount(name):
        body = (
            f"{const}{name} = price * quantity{end}{newline}"
            f"return {name} - {name} * rate{end}"
        )
        return function("discounted", "price, quantity, rate", body)

    yield "local", discount("x"), tuple(
        discount(name)
        for name in (
            "subtotal",
            "total",
            "total_price",
            "totalPrice",
            "gross",
            "grossPrice",
            "gross_price",
        )
    )

    for name, params, value in (
        ("double", "value", "value * 2"),
        ("fetch", "", "read()"),
    ):
        body = f"{const}result = {value}{end}{newline}return result{end}"
        yield name, function(name, params, body), (
            function(name, params, f"return {value}{end}"),
        )

    check = "value is None" if python else "value === null"
    params = "value"
    if typed:
        check = "value === 0"
    direct = function("matches", params, f"return {check}{end}")
    branches = (
        f"if {check}:\n    return True\nelse:\n    return False"
        if python
        else f"if ({check}) {{\n    return true;\n  }} else {{\n    return false;\n  }}"
    )
    yield "condition", function("matches", params, branches), (direct,)
    expression = f"True if {check} else False" if python else f"{check} ? true : false"
    yield "expression", function("matches", params, f"return {expression}{end}"), (
        direct,
    )

    guard = (
        "if value < 0:\n    return 0\nelse:\n    return value * 2"
        if python
        else "if (value < 0) {\n    return 0;\n  } else {\n    return value * 2;\n  }"
    )
    flat = guard.replace("else:\n    ", "").replace(
        " else {\n    return value * 2;\n  }", "\n  return value * 2;"
    )
    yield "nesting", function("score", "value", guard), (
        function("score", "value", flat),
    )


def structure(language, code):
    if language is PYTHON:
        return ast.dump(ast.parse(code))
    grammar = javascript.GRAMMAR if language is JAVASCRIPT else typescript.GRAMMAR

    def tree(node):
        if not node.children:
            return node.type, node.text
        return node.type, tuple(tree(c) for c in node.children if c.type != ";")

    return tree(Parser(grammar).parse(code.encode()).root_node)


def main():
    counts = Counter()
    start = monotonic()
    for language in (PYTHON, JAVASCRIPT, TYPESCRIPT):
        for name, code, expected in examples(language):
            diagnostics = Diagnostics()
            try:
                result = propose(
                    Source.from_text(code, language), language, diagnostics
                )
            except EmendatorError as exc:
                if not diagnostics.calls or diagnostics.calls[-1].result == "failed":
                    raise SystemExit(f"Model evaluation failed: {exc}") from None
                status = "blocked"
            else:
                if result is None:
                    status = "missed" if expected else "unchanged"
                else:
                    candidate = structure(language, result.code)
                    matches = any(candidate == structure(language, v) for v in expected)
                    status = "matched" if matches else "other"
            counts[status] += 1
            counts["requests"] += len(diagnostics.calls)
            counts["tokens"] += sum(
                (call.tokens_in or 0) + (call.tokens_out or 0)
                for call in diagnostics.calls
            )
            print(
                language.name,
                name,
                status,
                [c.result for c in diagnostics.calls],
                flush=True,
            )
    print(dict(counts), f"{monotonic() - start:.1f}s")


if __name__ == "__main__":
    main()
