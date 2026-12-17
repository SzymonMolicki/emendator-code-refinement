"""Verify proposed transformations structurally, without running any source."""

import unittest

from emendator.languages import JAVASCRIPT, PYTHON, TYPESCRIPT


class FocusTests(unittest.TestCase):
    def check(self, language, category, source, expected, *invalid):
        focus = language.focus(source)
        self.assertIsNotNone(focus)
        self.assertEqual([c.category for c in focus.changes], [category])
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

    def test_multiple_renames_are_distinct_within_each_scope(self):
        for language, before in [
            (
                PYTHON,
                "def cost(price):\n    x = price + 1\n    y = x * 2\n    return y - x\n",
            ),
            (JAVASCRIPT, "function cost(price){let x=price+1;let y=x*2;return y-x;}\n"),
            (
                TYPESCRIPT,
                "function cost(price:number){let x=price+1;let y=x*2;return y-x;}\n",
            ),
        ]:
            with self.subTest(language=language.name):
                source = before + before.replace("cost", "fee")
                focus = language.focus(source)
                self.assertEqual(len(focus.changes), 4)
                after = source.replace("x", "base").replace("y", "gross")
                self.assertTrue(focus.accepts(after))
                self.assertTrue(focus.accepts(after.replace("gross", "doubled")))
                self.assertFalse(focus.accepts(after.replace("gross", "base")))
                self.assertFalse(focus.accepts(after.replace("gross", "price")))
                self.assertFalse(focus.accepts(after.replace("gross", "y", 1)))
                self.assertFalse(focus.accepts(after.replace("base", "gross", 1)))

    def test_mixed_guard_variants_in_separate_functions(self):
        fn = "function f(a,b){if(a){if(b>0){return 1;}else{return 0;}}else{return 0;}}"
        source = fn + fn.replace("function f", "function g")
        after = (
            "function f(a,b){if(a && b>0){return 1;}else{return 0;}}"
            "function g(a,b){if(a && b>0){return 1;}return 0;}"
        )
        focus = JAVASCRIPT.focus(source)
        self.assertTrue(focus.accepts(after))
        self.assertFalse(focus.accepts(after.replace("&&", "||", 1)))

    def test_python_default_and_local_with_same_spelling(self):
        before = "def fee(value=x):\n    x = value * 2\n    return x + 1\n"
        after = before.replace("x =", "rate =").replace("return x", "return rate")
        self.check(
            PYTHON, "rename", before, after, after.replace("value=x", "value=rate")
        )

    def test_nested_function_before_outer_simplification(self):
        before = (
            "function outer(flag){function inner(){const x = read();return x;}"
            "return flag === 1 ? true : false;}"
        )
        after = (
            "function outer(flag){function inner(){return read();}return flag === 1;}"
        )
        for language in (JAVASCRIPT, TYPESCRIPT):
            focus = language.focus(before)
            self.assertEqual(len(focus.changes), 2)
            self.assertTrue(focus.accepts(after))
            self.assertFalse(focus.accepts(after.replace("read()", "read(1)")))

    def test_merge_guards_preserves_short_circuit_order(self):
        before = "def fee():\n    if first():\n        return 0\n    if second():\n        return 0\n    return 3\n"
        after = (
            "def fee():\n    if first() or second():\n        return 0\n    return 3\n"
        )
        self.check(
            PYTHON,
            "merge_guards",
            before,
            after,
            after.replace("first() or second()", "second() or first()"),
            after.replace("or", "and"),
        )
        self.assertIsNone(PYTHON.focus(before.replace("return 0", "return False", 1)))
        before = (
            "function fee(){if(first()){return 0;}if(second()){return 0;}return 3;}"
        )
        after = "function fee(){if(first() || second()){return 0;}return 3;}"
        for language in (JAVASCRIPT, TYPESCRIPT):
            self.check(
                language,
                "merge_guards",
                before,
                after,
                after.replace("first() || second()", "second() || first()"),
                after.replace("||", "&&"),
            )
            self.assertIsNone(language.focus(before.replace("return 0", "return 1", 1)))

    def test_negation_preserves_comparison_semantics(self):
        self.check(
            PYTHON,
            "negate_condition",
            "def f(a):\n    if a < 0:\n        return False\n    return True\n",
            "def f(a):\n    return not a < 0\n",
            "def f(a):\n    return a >= 0\n",
        )
        self.check(
            PYTHON,
            "negate_condition",
            "def f(a):\n    return False if a in items else True\n",
            "def f(a):\n    return a not in items\n",
            "def f(a):\n    return a is not items\n",
        )
        for language in (JAVASCRIPT, TYPESCRIPT):
            self.check(
                language,
                "negate_condition",
                "function f(a){if(a<0){return false;}return true;}",
                "function f(a){return !(a<0);}",
                "function f(a){return a>=0;}",
            )
            self.check(
                language,
                "negate_condition",
                "function f(a){return a===null?false:true;}",
                "function f(a){return a!==null;}",
                "function f(a){return a!=null;}",
            )

    def test_loop_changes_work_together_and_preserve_iteration(self):
        before = (
            "def f(items):\n    for item in items:\n        if skip(item):\n"
            "            continue\n        else:\n            use(item)\n"
            "        continue\n    else:\n        finish()\n"
        )
        after = before.replace(
            "        else:\n            use(item)\n        continue",
            "        use(item)",
        )
        js = "function f(items){for(const item of items){if(skip(item)){continue;}else{use(item);}continue;}}"
        flat = js.replace("else{use(item);}continue;", "use(item);")
        for language, original, expected in [
            (PYTHON, before, after),
            (JAVASCRIPT, js, flat),
            (TYPESCRIPT, js, flat),
        ]:
            with self.subTest(language=language.name):
                focus = language.focus(original)
                self.assertEqual(
                    [c.category for c in focus.changes],
                    ["flatten_loop", "remove_continue"],
                )
                self.assertTrue(focus.accepts(expected))
                self.assertFalse(focus.accepts(expected.replace("continue", "break")))
                self.assertFalse(
                    focus.accepts(expected.replace("use(item)", "use(items)"))
                )
                self.assertFalse(focus.accepts(original))

    def test_ignore_required_jumps_and_block_scoped_declarations(self):
        for code in (
            "def f(items):\n    for item in items:\n        continue\n",
            "def f():\n    while ready():\n        if skip():\n            continue\n        use()\n",
        ):
            self.assertIsNone(PYTHON.focus(code))
        for language in (JAVASCRIPT, TYPESCRIPT):
            for code in (
                "function f(){while(ready()){continue;}}",
                "function f(){outer:while(ready()){use();continue outer;}}",
                "function f(){while(ready()){if(skip()){continue;}else{let local = read();}}}",
            ):
                self.assertIsNone(language.focus(code))

    def test_moved_expression_cannot_absorb_the_next_statement(self):
        before = (
            "function f(){while(ready()){if(skip()){continue;}else{use()}(next)();}}"
        )
        after = before.replace("else{use()}", "use();")
        self.check(
            JAVASCRIPT, "flatten_loop", before, after, after.replace("use();", "use()")
        )
