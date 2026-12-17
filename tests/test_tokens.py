"""Verify offline token counts and the boundary for a complete replacement."""

import json
import unittest

from emendator import EmendatorError
from emendator.tokens import (
    EDIT_HEADROOM,
    LLAMA,
    QWEN,
    TEMPLATE_RESERVE,
    count_tokens,
    reply_limit,
)


class TokenTests(unittest.TestCase):
    def test_numeric_literals_use_the_target_model_vocabulary(self):
        self.assertEqual(count_tokens(LLAMA, "123456"), 2)
        self.assertEqual(count_tokens(QWEN, "123456"), 6)
        for model in (LLAMA, QWEN):
            self.assertGreater(count_tokens(model, "<|endoftext|>"), 1)

    def test_budget_includes_json_escaping_and_the_full_response(self):
        system = "Apply all language rules."
        source = 'label = "café"\n' * 300
        user = json.dumps(
            {"source": source, "action": "edit", "instructions": "Rename label."},
            ensure_ascii=False,
        )
        replacement = json.dumps({"code": source}, ensure_ascii=False)
        prompt = count_tokens(QWEN, system) + count_tokens(QWEN, user)
        needed = count_tokens(QWEN, replacement) + EDIT_HEADROOM
        boundary = prompt + TEMPLATE_RESERVE + needed
        self.assertEqual(
            reply_limit(QWEN, boundary, system, user, source=source), needed
        )
        with self.assertRaisesRegex(EmendatorError, str(boundary)):
            reply_limit(QWEN, boundary - 1, system, user, source=source)
