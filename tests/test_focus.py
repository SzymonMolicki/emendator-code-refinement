"""Verify proposed transformations structurally, without running any source."""

import unittest

from emendator.languages import JAVASCRIPT, PYTHON, TYPESCRIPT


class FocusTests(unittest.TestCase):
    def check(self, language, category, source, expected, *invalid):
        focus = language.focus(source)
        self.assertIsNotNone(focus)
        self.assertEqual(focus.category, category)
        self.assertEqual(language.signature(source), language.signature(expected))
        self.assertTrue(focus.accepts(expected))
        for candidate in invalid:
            with self.subTest(candidate=candidate):
                self.assertFalse(focus.accepts(candidate))

    def test_python_rename_stays_in_one_function_and_avoids_capture(self):
        source = (
            "def cost(price):\n    x = price * 2\n    return x + fee\n"
            "def other():\n    return 3\n"
        )
        self.check(
            PYTHON,
            "rename",
            source,
            source.replace("x", "subtotal"),
            source.replace("x", "price"),
            source.replace("x", "fee"),
            source.replace("x", "subtotal").replace("return 3", "return 4"),
            source.replace("x =", "subtotal ="),
        )

    def test_python_no_simple_rename_in_dynamic_or_nested_scope(self):
        for body in (
            "x = 1\n    return locals()['x'] + x",
            "x = 1\n    return [x for x in values]",
            "x = 1\n    return lambda: x",
            "global x\n    x = 1\n    return x",
        ):
            with self.subTest(body=body):
                self.assertIsNone(PYTHON.focus(f"def f():\n    {body}\n"))

    def test_python_comparison_must_keep_boolean_conversion(self):
        source = "def f(a):\n    if a > 0:\n        return True\n    else:\n        return False\n"
        self.check(
            PYTHON,
            "reduce_nesting",
            source,
            source.replace("else:\n        ", ""),
            "def f(a):\n    return a > 0\n",
        )

    def test_python_only_inline_once_without_a_type_annotation(self):
        source = "def f():\n    result = read()\n    return result\n"
        self.check(
            PYTHON,
            "remove_redundancy",
            source,
            "def f():\n    return read()\n",
            "def f():\n    return read() + read()\n",
        )
        self.assertIsNone(PYTHON.focus(source.replace("result =", "result: int =")))

    def test_python_boolean_expression(self):
        source = "def f(a):\n    return True if a is None else False\n"
        self.check(
            PYTHON,
            "simplify_expression",
            source,
            "def f(a):\n    return a is None\n",
            "def f(a):\n    return a == None\n",
        )

    def test_combine_guards_only_in_the_original_order(self):
        source = (
            "def f(active, price):\n    if active:\n        if price > 100:\n"
            "            return price * 0.9\n        else:\n            return price\n"
            "    else:\n        return price\n"
        )
        flat = (
            "def f(active, price):\n    if active and price > 100:\n"
            "        return price * 0.9\n    return price\n"
        )
        self.check(
            PYTHON,
            "reduce_nesting",
            source,
            flat,
            flat.replace("active and price > 100", "price > 100 and active"),
        )
        before = (
            "function f(a,b){if(a){if(b>0){return 1;}else{return 0;}}else{return 0;}}"
        )
        after = "function f(a,b){if(a && b>0){return 1;}return 0;}"
        self.check(
            JAVASCRIPT,
            "reduce_nesting",
            before,
            after,
            after.replace("&&", "||"),
        )
        with_else = "function f(a,b){if(a && b>0){return 1;}else{return 0;}}"
        self.check(
            JAVASCRIPT,
            "reduce_nesting",
            before,
            with_else,
            with_else.replace("return 0", "return 2"),
            with_else.replace("a && b>0", "b>0 && a"),
        )

    def test_javascript_loop_rename_preserves_keys_and_other_bindings(self):
        source = "function f(data){for (const x of data) { use(x.x); } return data.x;}"
        expected = source.replace("const x", "const entry").replace(
            "use(x", "use(entry"
        )
        self.check(
            JAVASCRIPT,
            "rename",
            source,
            expected,
            expected.replace(".x", ".entry"),
            expected.replace("entry", "data"),
            expected.replace("use(entry", "use(x"),
        )
        self.assertIsNone(JAVASCRIPT.focus("function f(){const x = 1; return {x};}"))

    def test_typescript_local_types_and_references_must_stay_intact(self):
        source = "function f(a: number){const x: number = a * 2; return x + 1;}"
        expected = source.replace("x", "cost")
        self.check(
            TYPESCRIPT,
            "rename",
            source,
            expected,
            expected.replace("cost: number", "cost: any"),
            expected.replace("a * 2", "'free'"),
            expected.replace("return cost", "return x"),
        )

    def test_no_focus_for_already_clear_or_effectful_expressions(self):
        for lang, source in (
            (PYTHON, "def f():\n    return read() + read()\n"),
            (JAVASCRIPT, "function f(value) { return value ? true : false; }"),
            (TYPESCRIPT, "function f(a: number){return a * 2;}"),
        ):
            with self.subTest(language=lang.name):
                self.assertIsNone(lang.focus(source))
