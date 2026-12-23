"""Helpers preventing OSError: [Errno 22] Invalid argument across Windows and POSIX.

Companion code for:
https://pythonprohub.com/python-errors/oserror-errno-22-invalid-argument-file-paths/
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

BIDI_CHARS = "\u202a\u202b\u202c\u202d\u202e\u200e\u200f\ufeff"

RESERVED_WINDOWS_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def strip_bidi_chars(value: str) -> str:
    """Remove invisible Unicode directional marks and BOM characters, then strip whitespace."""
    return "".join(ch for ch in value if ch not in BIDI_CHARS).strip()


def sanitize_filename(name: str, replacement: str = "_") -> str:
    """Sanitize a single filename component (not a directory path) for Windows and POSIX."""
    cleaned = strip_bidi_chars(name).strip("\"'").rstrip(". ")
    cleaned = re.sub(r'[\x00-\x1f<>:"/\\|?*]', replacement, cleaned)
    cleaned = re.sub(re.escape(replacement) + r"{2,}", replacement, cleaned)
    stem = cleaned.split(".")[0].upper()
    if stem in RESERVED_WINDOWS_NAMES or not cleaned:
        fallback = cleaned if cleaned else "untitled"
        cleaned = f"file_{fallback}"
    return cleaned[:200]


def parse_user_path(raw: str) -> Path:
    """Normalize user-supplied paths containing quotes, bidi characters, or file:// URIs."""
    cleaned = strip_bidi_chars(raw).strip("\"'").rstrip(". ")
    if cleaned.startswith("file://"):
        parsed = urlparse(cleaned)
        cleaned = unquote(parsed.path)
        if len(cleaned) >= 3 and cleaned[0] == "/" and cleaned[2] == ":":
            cleaned = cleaned[1:]
    return Path(cleaned)


def safe_fromtimestamp(ts: int | float) -> datetime:
    """Convert Unix seconds or milliseconds into a timezone-aware UTC datetime."""
    if abs(ts) > 1e11:
        ts = ts / 1000.0
    return datetime.fromtimestamp(ts, tz=timezone.utc)
