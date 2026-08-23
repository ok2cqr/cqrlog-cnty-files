"""A second, independent implementation of the table file format, written
straight from spec/FORMAT.md rather than from the engine code.

Its only job is to disagree.  If this parser and the engine produce the same
(mark, fields) multiset for all 21000+ real entries, then the meaning of the
twelve field indices is established rather than assumed.  It therefore does
NOT import dxcc.entry or dxcc.table -- the shared constants come from the
test adapter, and the parsing rules are restated here from the format.

Line format, confirmed uniform across all real lines (10 pipes each):

    mark[ mark...]|country|cont|utc|lat|long|itu|waz|adif|flag|window[=adif]

The window is 'from-to', either half of which may be empty, and the whole of
which may be absent.  When there is no '=', the engine appends one built from
the adif column -- so field 11 always carries a number.
"""

import re
from typing import List, Optional, Tuple

from dxcc.limits import MAX_MARK_LENGTH
from dxcc.rtl import split_pascal_lines

from .adapter import FLD_ADIF_COL, TableAdapter

_DEFAULT_VALID_FROM = '1945/01/01'
_DEFAULT_VALID_TO = '2050/01/01'

# Marks are separated by runs of blank characters (anything <= ' ').
_MARK_SPLIT = re.compile('[\\x00-\\x20]+')


def flatten_fields(mark: str, fields: List[str]) -> str:
    return mark + '\t' + '\t'.join(fields)


def parse_line(line: str) -> Optional[Tuple[List[str], List[str]]]:
    """Splits one source line into (marks, 12 fields).  Returns None for a
    line the engine would skip."""
    if line == '':
        return None

    bar = line.find('|')
    if bar < 0:
        return None
    mark_part = line[:bar]
    raw = line[bar + 1:]

    parts = raw.split('|')
    if len(parts) < 10:
        return None

    fields = [''] * 12
    # Segments 0..8 map one-to-one onto field indices 0..8.
    for i in range(9):
        fields[i] = parts[i]

    adif_column = parts[FLD_ADIF_COL]
    window = parts[9]

    # No '=' in the window: the engine appends '=' + the adif column.
    if '=' not in window:
        window = window + '=' + adif_column

    eq = window.find('=')

    # The first '-' before the '=' separates the two dates.  A window that is
    # just '-to' therefore yields an empty 'from'.
    dash = -1
    for i in range(eq):
        if window[i] == '-':
            dash = i
            break
    if dash == -1:
        dash = eq

    fields[9] = window[:dash] or _DEFAULT_VALID_FROM
    fields[10] = window[dash + 1:eq] or _DEFAULT_VALID_TO
    fields[11] = window[eq + 1:]

    # Marks are whitespace separated; the engine trims and drops empties, and
    # truncates each one to the mark length limit.
    marks = [token[:MAX_MARK_LENGTH]
             for token in _MARK_SPLIT.split(mark_part) if token]
    if not marks:
        return None
    return marks, fields


def reference_entries(table_text: str) -> List[str]:
    """Every (mark, fields) tuple in the file, one flattened string per
    entry, sorted.  Directly comparable with the engine's own dump."""
    result = []
    for line in split_pascal_lines(table_text):
        parsed = parse_line(line)
        if parsed is not None:
            marks, fields = parsed
            for mark in marks:
                result.append(flatten_fields(mark, fields))
    result.sort()
    return result


def engine_entries(table: TableAdapter) -> List[str]:
    """Same shape, taken from a loaded table."""
    result = []
    for index in range(table.count()):
        fields = [table.field(index, field_no) for field_no in range(12)]
        result.append(flatten_fields(table.pattern(index), fields))
    result.sort()
    return result
