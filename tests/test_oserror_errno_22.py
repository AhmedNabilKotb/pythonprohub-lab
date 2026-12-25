"""Tests for errors.oserror_errno_22 (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import errno
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from errors.oserror_errno_22 import (
    parse_user_path,
    safe_fromtimestamp,
    sanitize_filename,
    strip_bidi_chars,
)


class TestOSErrorErrno22Helpers(unittest.TestCase):
    def test_strip_bidi_chars_removes_windows_lre(self) -> None:
        dirty = "\u202a/tmp/data.csv\u202c"
        self.assertEqual(strip_bidi_chars(dirty), "/tmp/data.csv")
        self.assertEqual(strip_bidi_chars("\ufeff  C:\\data\\a.csv \n"), "C:\\data\\a.csv")

    def test_sanitize_filename_handles_iso_colons_and_quotes(self) -> None:
        sample = '  "report_2026-12-18T07:24:00.csv"\n'
        self.assertEqual(sanitize_filename(sample), "report_2026-12-18T07_24_00.csv")

    def test_sanitize_filename_handles_illegal_chars(self) -> None:
        self.assertEqual(sanitize_filename("sales*Q4?.xlsx"), "sales_Q4_.xlsx")
        self.assertEqual(sanitize_filename("normal_file.json"), "normal_file.json")
        self.assertEqual(sanitize_filename("a<b>c:d|e/f\\g"), "a_b_c_d_e_f_g")

    def test_sanitize_filename_guards_windows_reserved_names_and_spaces(self) -> None:
        reserved_samples = (
            "CON.txt",
            "con",
            "CON .txt",
            "CON.tar.gz",
            "NUL.json",
            "COM1.log",
            "lpt9.csv",
            "PRN",
            "AUX",
            "CONIN$",
            "CONOUT$",
            "COM\u00b9.txt",
            "COM\u00b2.txt",
            "COM\u00b3.txt",
            "LPT\u00b9.txt",
            "LPT\u00b2.txt",
            "LPT\u00b3.txt",
        )
        for name in reserved_samples:
            result = sanitize_filename(name)
            self.assertTrue(result.startswith("file_"), f"Expected file_ prefix for {name!r}, got {result!r}")
        self.assertEqual(sanitize_filename("COM10.txt"), "COM10.txt")
        # Benign dunder names must not be altered or misclassified as reserved
        self.assertEqual(sanitize_filename("__aux__.py"), "__aux__.py")
        self.assertEqual(sanitize_filename("__init__.py"), "__init__.py")
        self.assertEqual(sanitize_filename("my__dunder__file.txt"), "my__dunder__file.txt")

    def test_sanitize_filename_degenerate_and_extension_preserving_cap(self) -> None:
        self.assertEqual(sanitize_filename("   ...  "), "file_untitled")
        self.assertEqual(sanitize_filename("***"), "file_untitled")
        long_csv = sanitize_filename("a" * 250 + ".csv")
        self.assertEqual(len(long_csv), 200)
        self.assertTrue(long_csv.endswith(".csv"))

    def test_sanitize_filename_creates_real_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            safe_name = sanitize_filename("CON:2026*report?.txt.")
            target = Path(tmp) / safe_name
            target.write_text("ok", encoding="utf-8")
            self.assertEqual(target.read_text(encoding="utf-8"), "ok")

    def test_parse_user_path_quotes_drive_localhost_and_unc(self) -> None:
        self.assertEqual(parse_user_path('  "C:/exports/report.csv" \n'), Path("C:/exports/report.csv"))
        self.assertEqual(parse_user_path("file:///C:/exports/my%20report.csv"), Path("C:/exports/my report.csv"))
        self.assertEqual(parse_user_path("file://localhost/C:/exports/a.csv"), Path("C:/exports/a.csv"))
        self.assertEqual(parse_user_path("file://server/share/report.csv"), Path("//server/share/report.csv"))

    def test_safe_fromtimestamp_seconds_and_milliseconds(self) -> None:
        dt_ms = safe_fromtimestamp(1797573697567)
        dt_s = safe_fromtimestamp(1797573697.567)
        self.assertEqual((dt_ms.year, dt_ms.month, dt_ms.day), (2026, 12, 18))
        self.assertEqual(dt_ms, dt_s)

    def test_raw_millisecond_fromtimestamp_os_divergence(self) -> None:
        if sys.platform == "win32":
            with self.assertRaises(OSError) as ctx:
                datetime.fromtimestamp(1797573697567, tz=timezone.utc)
            self.assertEqual(ctx.exception.errno, errno.EINVAL)
        else:
            with self.assertRaises((ValueError, OverflowError)):
                datetime.fromtimestamp(1797573697567, tz=timezone.utc)

    def test_negative_seek_raises_einval_all_platforms(self) -> None:
        with tempfile.TemporaryFile("wb+") as fh:
            with self.assertRaises(OSError) as ctx:
                fh.seek(-5, os.SEEK_SET)
            self.assertEqual(ctx.exception.errno, errno.EINVAL)

    def test_embedded_null_byte_raises_value_error_before_syscall(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            open("bad\x00name.txt", "w", encoding="utf-8")
        self.assertIn("null", str(ctx.exception).lower())

    def test_colon_filename_platform_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Use two colons: a single colon ("2026:report.txt") can silently create
            # a hidden NTFS Alternate Data Stream on Windows instead of raising EINVAL.
            bad_target = Path(tmp) / "report_07:24:00.txt"
            if sys.platform == "win32":
                with self.assertRaises(OSError) as ctx:
                    bad_target.open("w", encoding="utf-8")
                self.assertEqual(ctx.exception.errno, errno.EINVAL)
            else:
                bad_target.write_text("posix-ok", encoding="utf-8")
                self.assertEqual(bad_target.read_text(encoding="utf-8"), "posix-ok")
            self.assertEqual(sanitize_filename("report_07:24:00.txt"), "report_07_24_00.txt")
            self.assertEqual(sanitize_filename("2026:report.txt"), "2026_report.txt")

    def test_path_from_uri_platform_specific(self) -> None:
        if sys.version_info < (3, 13):
            self.skipTest("Path.from_uri() requires Python 3.13+")
        if sys.platform == "win32":
            self.assertEqual(Path.from_uri("file:///C:/tmp/my%20report.csv"), Path("C:/tmp/my report.csv"))
            with self.assertRaises(ValueError):
                Path.from_uri("file:///tmp/my%20report.csv")
        else:
            self.assertEqual(Path.from_uri("file:///tmp/my%20report.csv"), Path("/tmp/my report.csv"))


if __name__ == "__main__":
    unittest.main()
