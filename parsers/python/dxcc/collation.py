"""The collation the DXCC table index is sorted by.

Spec: spec/ALGORITHM.md section 2 "Collation".  The authoritative copy of the
256-byte mapping is the literal in parsers/pascal/tests/tCollation.pas, and
tests/test_collation.py pins this module against it byte for byte.

This is a load-bearing ordering, not a cosmetic one.  DxccTable.find locates
patterns whose second character is a metacharacter by scanning the single
range  firstchar + '['  ..  firstchar + '?'.  That one scan covers all five
metacharacters only because '[' ']' '%' '#' '?' are given five consecutive
ranks, placed above every alphanumeric.  Reorder them and DXCC resolution
changes with no other symptom.

The mapping is identical to odbec's, byte for byte, including the quirk noted
at _HIGHEST_SCANNED_RANK.
"""

# Printable characters in sort order.  Everything below 32 and above 126
# keeps its own value.  Note where the five metacharacters live: at the very
# top, together, which is the entire point of this table.
_PRINTABLE_ORDER = (
    ' !"$&\'()*+,-/0123456789:;<=>@ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    '\\^_`abcdefghijklmnopqrstuvwxyz{|}~.[]%#?'
)

_FIRST_PRINTABLE = 32
_LAST_PRINTABLE = 126

# odbec.pas:68 scans with 'x < 254' where 255 was meant, so byte 255 never
# finds itself and falls out of the loop at 254 -- the same rank as byte 254.
# Reproduced deliberately: the tables are ASCII, so nothing observable depends
# on it, but "nothing observable" is a claim the tests get to make, not an
# assumption made here.
_HIGHEST_SCANNED_RANK = 254


def _build_rank_table() -> bytes:
    # The sort alphabet: identity outside the printable range,
    # _PRINTABLE_ORDER within it.
    alphabet = [chr(code) for code in range(256)]
    for rank in range(_FIRST_PRINTABLE, _LAST_PRINTABLE + 1):
        alphabet[rank] = _PRINTABLE_ORDER[rank - _FIRST_PRINTABLE]

    # Invert it, with odbec's scan bound preserved.
    ranks = bytearray(256)
    for code in range(256):
        rank = 0
        while alphabet[rank] != chr(code) and rank < _HIGHEST_SCANNED_RANK:
            rank += 1
        ranks[code] = rank
    return bytes(ranks)


RANKS = _build_rank_table()

# str.translate map: byte value -> the rank as a Latin-1 character, so a sort
# key is one translate() call.
_KEY_MAP = {code: chr(RANKS[code]) for code in range(256)}


def collation_rank(ch: str) -> int:
    """Collation rank of a single character: its position in the sort alphabet."""
    return RANKS[ord(ch)]


def sort_key(s: str) -> str:
    """The sort key for a mark.

    A leading '=' -- the exact-match marker -- is dropped first, so '=OK1ABC'
    and 'OK1ABC' sort to the same place and compete with each other during a
    scan.  Keys are Latin-1 strings whose code points are ranks; ordinary str
    comparison on them is exactly the Pascal per-byte key comparison.
    """
    if s[:1] == '=':
        s = s[1:]
    return s.translate(_KEY_MAP)
