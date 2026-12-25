"""Helpers preventing OSError: [Errno 22] Invalid argument across Windows and POSIX.

Companion code for:
https://pythonprohub.com/python-errors/oserror-errno-22-invalid-argument-file-paths/
"""

from __future__ import annotations

import os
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
        "CONIN$",
        "CONOUT$",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
        "COM\u00b9",
        "COM\u00b2",
        "COM\u00b3",
        "LPT\u00b9",
        "LPT\u00b2",
        "LPT\u00b3",
    }
)


def strip_bidi_chars(value: str) -> str:
    """Remove invisible Unicode directional marks and BOM characters, then strip whitespace."""
    return "".join(ch for ch in value if ch not in BIDI_CHARS).strip()


def sanitize_filename(name: str, replacement: str = "_", max_len: int = 200) -> str:
    """Sanitize a single filename component (not a directory path) for Windows and POSIX.

    Preserves file extension when truncating long names, preserves valid dunder
    underscores (e.g., '__aux__.py', '__init__.py'), guards Windows reserved
    device stems matching Python 3.13+ ntpath.isreserved() (including superscripts
    COM1-COM3/LPT1-LPT3 and CONIN$/CONOUT$), and falls back to 'file_untitled'
    on degenerate symbol-only inputs (e.g., '***').
    """
    pre_cleaned = strip_bidi_chars(name).strip("\"'").rstrip(". ")
    if not pre_cleaned or re.sub(r'[\x00-\x1f<>:"/\\|?*]+', "", pre_cleaned).strip(". ") == "":
        return "file_untitled"

    # Collapse only consecutive illegal characters (preserves valid "__" in dunder names)
    cleaned = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', replacement, pre_cleaned).strip().rstrip(".")

    # Preserve extension on truncation when reasonable
    stem_full, ext = os.path.splitext(cleaned)
    if len(cleaned) > max_len:
        if 0 < len(ext) <= 20:
            allowed_stem = max(1, max_len - len(ext))
            stem_full = stem_full[:allowed_stem].rstrip(". ") or "file"
            cleaned = f"{stem_full}{ext}"
        else:
            cleaned = cleaned[:max_len].rstrip(". ")

    # Guard Windows reserved device stems (strip spaces only — never underscores)
    first_segment = cleaned.split(".")[0].strip(" ").upper()
    if first_segment in RESERVED_WINDOWS_NAMES:
        cleaned = f"file_{cleaned}"
        if len(cleaned) > max_len:
            stem_full, ext = os.path.splitext(cleaned)
            if 0 < len(ext) <= 20:
                cleaned = f"{stem_full[: max(1, max_len - len(ext))].rstrip('. ')}{ext}"
            else:
                cleaned = cleaned[:max_len].rstrip(". ")

    return cleaned


def parse_user_path(raw: str) -> Path:
    """Normalize user-supplied paths containing quotes, bidi characters, or file:// URIs.

    Preserves UNC network share hosts (e.g., 'file://server/share/report.csv' -> '//server/share/report.csv').
    On Python 3.13+, stdlib Path.from_uri() handles standard file:// URIs natively.
    """
    cleaned = strip_bidi_chars(raw).strip("\"'").rstrip(". ")
    if cleaned.startswith("file://"):
        parsed = urlparse(cleaned)
        path_part = unquote(parsed.path)
        netloc = unquote(parsed.netloc)
        if netloc and netloc.lower() != "localhost":
            return Path(f"//{netloc}{path_part}")
        # Strip leading slash before Windows drive letter (e.g., /C:/data.csv)
        if len(path_part) >= 3 and path_part[0] == "/" and path_part[2] == ":":
            path_part = path_part[1:]
        return Path(path_part)
    return Path(cleaned)


def safe_fromtimestamp(ts: int | float) -> datetime:
    """Convert Unix seconds or milliseconds into a timezone-aware UTC datetime."""
    if abs(ts) > 1e11:
        ts = ts / 1000.0
    return datetime.fromtimestamp(ts, tz=timezone.utc)
