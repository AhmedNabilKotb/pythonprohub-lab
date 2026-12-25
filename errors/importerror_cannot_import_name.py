"""Diagnostics for ImportError: cannot import name (shadowing & case traps).

Companion code for:
https://pythonprohub.com/python-errors/importerror-cannot-import-name/
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def diagnose_import_shadowing(module_name: str, search_paths: list[str | Path] | None = None) -> list[Path]:
    """Find local .py files or package directories that shadow a module (including dotted names) on sys.path."""
    top_level = module_name.split(".")[0]
    paths = [Path(p or os.getcwd()) for p in (search_paths if search_paths is not None else sys.path)]
    matches: list[Path] = []
    seen: set[Path] = set()

    for base in paths:
        if not base.is_dir():
            continue
        file_candidate = base / f"{top_level}.py"
        pkg_candidate = base / top_level / "__init__.py"
        for candidate in (file_candidate, pkg_candidate):
            resolved = candidate.resolve()
            if candidate.is_file() and resolved not in seen:
                seen.add(resolved)
                matches.append(candidate)
    return matches


def find_case_collisions(directory: str | Path) -> dict[str, list[str]]:
    """Detect filenames differing only by case (safe on Linux ext4, crashes on Windows/macOS)."""
    root = Path(directory)
    buckets: dict[str, list[str]] = {}
    if not root.is_dir():
        return {}
    for entry in sorted(root.iterdir()):
        key = entry.name.lower()
        buckets.setdefault(key, []).append(entry.name)
    return {k: v for k, v in buckets.items() if len(v) > 1}
