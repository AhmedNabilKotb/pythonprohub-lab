"""Safe decorator and callback dispatch helpers preventing TypeError: 'NoneType' object is not callable.

Companion code for:
https://pythonprohub.com/python-errors/typeerror-nonetype-object-is-not-callable/
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import wraps
from typing import Any, TypeVar

T = TypeVar("T")


def log_calls(fn: Callable[..., T]) -> Callable[..., T]:
    """Example decorator that preserves signature and explicitly returns the wrapper callable."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> T:
        return fn(*args, **kwargs)

    return wrapper


def dispatch_callback(
    handlers: Mapping[str, Callable[..., T] | None],
    event_name: str,
    *args: Any,
    fallback: Callable[..., T] | None = None,
    **kwargs: Any,
) -> T:
    """Invoke a mapped callback safely, raising KeyError/ValueError instead of NoneType TypeError."""
    handler = handlers.get(event_name)
    if handler is None:
        if fallback is not None:
            return fallback(*args, **kwargs)
        raise LookupError(f"No callable handler registered for event {event_name!r}")
    if not callable(handler):
        raise TypeError(f"Handler for {event_name!r} is {type(handler).__name__}, expected callable")
    return handler(*args, **kwargs)
