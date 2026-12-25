"""Tests for errors.permissionerror_errno_13 (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import errno
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from errors.permissionerror_errno_13 import atomic_write_text, resolve_output_file


class TestPermissionErrorErrno13(unittest.TestCase):
    def test_open_directory_platform_divergence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            if sys.platform == "win32":
                with self.assertRaises(PermissionError) as ctx:
                    open(tmp, "r", encoding="utf-8")
                self.assertEqual(ctx.exception.errno, errno.EACCES)
            else:
                with self.assertRaises(IsADirectoryError) as ctx:
                    open(tmp, "r", encoding="utf-8")
                self.assertEqual(ctx.exception.errno, errno.EISDIR)

    def test_resolve_output_file_appends_default_for_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            resolved = resolve_output_file(tmp, "report.csv")
            self.assertEqual(resolved, Path(tmp) / "report.csv")
            non_existent_dir = f"{tmp}/new_subdir/"
            self.assertEqual(resolve_output_file(non_existent_dir, "report.csv"), Path(tmp) / "new_subdir" / "report.csv")
            explicit = Path(tmp) / "custom.csv"
            self.assertEqual(resolve_output_file(explicit, "report.csv"), explicit)

    def test_readonly_file_raises_permission_error(self) -> None:
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("Root user bypasses POSIX read-only permission bits")
        with tempfile.TemporaryDirectory() as tmp:
            ro = Path(tmp) / "locked.txt"
            ro.write_text("original", encoding="utf-8")
            os.chmod(ro, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            try:
                with self.assertRaises(PermissionError) as ctx:
                    ro.write_text("overwrite", encoding="utf-8")
                self.assertEqual(ctx.exception.errno, errno.EACCES)
            finally:
                os.chmod(ro, stat.S_IRUSR | stat.S_IWUSR)

    def test_missing_execute_bit_raises_permission_error_on_posix(self) -> None:
        if sys.platform == "win32":
            self.skipTest("POSIX execute-bit semantics apply to Ubuntu and macOS")
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "task.sh"
            script.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            os.chmod(script, stat.S_IRUSR | stat.S_IWUSR)
            with self.assertRaises(PermissionError) as ctx:
                subprocess.run([str(script)], check=True)
            self.assertEqual(ctx.exception.errno, errno.EACCES)

    def test_atomic_write_text_replaces_and_rejects_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sub" / "state.json"
            atomic_write_text(target, '{"ok": true}')
            self.assertEqual(target.read_text(encoding="utf-8"), '{"ok": true}')
            atomic_write_text(target, '{"ok": false}')
            self.assertEqual(target.read_text(encoding="utf-8"), '{"ok": false}')
            with self.assertRaises(IsADirectoryError):
                atomic_write_text(tmp, "nope")


if __name__ == "__main__":
    unittest.main()
