"""A conforming Python implementation of the DXCC country-file engine.

Written from spec/FORMAT.md and spec/ALGORITHM.md; the Pascal implementation
in parsers/pascal/ remains the reference.  Requires Python 3.9+ and nothing
else -- no packages, no install step, no data preparation.

Representation: every data file is read as bytes and decoded Latin-1, and
every engine-internal string is a Latin-1 str.  The engine's observable
behaviour is per-BYTE -- the 256-entry collation, the 40/250 truncations, the
specificity walk's length byte -- and Latin-1 is the one decoding under which
a Python str behaves exactly like the Pascal byte string: s[i] is byte i,
len(s) is the byte count, comparison is byte comparison, and
encode('latin-1') round-trips the original bytes.  Decoding UTF-8 instead
would merge multibyte sequences (country names such as R\xc4\x93kohu are live
in the data) and silently shift every index.

There is deliberately no single "callsign -> entity" function; callers
compose the two stages, as CQRLOG's id_country does:

    result = resolver.effective_callsign(call, date)
    index = deleted.find(result.key, date, MatchMode.PREFIX)   # deleted FIRST
    if index == -1:
        index = valid.find(result.key, date, MatchMode.PREFIX)
"""

from .collation import collation_rank, sort_key
from .entry import (DEFAULT_VALID_FROM, DEFAULT_VALID_TO, DxccEntry,
                    is_valid_on, parse_description)
from .limits import MAX_DESCRIPTION_LENGTH, MAX_MARK_LENGTH
from .pattern import (EXACT_MARKER, METACHARACTERS, is_more_specific,
                      matches_char_class, pattern_length, pattern_matches)
from .resolver import (ARGENTINE_PREFIXES, DxccResolver, EffectiveKey,
                       LookupResult)
from .source import (AMBIGUOUS_FILE_NAME, COUNTRY_FILE_NAMES,
                     DELETED_FILE_NAME, EXCEPTIONS_FILE_NAME,
                     build_country_table, build_deleted_table,
                     expand_percent_lines, read_normalised, source_path)
from .suffix_rules import DxccSuffixRules
from .table import DxccTable, MatchMode

__all__ = [
    'ARGENTINE_PREFIXES', 'AMBIGUOUS_FILE_NAME', 'COUNTRY_FILE_NAMES',
    'DEFAULT_VALID_FROM', 'DEFAULT_VALID_TO', 'DELETED_FILE_NAME',
    'DxccEntry', 'DxccResolver', 'DxccSuffixRules', 'DxccTable',
    'EXACT_MARKER', 'EXCEPTIONS_FILE_NAME', 'EffectiveKey', 'LookupResult',
    'MatchMode', 'MAX_DESCRIPTION_LENGTH', 'MAX_MARK_LENGTH',
    'METACHARACTERS', 'build_country_table', 'build_deleted_table',
    'collation_rank', 'expand_percent_lines', 'is_more_specific',
    'is_valid_on', 'matches_char_class', 'parse_description',
    'pattern_length', 'pattern_matches', 'read_normalised', 'sort_key',
    'source_path',
]
