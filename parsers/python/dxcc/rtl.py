"""Free Pascal RTL semantics the engine observably depends on.

The Pascal reference implementation leans on four RTL routines whose Python
"equivalents" quietly differ.  Each helper here reproduces the FPC behaviour
exactly, and each difference is observable through the engine's public
surface, which is why reaching for the Python builtin instead is a bug:

    pascal_trim        Trim strips every character <= ' ' (0x00-0x20), not
                       just Unicode whitespace.  Observed by mark trimming in
                       table.py and CSV row trimming in cli.py.
    ascii_upper        FPC UpperCase maps 'a'..'z' only.  Python str.upper()
                       also maps accented letters ('é' -> 'É'), which would
                       change lookup keys for non-ASCII input.  Observed by
                       the CLI's callsign uppercasing.
    try_pascal_int32   FPC Val/TryStrToInt accepts '$', '0x'/'0X', 'x'/'X'
                       hex, '&' octal and '%' binary prefixes, no whitespace,
                       and fails on 32-bit overflow.  Observed by the
                       resolver's numeric-suffix test (which is why a leading
                       'X' has to be rejected there -- XE1 is Mexico, not a
                       hex number) and by ADIF conversion.
    split_pascal_lines TStrings line splitting: CR, LF and CRLF all break, a
                       final fragment without a terminator is kept, and a
                       trailing terminator does not create an empty last
                       line.  str.splitlines() must never be used instead: it
                       also splits on '\\x85', which in this codebase is a
                       perfectly good Latin-1 data byte (a UTF-8 continuation
                       byte in a country name).  Observed by suffix-rules
                       loading and the CLI CSV reader.

Everything operates on Latin-1 str -- see the package docstring in
__init__.py for why that representation was chosen.
"""

from typing import List, Optional

_TRIM_CHARS = ''.join(chr(i) for i in range(0x21))  # every char <= ' '

_UPPER_MAP = {c: c - 0x20 for c in range(ord('a'), ord('z') + 1)}

_INT32_MIN = -2 ** 31
_INT32_MAX = 2 ** 31 - 1

_DIGITS_FOR_BASE = {
    2: '01',
    8: '01234567',
    10: '0123456789',
    16: '0123456789abcdefABCDEF',
}


def pascal_trim(s: str) -> str:
    """FPC Trim: strip characters <= ' ' from both ends."""
    return s.strip(_TRIM_CHARS)


def ascii_upper(s: str) -> str:
    """FPC UpperCase: uppercase ASCII 'a'..'z' only, leave the rest alone."""
    return s.translate(_UPPER_MAP)


def try_pascal_int32(s: str) -> Optional[int]:
    """FPC TryStrToInt for a 32-bit Integer: the value, or None on failure."""
    if not s:
        return None
    i = 0
    sign = 1
    if s[0] in '+-':
        sign = -1 if s[0] == '-' else 1
        i = 1
    rest = s[i:]
    if not rest:
        return None
    base = 10
    if rest[0] == '$':
        base, digits = 16, rest[1:]
    elif rest[:2] in ('0x', '0X'):
        base, digits = 16, rest[2:]
    elif rest[0] in 'xX':
        base, digits = 16, rest[1:]
    elif rest[0] == '&':
        base, digits = 8, rest[1:]
    elif rest[0] == '%':
        base, digits = 2, rest[1:]
    else:
        digits = rest
    if not digits:
        return None
    # int() alone is too permissive: it accepts underscores, non-ASCII
    # digits and surrounding whitespace, none of which Val does.
    allowed = _DIGITS_FOR_BASE[base]
    for ch in digits:
        if ch not in allowed:
            return None
    value = sign * int(digits, base)
    if not _INT32_MIN <= value <= _INT32_MAX:
        return None
    return value


def split_pascal_lines(text: str) -> List[str]:
    """TStrings.SetTextStr line splitting; see the module docstring."""
    lines = []
    start = 0
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '\n' or c == '\r':
            lines.append(text[start:i])
            if c == '\r' and i + 1 < n and text[i + 1] == '\n':
                i += 1
            start = i + 1
        i += 1
    if start < n:
        lines.append(text[start:])
    return lines
