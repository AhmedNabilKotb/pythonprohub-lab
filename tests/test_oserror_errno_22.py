"""Tests for errors.oserror_errno_22 (Ubuntu, Windows, macOS)."""

from __future__ import annotations

import errno
import math
import mmap
import ntpath
import os
import socket
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from errors.oserror_errno_22 import (
    is_windows_reserved_name,
    parse_user_path,
    safe_fromtimestamp,
    safe_output_path,
    safe_seek,
    sanitize_filename,
    strip_bidi_chars,
)


class TestOSErrorErrno22Helpers(unittest.TestCase):
    def test_strip_bidi_chars_removes_lre_isolates_and_bom(self) -> None:
        dirty = "\u202a/tmp/data.csv\u202c"
        self.assertEqual(strip_bidi_chars(dirty), "/tmp/data.csv")
        self.assertEqual(strip_bidi_chars("\ufeff  C:\\data\\a.csv \n"), "C:\\data\\a.csv")
        self.assertEqual(strip_bidi_chars("\u2066\u061csecret\u2069"), "secret")

    def test_sanitize_filename_handles_iso_colons_and_quotes(self) -> None:
        sample = '  "report_2026-12-18T07:24:00.csv"\n'
        self.assertEqual(sanitize_filename(sample), "report_2026-12-18T07_24_00.csv")

    def test_sanitize_filename_handles_illegal_chars_and_empty_replacement(self) -> None:
        self.assertEqual(sanitize_filename("sales*Q4?.xlsx"), "sales_Q4_.xlsx")
        self.assertEqual(sanitize_filename("normal_file.json"), "normal_file.json")
        self.assertEqual(sanitize_filename("a<b>c:d|e/f\\g"), "a_b_c_d_e_f_g")
        # Subtle bug check: replacement="" must still strip trailing spaces left behind
        cleaned = sanitize_filename("report .?", replacement="")
        self.assertEqual(cleaned, "report")
        self.assertFalse(is_windows_reserved_name(cleaned))

    def test_sanitize_filename_strips_del_c1_isolates_and_surrogates(self) -> None:
        self.assertEqual(sanitize_filename("bad\x7fname.txt"), "bad_name.txt")
        self.assertEqual(sanitize_filename("bad\x85name.txt"), "bad_name.txt")
        self.assertEqual(sanitize_filename("bad\u2066name\u2069.txt"), "badname.txt")
        surrogate_clean = sanitize_filename("bad\ud800name.txt")
        self.assertEqual(surrogate_clean, "bad_name.txt")
        surrogate_clean.encode("utf-8")  # must be valid UTF-8

    def test_sanitize_filename_rejects_unsafe_args(self) -> None:
        for bad_rep in ("/", ":", "\n", "\u202a"):
            with self.assertRaises(ValueError):
                sanitize_filename("ok.txt", replacement=bad_rep)
        with self.assertRaises(ValueError):
            sanitize_filename("ok.txt", max_len=5)
        with self.assertRaises(ValueError):
            sanitize_filename("ok.txt", max_bytes=16)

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
            self.assertFalse(is_windows_reserved_name(result), f"Still reserved: {result!r}")
        self.assertEqual(sanitize_filename("COM10.txt"), "COM10.txt")
        # Benign dunder names and dotfiles must not be altered
        self.assertEqual(sanitize_filename("__aux__.py"), "__aux__.py")
        self.assertEqual(sanitize_filename("__init__.py"), "__init__.py")
        self.assertEqual(sanitize_filename(".gitignore"), ".gitignore")
        self.assertEqual(sanitize_filename("my__dunder__file.txt"), "my__dunder__file.txt")

    def test_sanitize_filename_degenerate_and_utf8_byte_cap(self) -> None:
        for deg in ("", ".", "..", ".. ", ".\x00.", "   ...  ", "***"):
            self.assertEqual(sanitize_filename(deg), "file_untitled")
        long_csv = sanitize_filename("a" * 250 + ".csv")
        self.assertEqual(len(long_csv), 200)
        self.assertTrue(long_csv.endswith(".csv"))
        emoji_csv = sanitize_filename("\U0001f525" * 90 + ".csv")
        self.assertLessEqual(len(emoji_csv.encode("utf-8")), 255)
        self.assertTrue(emoji_csv.endswith(".csv"))
        self.assertFalse(is_windows_reserved_name(emoji_csv))

    def test_sanitize_filename_creates_real_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            safe_name = sanitize_filename("CON:2026*report?.txt.")
            target = Path(tmp) / safe_name
            target.write_text("ok", encoding="utf-8")
            self.assertEqual(target.read_text(encoding="utf-8"), "ok")

    def test_safe_output_path_fakepath_traversal_and_ext(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            p1 = safe_output_path(base, r"C:\fakepath\CON .pdf")
            self.assertEqual(p1, base / "file_CON .pdf")
            self.assertFalse(is_windows_reserved_name(p1.name))
            p2 = safe_output_path(base, "../../etc/passwd")
            self.assertEqual(p2, base / "passwd")
            p3 = safe_output_path(base, "2026:invoice.pdf")
            self.assertEqual(p3, base / "2026_invoice.pdf")
            p4 = safe_output_path(base, "monthly_export", default_ext=".csv")
            self.assertEqual(p4, base / "monthly_export.csv")

    def test_parse_user_path_quotes_inner_bidi_drive_localhost_and_unc(self) -> None:
        self.assertEqual(parse_user_path('  "C:/exports/report.csv" \n'), Path("C:/exports/report.csv"))
        self.assertEqual(parse_user_path(' "  \u202aC:/exports/report.csv  " \n'), Path("C:/exports/report.csv"))
        self.assertEqual(parse_user_path("file:///C:/exports/my%20report.csv"), Path("C:/exports/my report.csv"))
        self.assertEqual(parse_user_path("file://localhost/C:/exports/a.csv"), Path("C:/exports/a.csv"))
        self.assertEqual(parse_user_path("file://server/share/report.csv"), Path("//server/share/report.csv"))

    def test_safe_fromtimestamp_units_negative_and_invalid(self) -> None:
        dt_s = safe_fromtimestamp(1797573697.567)
        dt_ms = safe_fromtimestamp(1797573697567)
        dt_us = safe_fromtimestamp(1797573697567000)
        dt_ns = safe_fromtimestamp(1797573697567000000)
        self.assertEqual((dt_ms.year, dt_ms.month, dt_ms.day), (2026, 12, 18))
        self.assertAlmostEqual(dt_ms.timestamp(), dt_s.timestamp(), places=3)
        self.assertAlmostEqual(dt_us.timestamp(), dt_s.timestamp(), places=3)
        self.assertAlmostEqual(dt_ns.timestamp(), dt_s.timestamp(), places=3)
        pre_1970 = safe_fromtimestamp(-86400)
        self.assertEqual((pre_1970.year, pre_1970.month, pre_1970.day), (1969, 12, 31))
        with self.assertRaises(TypeError):
            safe_fromtimestamp(True)
        for bad in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                safe_fromtimestamp(bad)

    def test_raw_millisecond_fromtimestamp_os_divergence(self) -> None:
        if sys.platform == "win32":
            with self.assertRaises(OSError) as ctx:
                datetime.fromtimestamp(1797573697567, tz=timezone.utc)
            self.assertEqual(ctx.exception.errno, errno.EINVAL)
        else:
            with self.assertRaises((ValueError, OverflowError)):
                datetime.fromtimestamp(1797573697567, tz=timezone.utc)

    def test_negative_seek_and_safe_seek_all_platforms(self) -> None:
        with tempfile.TemporaryFile("wb+") as fh:
            fh.write(b"0123456789")
            fh.flush()
            with self.assertRaises(OSError) as ctx:
                fh.seek(-5, os.SEEK_SET)
            self.assertEqual(ctx.exception.errno, errno.EINVAL)
            with self.assertRaises(OSError) as ctx2:
                fh.seek(-4096, os.SEEK_END)
            self.assertEqual(ctx2.exception.errno, errno.EINVAL)
            self.assertEqual(safe_seek(fh, -4096, os.SEEK_END), 0)
            self.assertEqual(safe_seek(fh, 6, os.SEEK_SET), 6)
            self.assertEqual(safe_seek(fh, -20, os.SEEK_CUR), 0)

    def test_unaligned_mmap_offset_raises_einval(self) -> None:
        with tempfile.TemporaryFile("wb+") as fh:
            fh.write(b"x" * 8192)
            fh.flush()
            with self.assertRaises((OSError, ValueError)) as ctx:
                mmap.mmap(fh.fileno(), 16, offset=7)
            if isinstance(ctx.exception, OSError):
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

    def test_is_windows_reserved_name_python312_fallback_parity(self) -> None:
        reserved_cases = ("CON .txt", "COM\u00b2.log", "report ", "2026:report.txt", "CONIN$")
        valid_cases = ("__aux__.py", "__init__.py", ".gitignore", "COM10.txt", "report")
        with mock.patch.object(ntpath, "isreserved", None, create=True):
            for name in reserved_cases:
                self.assertTrue(is_windows_reserved_name(name), f"Fallback missed reserved {name!r}")
            for name in valid_cases:
                self.assertFalse(is_windows_reserved_name(name), f"Fallback flagged valid {name!r}")
        if sys.version_info >= (3, 13):
            for name in reserved_cases + valid_cases:
                self.assertEqual(is_windows_reserved_name(name), ntpath.isreserved(name))

    def test_non_path_einval_pipe_fsync_and_double_socket_bind(self) -> None:
        if sys.platform != "win32":
            r_fd, w_fd = os.pipe()
            try:
                with self.assertRaises(OSError) as ctx:
                    os.fsync(w_fd)
                self.assertEqual(ctx.exception.errno, errno.EINVAL)
            finally:
                os.close(r_fd)
                os.close(w_fd)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", 0))
            with self.assertRaises(OSError) as sctx:
                sock.bind(("127.0.0.1", 0))
            valid_errnos = (errno.EINVAL, getattr(errno, "WSAEINVAL", errno.EINVAL))
            self.assertTrue(
                sctx.exception.errno in valid_errnos or getattr(sctx.exception, "winerror", None) == 10022,
                f"Unexpected socket bind error: {sctx.exception!r}",
            )
        finally:
            sock.close()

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
