"""Cross-platform helpers preventing PermissionError: [Errno 13] Permission denied.

Companion code for:
https://pythonprohub.com/python-errors/permissionerror-errno-13-permission-denied/
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path


def resolve_output_file(target: str | Path, default_name: str = "output.txt") -> Path:
    """Ensure a target path points to a file, avoiding Windows Errno 13 / POSIX Errno 21 on directories.

    Also treats non-existent paths ending with '/' or '\\' as directory intents.
    """
    raw = str(target)
    path = Path(target)
    if raw.endswith(("/", "\\")) or path.is_dir():
        return path / default_name
    return path


def atomic_write_text(
    target: str | Path,
    content: str,
    *,
    encoding: str = "utf-8",
    retries: int = 3,
    delay_seconds: float = 0.05,
) -> Path:
    """Write text via temp file + atomic replace, retrying briefly on transient OS locks."""
    dest = Path(target)
    if dest.is_dir():
        raise IsADirectoryError(f"Expected a file path, got directory: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=str(dest.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())

        last_err: PermissionError | None = None
        for attempt in range(max(1, retries)):
            try:
                os.replace(tmp_path, dest)
                return dest
            except PermissionError as exc:
                last_err = exc
                if attempt < retries - 1:
                    time.sleep(delay_seconds * (attempt + 1))
        assert last_err is not None
        raise last_err
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
