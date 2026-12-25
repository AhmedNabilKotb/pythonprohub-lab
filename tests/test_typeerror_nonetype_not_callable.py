"""Tests for errors.typeerror_nonetype_not_callable (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import unittest

from errors.typeerror_nonetype_not_callable import dispatch_callback, log_calls


class TestTypeErrorNoneTypeNotCallable(unittest.TestCase):
    def test_broken_decorator_missing_return_raises_type_error(self) -> None:
        def broken_decorator(fn):
            def wrapper(*args, **kwargs):
                return fn(*args, **kwargs)
            # missing: return wrapper

        @broken_decorator
        def greet() -> str:
            return "hello"

        with self.assertRaises(TypeError) as ctx:
            greet()
        self.assertIn("'NoneType' object is not callable", str(ctx.exception))

    def test_fixed_log_calls_decorator_preserves_callable_and_name(self) -> None:
        @log_calls
        def greet(name: str) -> str:
            return f"hello {name}"

        self.assertEqual(greet("world"), "hello world")
        self.assertEqual(greet.__name__, "greet")

    def test_shadowed_method_attribute_raises_type_error(self) -> None:
        class Processor:
            def __init__(self) -> None:
                self.validate = None  # shadows def validate(self)

            def validate(self) -> bool:
                return True

        proc = Processor()
        with self.assertRaises(TypeError) as ctx:
            proc.validate()
        self.assertIn("'NoneType' object is not callable", str(ctx.exception))

    def test_dispatch_callback_handles_missing_and_non_callable(self) -> None:
        handlers = {"ping": lambda x: f"pong:{x}", "disabled": None}
        self.assertEqual(dispatch_callback(handlers, "ping", 42), "pong:42")
        self.assertEqual(
            dispatch_callback(handlers, "missing", 9, fallback=lambda v: f"fallback:{v}"),
            "fallback:9",
        )
        with self.assertRaises(LookupError):
            dispatch_callback(handlers, "disabled")
        with self.assertRaises(TypeError):
            dispatch_callback({"bad": "not_callable"}, "bad")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
