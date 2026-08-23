"""Locates the test data and assembles the tables the suite runs against.

Note what is NOT here: a generated-files directory, and any check that a
shell script has been run first.  The tables are built straight out of
data/dxcc by dxcc.source every time the suite starts, which is the same code
path a real caller uses.  The table functions therefore return the table
CONTENT, not a filename -- only mini_table_file() is a path, because the
file-loading tests need one.

Everything is memoised.  In addition to the table text, this module also
hands out shared LOADED tables (plain_loaded and friends): a DxccTable is
immutable after load, so read-only suites can share one instance instead of
paying for a 28000-mark load per test, which costs more in CPython than it
did in Pascal.
"""

import os

from dxcc.rtl import split_pascal_lines
from dxcc.source import (AMBIGUOUS_FILE_NAME, COUNTRY_FILE_NAMES,
                         DELETED_FILE_NAME, EXCEPTIONS_FILE_NAME,
                         build_country_table, build_deleted_table,
                         source_path)

from .adapter import TableAdapter

_cache = {}


def _memo(key, build):
    if key not in _cache:
        _cache[key] = build()
    return _cache[key]


def _find_upwards(marker: str) -> str:
    """Walks up from this package so the runner works whether it is started
    from parsers/python, from tests/, or from the repository root."""
    directory = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        if os.path.isfile(os.path.join(directory, marker)):
            return directory
        directory = os.path.abspath(os.path.join(directory, '..'))
    return ''


def data_dir() -> str:
    """tests/data -- the hand-written fixtures that belong to the suite."""
    def build():
        base = _find_upwards(os.path.join('data', 'mini.tab'))
        if base:
            return os.path.join(base, 'data')
        base = _find_upwards(os.path.join('tests', 'data', 'mini.tab'))
        if base:
            return os.path.join(base, 'tests', 'data')
        raise RuntimeError('testdata: cannot locate tests/data (mini.tab)')
    return _memo('data_dir', build)


def dxcc_data_dir() -> str:
    """data/dxcc -- the shipped OK1RR set, shared with every other parser."""
    def build():
        base = _find_upwards(os.path.join('data', 'dxcc', 'Country.tab'))
        if not base:
            raise RuntimeError('testdata: cannot locate data/dxcc (Country.tab)')
        return os.path.join(base, 'data', 'dxcc')
    return _memo('dxcc_data_dir', build)


def mini_table_file() -> str:
    return os.path.join(data_dir(), 'mini.tab')


def exceptions_file() -> str:
    return source_path(dxcc_data_dir(), EXCEPTIONS_FILE_NAME)


def ambiguous_file() -> str:
    return source_path(dxcc_data_dir(), AMBIGUOUS_FILE_NAME)


def plain_table() -> str:
    return _memo('plain', lambda: build_country_table(dxcc_data_dir(), expand=False))


def expanded_table() -> str:
    return _memo('expanded', lambda: build_country_table(dxcc_data_dir(), expand=True))


def deleted_table() -> str:
    return _memo('deleted', lambda: build_deleted_table(dxcc_data_dir()))


def mini_table() -> str:
    def build():
        with open(mini_table_file(), 'rb') as stream:
            lines = split_pascal_lines(stream.read().decode('latin-1'))
        return ''.join(line + '\n' for line in lines)
    return _memo('mini', build)


def canonical_table() -> str:
    """The table the parser is specified against: the %-expanded variant,
    which is what a CQRLOG user gets after running Import DXCC data."""
    return expanded_table()


def have_dxcc_data() -> bool:
    for name in COUNTRY_FILE_NAMES:
        if not os.path.isfile(source_path(dxcc_data_dir(), name)):
            return False
    return (os.path.isfile(source_path(dxcc_data_dir(), DELETED_FILE_NAME))
            and os.path.isfile(exceptions_file())
            and os.path.isfile(ambiguous_file()))


# --- shared loaded tables (read-only; DxccTable is immutable after load) ---

def plain_loaded() -> TableAdapter:
    return _memo('plain_loaded', lambda: TableAdapter.from_text(plain_table()))


def expanded_loaded() -> TableAdapter:
    return _memo('expanded_loaded', lambda: TableAdapter.from_text(expanded_table()))


def deleted_loaded() -> TableAdapter:
    return _memo('deleted_loaded', lambda: TableAdapter.from_text(deleted_table()))


def canonical_loaded() -> TableAdapter:
    return expanded_loaded()
