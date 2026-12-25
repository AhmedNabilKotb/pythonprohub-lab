"""Diagnostics and normalizers for Unicode/invisible-character SyntaxErrors.

Companion code for:
https://pythonprohub.com/python-errors/syntaxerror-invalid-character-in-identifier/
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

CHAR_REPLACEMENTS: dict[str, str] = {
    "\u201c": '"',   # left double smart quote
    "\u201d": '"',   # right double smart quote
    "\u2018": "'",   # left single smart quote
    "\u2019": "'",   # right single smart quote
    "\u2013": "-",   # en dash
    "\u2014": "-",   # em dash
    "\u2212": "-",   # Unicode minus sign
    "\u00a0": " ",   # non-breaking space
    "\u200b": "",    # zero-width space
    "\u200c": "",    # zero-width non-joiner
    "\u200d": "",    # zero-width joiner
    "\ufeff": "",    # BOM / zero-width no-break space
    "\uff1d": "=",   # fullwidth equals
    "\uff08": "(",   # fullwidth left paren
    "\uff09": ")",   # fullwidth right paren
    "\uff0c": ",",   # fullwidth comma
    "\uff1a": ":",   # fullwidth colon
}


@dataclass(frozen=True)
class CharacterFinding:
    line: int
    column: int
    char: str
    codepoint: str
    name: str


def scan_suspicious_characters(source: str) -> list[CharacterFinding]:
    """Locate non-ASCII characters (invisible chars, smart quotes, homoglyphs) in Python source."""
    findings: list[CharacterFinding] = []
    for line_no, line in enumerate(source.splitlines(), start=1):
        for col_no, ch in enumerate(line, start=1):
            if ord(ch) > 127:
                findings.append(
                    CharacterFinding(
                        line=line_no,
                        column=col_no,
                        char=ch,
                        codepoint=f"U+{ord(ch):04X}",
                        name=unicodedata.name(ch, "UNNAMED"),
                    )
                )
    return findings


def normalize_pasted_code(source: str) -> str:
    """Replace common smart quotes, Unicode dashes, NBSP, ZWSP, BOM, and fullwidth punctuation."""
    return source.translate(str.maketrans(CHAR_REPLACEMENTS))
