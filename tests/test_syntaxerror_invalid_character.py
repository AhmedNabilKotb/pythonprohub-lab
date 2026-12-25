"""Tests for errors.syntaxerror_invalid_character (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import unittest

from errors.syntaxerror_invalid_character import (
    normalize_pasted_code,
    scan_suspicious_characters,
)


class TestSyntaxErrorInvalidCharacter(unittest.TestCase):
    def test_invalid_unicode_tokens_raise_syntax_error(self) -> None:
        samples = [
            ("smart_quote", "x = \u201chello\u201d", "U+201C"),
            ("en_dash", "x = 5 \u2013 2", "U+2013"),
            ("zwsp", "x = 1\u200b", "U+200B"),
            ("nbsp", "x\u00a0=\u00a01", "U+00A0"),
            ("bom_mid", "x = 1\ufeff", "U+FEFF"),
            ("fullwidth_eq", "x \uff1d 1", "U+FF1D"),
        ]
        for label, src, expected_cp in samples:
            with self.subTest(label=label):
                with self.assertRaises(SyntaxError) as ctx:
                    compile(src, "<pasted>", "exec")
                self.assertIn(expected_cp, ctx.exception.msg)

    def test_normalize_pasted_code_compiles_and_executes(self) -> None:
        broken = "total\u00a0\uff1d\u00a0(10 \u2013 3)\u200b\nlabel = \u201cok\u201d\ufeff"
        fixed = normalize_pasted_code(broken)
        ns: dict[str, object] = {}
        exec(compile(fixed, "<cleaned>", "exec"), ns)
        self.assertEqual(ns["total"], 7)
        self.assertEqual(ns["label"], "ok")

    def test_homoglyph_identifier_compiles_silently_as_distinct_name(self) -> None:
        src = "payload = 1\np\u0430yload = 2\n"
        ns: dict[str, object] = {}
        exec(compile(src, "<homoglyph>", "exec"), ns)
        self.assertEqual(ns["payload"], 1)
        self.assertEqual(ns["p\u0430yload"], 2)
        findings = scan_suspicious_characters(src)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].codepoint, "U+0430")
        self.assertEqual(findings[0].line, 2)
        self.assertEqual(findings[0].column, 2)


if __name__ == "__main__":
    unittest.main()
