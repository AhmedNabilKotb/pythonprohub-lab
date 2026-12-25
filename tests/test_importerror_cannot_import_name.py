"""Tests for errors.importerror_cannot_import_name (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from errors.importerror_cannot_import_name import (
    diagnose_import_shadowing,
    find_case_collisions,
)


class TestImportErrorCannotImportName(unittest.TestCase):
    def test_circular_import_raises_import_error_in_subprocess(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "mod_a.py").write_text("from mod_b import B\nclass A:\n    pass\n", encoding="utf-8")
            Path(tmp, "mod_b.py").write_text("from mod_a import A\nclass B:\n    pass\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-c", "import mod_a"],
                cwd=tmp,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("ImportError", proc.stderr)
            self.assertIn("cannot import name 'A' from", proc.stderr)

    def test_type_checking_guard_breaks_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "mod_a.py").write_text(
                "from __future__ import annotations\n"
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                "    from mod_b import B\n"
                "class A:\n"
                "    def link(self, other: B) -> B:\n"
                "        return other\n",
                encoding="utf-8",
            )
            Path(tmp, "mod_b.py").write_text(
                "from mod_a import A\nclass B:\n    owner = A()\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, "-c", "import mod_a, mod_b; print('OK')"],
                cwd=tmp,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "OK")

    def test_diagnose_import_shadowing_finds_local_file_and_dotted_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shadow = Path(tmp, "json.py")
            shadow.write_text("# accidental shadow\n", encoding="utf-8")
            found = diagnose_import_shadowing("json", [tmp])
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].resolve(), shadow.resolve())
            urllib_shadow = Path(tmp, "urllib.py")
            urllib_shadow.write_text("# shadows stdlib urllib\n", encoding="utf-8")
            found_dotted = diagnose_import_shadowing("urllib.parse", [tmp])
            self.assertEqual(len(found_dotted), 1)
            self.assertEqual(found_dotted[0].resolve(), urllib_shadow.resolve())

    def test_find_case_collisions_on_case_sensitive_fs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp, "Config.py")
            p2 = Path(tmp, "config.py")
            p1.write_text("X = 1\n", encoding="utf-8")
            p2.write_text("X = 2\n", encoding="utf-8")
            # On case-insensitive Windows/macOS, p2 overwrites p1 so only 1 directory entry exists
            collisions = find_case_collisions(tmp)
            entries = [e.name for e in Path(tmp).iterdir()]
            if len(entries) == 2:
                self.assertIn("config.py", collisions)
            else:
                self.assertEqual(collisions, {})


if __name__ == "__main__":
    unittest.main()
