"""Assembles the parser's input out of the raw data/dxcc directory.

The table files CQRLOG feeds to the engine are not the files OK1RR ships.
CQRLOG concatenates three of them into one country.tab before the engine ever
sees it.  The whole of that preparation is this module, and every port of
this parser is expected to reimplement it rather than depend on a generated
file.

The rules are specified in spec/ALGORITHM.md, section 1 "Assembling the
tables", and they are load-bearing:

  1. country.tab is Country.tab + CallResolution.tbl + AreaOK1RR.tbl, IN
     THAT ORDER.  The sort that indexes the table is stable and find keeps
     the first of two equally good candidates, so the concatenation order
     decides which of two identical keys wins.
  2. Optionally every line beginning with '%' is appended again 26 times
     with that leading '%' replaced by 'A'..'Z'.  Lines produced this way
     are NOT themselves re-expanded.
  3. CountryDel.tab is a separate table, searched first.
  4. CR is dropped, so the CRLF files in the set load like the LF ones.

Rule 2 is optional because CQRLOG has two builders that disagree, and both
variants exist in the field: the first-run builder concatenates plainly,
while the manual "Import DXCC data" expands.  The expanded form is the
reference, and what the test suite runs against.
"""

import os
from typing import List

from .rtl import split_pascal_lines

COUNTRY_FILE_NAMES = ('Country.tab', 'CallResolution.tbl', 'AreaOK1RR.tbl')
DELETED_FILE_NAME = 'CountryDel.tab'
EXCEPTIONS_FILE_NAME = 'Exceptions.tab'
AMBIGUOUS_FILE_NAME = 'Ambiguous.tbl'


def source_path(directory, file_name: str) -> str:
    """Joins directory and file name; the directory may or may not carry a
    trailing separator."""
    return os.path.join(str(directory), file_name)


def read_normalised(file_name) -> str:
    """Reads a file verbatim, then normalises it to LF-terminated lines: CR
    is dropped and a final newline is added if the file lacks one, so that
    concatenating two files can never glue the last line of one onto the
    first line of the next.

    CR removal is the ONLY filtering done here -- the drop-everything-below-32
    rule belongs to table loading, not to the merge.  Conflating the two
    would break the byte-for-byte agreement between `dxcclookup
    --dump-tables` and tools/build-tables.sh.
    """
    with open(file_name, 'rb') as stream:
        text = stream.read().decode('latin-1')
    text = text.replace('\r', '')
    if text and not text.endswith('\n'):
        text += '\n'
    return text


def expand_percent_lines(text: str) -> str:
    """Rule 2.  Every '%'-leading line is appended again with the leading '%'
    replaced by each letter in turn -- and only the leading one; the rest of
    the pattern is copied verbatim, so '%%%%/B[A-LRSTYZ]0[A-F]%' yields
    'A%%%/B[A-LRSTYZ]0[A-F]%' and so on.

    The originals stay where they are and the generated lines all go after
    them, so the lines appended here are never revisited."""
    tail: List[str] = []
    for line in split_pascal_lines(text):
        if line != '' and line[0] == '%':
            rest = line[1:]
            for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
                tail.append(letter + rest + '\n')
    return text + ''.join(tail)


def build_country_table(directory, expand: bool = True) -> str:
    """The merged valid-entity table, ready for DxccTable.load_from_string."""
    pieces = []
    for name in COUNTRY_FILE_NAMES:
        path = source_path(directory, name)
        if not os.path.isfile(path):
            raise FileNotFoundError('dxcc.source: missing %s' % path)
        pieces.append(read_normalised(path))
    text = ''.join(pieces)
    if expand:
        text = expand_percent_lines(text)
    return text


def build_deleted_table(directory) -> str:
    """The deleted-entity table.  No merging, only CR removal."""
    path = source_path(directory, DELETED_FILE_NAME)
    if not os.path.isfile(path):
        raise FileNotFoundError('dxcc.source: missing %s' % path)
    return read_normalised(path)
