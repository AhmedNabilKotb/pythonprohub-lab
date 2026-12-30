"""Hardened helpers preventing OSError: [Errno 22] Invalid argument across Windows and POSIX.

Companion code for:
https://pythonprohub.com/python-errors/oserror-errno-22-invalid-argument-file-paths/
"""

from __future__ import annotations

import math
import ntpath
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import BinaryIO
from urllib.parse import unquote, urlparse

# Includes legacy LRE/RLE/PDF/RLO/LRO marks, modern bidi isolates (U+2066..U+2069),
# Arabic letter mark (U+061C), LRM/RLM, and BOM (U+FEFF).
BIDI_CHARS = (
    "\u202a\u202b\u202c\u202d\u202e"
    "\u2066\u2067\u2068\u2069"
    "\u200e\u200f\u061c\ufeff"
)

_ILLEGAL_CHARS_RE = re.compile(r'[\x00-\x1f\x7f-\x9f<>:"/\\|?*]+')
_SURROGATE_RE = re.compile(r"[\ud800-\udfff]+")
_WINDOWS_RESERVED_CHARS = frozenset('<>:"/\\|?*')
_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)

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
    """Remove invisible Unicode directional marks, isolates, and BOMs, then trim whitespace."""
    return "".join(ch for ch in value if ch not in BIDI_CHARS).strip()


def _strip_outer_quotes_and_bidi(value: str) -> str:
    """Repeatedly remove surrounding whitespace, bidi/BOM markers, and wrapping quotes."""
    current = value
    while True:
        updated = strip_bidi_chars(current).strip("\"'")
        if updated == current:
            return updated
        current = updated


def _truncate_utf8(text: str, max_chars: int, max_bytes: int) -> str:
    """Truncate text to at most max_chars characters and max_bytes UTF-8 bytes safely."""
    clipped = text[:max_chars]
    encoded = clipped.encode("utf-8")
    if len(encoded) <= max_bytes:
        return clipped
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _validate_sanitizer_args(replacement: str, max_len: int, max_bytes: int) -> None:
    if max_len < 16:
        raise ValueError(f"max_len must be >= 16, got {max_len}")
    if max_bytes < 32:
        raise ValueError(f"max_bytes must be >= 32, got {max_bytes}")
    if replacement and (
        _ILLEGAL_CHARS_RE.search(replacement)
        or _SURROGATE_RE.search(replacement)
        or any(ch in BIDI_CHARS for ch in replacement)
    ):
        raise ValueError(f"Unsafe replacement string: {replacement!r}")


def _cap_filename_preserving_ext(name: str, max_len: int, max_bytes: int) -> str:
    """Apply both character and UTF-8 byte caps while preserving a reasonable extension."""
    effective_bytes = min(255, max_bytes)
    stem_full, ext = os.path.splitext(name)
    ext_bytes = len(ext.encode("utf-8"))
    if len(name) <= max_len and len(name.encode("utf-8")) <= effective_bytes:
        return name.rstrip(". ")
    if 0 < len(ext) <= 20 and ext_bytes <= min(40, effective_bytes - 1):
        allowed_chars = max(1, max_len - len(ext))
        allowed_bytes = max(1, effective_bytes - ext_bytes)
        short_stem = _truncate_utf8(stem_full, allowed_chars, allowed_bytes).rstrip(". ") or "file"
        return f"{short_stem}{ext}".rstrip(". ")
    return _truncate_utf8(name, max_len, effective_bytes).rstrip(". ") or "file_untitled"


def is_windows_reserved_name(name: str) -> bool:
    """Match Python 3.13+ ntpath.isreserved() across Python 3.10-3.14+."""
    nt_isreserved = getattr(ntpath, "isreserved", None)
    if nt_isreserved is not None:
        return bool(nt_isreserved(name))
    if not name:
        return False
    tail = ntpath.splitroot(name)[2].replace("/", "\\")
    for part in reversed(tail.split("\\")):
        if part[-1:] in (".", " ") and part not in (".", ".."):
            return True
        if any(ord(ch) < 32 or ch in _WINDOWS_RESERVED_CHARS for ch in part):
            return True
        if part.partition(".")[0].rstrip(" ").upper() in RESERVED_WINDOWS_NAMES:
            return True
    return False


def sanitize_filename(
    name: str,
    replacement: str = "_",
    max_len: int = 200,
    max_bytes: int = 255,
) -> str:
    """Sanitize a single filename component (never a full directory path) for Windows and POSIX.

    Hardening guarantees:
    - Validates replacement characters and max_len/max_bytes bounds.
    - Replaces lone UTF-16 surrogates, normalizes NFC, strips bidi isolates (U+2066..U+2069),
      U+061C, BOM, ASCII DEL (0x7F), and C1 controls (0x80..0x9F).
    - Collapses only consecutive illegal character runs (preserving '__init__.py' / '__aux__.py').
    - Strips trailing dots AND spaces at every stage so is_windows_reserved_name(result) stays False
      even when replacement="".
    - Caps both character count and UTF-8 byte length (<= 255 bytes) while preserving extensions.
    - Guards Windows reserved stems matching Python 3.13+ ntpath.isreserved() on Python 3.10+.
    """
    _validate_sanitizer_args(replacement, max_len, max_bytes)

    pre_cleaned = _SURROGATE_RE.sub(replacement, name)
    pre_cleaned = unicodedata.normalize("NFC", pre_cleaned)
    pre_cleaned = _strip_outer_quotes_and_bidi(pre_cleaned).rstrip(". ")

    if not pre_cleaned or pre_cleaned in {".", ".."}:
        return "file_untitled"
    if _ILLEGAL_CHARS_RE.sub("", pre_cleaned).strip(". ") == "":
        return "file_untitled"

    cleaned = _ILLEGAL_CHARS_RE.sub(replacement, pre_cleaned).strip().rstrip(". ")
    if not cleaned or cleaned in {".", ".."}:
        return "file_untitled"

    cleaned = _cap_filename_preserving_ext(cleaned, max_len, max_bytes)
    if not cleaned or cleaned in {".", ".."}:
        return "file_untitled"

    # Guard Windows reserved device stems (strip spaces only — never underscores)
    first_segment = cleaned.partition(".")[0].rstrip(" ").upper()
    if first_segment in RESERVED_WINDOWS_NAMES or is_windows_reserved_name(cleaned):
        cleaned = f"file_{cleaned}"
        cleaned = _cap_filename_preserving_ext(cleaned, max_len, max_bytes)

    return cleaned or "file_untitled"


def safe_output_path(
    base_dir: str | Path,
    untrusted_name: str,
    *,
    default_ext: str = "",
) -> Path:
    """Resolve an untrusted filename strictly inside base_dir without traversal or Errno 22.

    Strips legacy browser prefixes like 'C:\\fakepath\\' and directory components before
    sanitizing the basename and verifying containment with Path.is_relative_to().
    """
    base_resolved = Path(base_dir).expanduser().resolve()
    stripped = _strip_outer_quotes_and_bidi(untrusted_name)
    parts = [seg for seg in re.split(r"[/\\]+", stripped) if seg]
    leaf = parts[-1] if parts else ""
    safe_name = sanitize_filename(leaf)
    if default_ext:
        norm_ext = default_ext if default_ext.startswith(".") else f".{default_ext}"
        if not safe_name.lower().endswith(norm_ext.lower()):
            safe_name = sanitize_filename(f"{safe_name}{norm_ext}")
    candidate = (base_resolved / safe_name).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise ValueError(f"Resolved path escapes base directory: {candidate}")
    return candidate


def parse_user_path(raw: str) -> Path:
    """Normalize user-supplied paths containing quotes, inner spaces, bidi chars, or file:// URIs.

    Preserves UNC network share hosts (e.g., 'file://server/share/report.csv' -> '//server/share/report.csv').
    On Python 3.13+, stdlib Path.from_uri() handles standard file:// URIs natively.
    """
    cleaned = _strip_outer_quotes_and_bidi(raw).rstrip(". ")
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


def safe_seek(fh: BinaryIO, offset: int, whence: int = os.SEEK_SET) -> int:
    """Clamp binary file seeks to >= 0 across SEEK_SET, SEEK_CUR, and SEEK_END."""
    if whence == os.SEEK_SET:
        target = offset
    elif whence == os.SEEK_CUR:
        target = fh.tell() + offset
    elif whence == os.SEEK_END:
        end_pos = fh.seek(0, os.SEEK_END)
        target = end_pos + offset
    else:
        raise ValueError(f"Invalid whence value: {whence!r}")
    return fh.seek(max(0, target), os.SEEK_SET)


def safe_fromtimestamp(ts: int | float) -> datetime:
    """Convert Unix s / ms / us / ns (including pre-1970 negative epochs) into UTC datetime."""
    if isinstance(ts, bool):
        raise TypeError("Timestamp must be int or float, not bool")
    if not math.isfinite(ts):
        raise ValueError(f"Timestamp must be finite, got {ts!r}")

    abs_ts = abs(ts)
    if abs_ts >= 1e17:
        seconds = ts / 1_000_000_000.0
    elif abs_ts >= 1e14:
        seconds = ts / 1_000_000.0
    elif abs_ts >= 1e11:
        seconds = ts / 1_000.0
    else:
        seconds = float(ts)

    return _EPOCH_UTC + timedelta(seconds=seconds)
