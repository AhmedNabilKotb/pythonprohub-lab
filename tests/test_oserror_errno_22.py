"""Tests for errors.oserror_errno_22 (compatible with both pytest and unittest)."""

from __future__ import annotations

import errno
import sys
import tempfile
import unittest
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

    def test_sanitize_filename_guards_windows_reserved_names(self) -> None:
        for name in ("CON.txt", "con", "NUL.json", "COM1.log", "lpt9.csv", "PRN", "AUX"):
            result = sanitize_filename(name)
            self.assertTrue(result.startswith("file_"), f"Expected file_ prefix for {name}, got {result}")

    def test_sanitize_filename_handles_empty_and_length_cap(self) -> None:
        self.assertEqual(sanitize_filename("   ...  "), "file_untitled")
        self.assertEqual(len(sanitize_filename("a" * 300 + ".txt")), 200)

    def test_sanitize_filename_creates_real_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            safe_name = sanitize_filename('CON:2026*report?.txt.')
            target = Path(tmp) / safe_name
            target.write_text("ok", encoding="utf-8")
            self.assertEqual(target.read_text(encoding="utf-8"), "ok")

    def test_parse_user_path_strips_quotes_and_file_uri(self) -> None:
        self.assertEqual(parse_user_path('  "C:/exports/report.csv" \n'), Path("C:/exports/report.csv"))
        self.assertEqual(parse_user_path("file:///C:/exports/my%20report.csv"), Path("C:/exports/my report.csv"))

    def test_safe_fromtimestamp_seconds_and_milliseconds(self) -> None:
        dt_ms = safe_fromtimestamp(1797573697567)
        dt_s = safe_fromtimestamp(1797573697.567)
        self.assertEqual(dt_ms.year, 2026)
        self.assertEqual(dt_ms.month, 12)
        self.assertEqual(dt_ms.day, 18)
        self.assertEqual(dt_ms, dt_s)

    def test_embedded_null_byte_raises_exception(self) -> None:
        with self.assertRaises((ValueError, OSError)):
            open("bad\x00name.txt", "w", encoding="utf-8")

    def test_colon_filename_platform_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_target = Path(tmp) / "2026:report.txt"
            if sys.platform == "win32":
                with self.assertRaises(OSError) as ctx:
                    bad_target.open("w", encoding="utf-8")
                self.assertEqual(ctx.exception.errno, errno.EINVAL)
            else:
                # POSIX (Ubuntu / macOS) allows colons; sanitize_filename() normalizes for Windows portability
                bad_target.write_text("posix-ok", encoding="utf-8")
                self.assertEqual(bad_target.read_text(encoding="utf-8"), "posix-ok")
            self.assertEqual(sanitize_filename("2026:report.txt"), "2026_report.txt")


if __name__ == "__main__":
    unittest.main()
