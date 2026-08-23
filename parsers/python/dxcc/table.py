"""A DXCC prefix table: the marks from country.tab, indexed for lookup.

Spec: spec/ALGORITHM.md sections 1 (loading), 2 (collation), 3 (matching),
4 (winner selection) and 5 (dates).

Threading: an instance is immutable once a load method has returned, so any
number of threads may call find on it concurrently.  Reloading is not
concurrent-safe -- build a new instance and swap the reference.

Capacity: there is no ceiling on entries or descriptions.  That matters --
the legacy engine capped descriptions at 10000, the current files already
need 9056, and overflowing it there did not fail loudly: it disabled the
table and every subsequent lookup silently returned "no country".

Performance shape: find is the hot path (a differential run makes a couple
of million calls), so the index is decomposed into parallel lists and each
mark carries its pattern length and a match kind precomputed at load time.
All of that is derivable from the pattern alone -- pattern_length is a pure
function, and a pattern without metacharacters matches exactly when it is a
string prefix of the callsign -- so the observable behaviour is identical to
evaluating the spec rules candidate by candidate.
"""

import enum
import os
import re
from bisect import bisect_left
from typing import Callable, List, Optional

from .collation import sort_key
from .entry import DxccEntry, is_valid_on as _entry_is_valid_on, parse_description
from .limits import MAX_DESCRIPTION_LENGTH, MAX_MARK_LENGTH
from .pattern import (EXACT_MARKER, METACHARACTERS, is_more_specific,
                      matches_char_class, pattern_length)
from .rtl import pascal_trim


class MatchMode(enum.Enum):
    """How closely a pattern has to fit the callsign.  Maps onto the
    legacy NotExactly / Exactly / ExNoEquals."""
    PREFIX = 'prefix'                   # the callsign may be longer than the pattern
    EXACT = 'exact'                     # pattern and callsign must be the same length
    EXACT_NO_EQUALS = 'exactnoequals'   # as EXACT, and '=' entries are skipped


# The legacy loader accumulated each half of a line in a shortstring, so
# anything past these lengths was dropped before it could be stored.  The
# current files stay well inside both (longest description 226), but the
# behaviour is preserved rather than assumed irrelevant.
_MAX_MARK_PART_LENGTH = 255

# Deletes every character below 32 -- how CRLF files load cleanly.
_CONTROL_STRIP = {code: None for code in range(32)}

# Match kinds, precomputed per mark at load time.
_KIND_EXACT = 0     # leading '=': the rest must equal the whole callsign
_KIND_LITERAL = 1   # no metacharacters: matches iff it prefixes the callsign
_KIND_WILDCARD = 2  # anything else goes through a matcher compiled below

_ALL_LATIN1 = [chr(code) for code in range(256)]


def _compile_wildcard(pattern: str):
    """Mechanical translation of a wildcard pattern into an anchored regex.

    This is an acceleration, not a second interpretation of the grammar: a
    character class matches a fixed set of characters, and that set is
    computed HERE BY the normative matches_char_class itself, over all 256
    Latin-1 characters, so every class quirk ('-' at the end pairing with
    the closing bracket, reversed ranges keeping only their literal lower
    bound, ...) is inherited rather than re-implemented.  Characters above
    U+00FF can never match a class, a '#' or a literal (the pattern itself
    is Latin-1), and '%'/'?' match anything -- which is exactly '.' with
    DOTALL.  Prefix semantics come from re.match anchoring at the start and
    the regex simply ending where the pattern does.  find's results with
    this matcher are identical to calling pattern_matches per candidate;
    tests/test_pattern.py asserts the agreement over the real tables.
    """
    parts = []
    p = 0
    length = len(pattern)
    while p < length:
        ch = pattern[p]
        if ch == '#':
            parts.append('[0-9]')
        elif ch == '%' or ch == '?':
            parts.append('.')
        elif ch == '[':
            members = [c for c in _ALL_LATIN1 if matches_char_class(pattern, p, c)]
            if members:
                parts.append('[' + ''.join(re.escape(c) for c in members) + ']')
            else:
                parts.append('(?!)')  # an empty class matches nothing
            # The same skip shape as the matcher's.
            while p < length - 1 and pattern[p] != ']':
                p += 1
        else:
            parts.append(re.escape(ch))
        p += 1
    return re.compile(''.join(parts), re.DOTALL)


class DxccTable:
    def __init__(self, on_message: Optional[Callable[[str], None]] = None):
        # Parallel lists, all indexed by mark position after the sort.
        self._patterns: List[str] = []
        self._keys: List[str] = []          # sort_key(pattern); the index order
        self._entry_of: List[int] = []      # mark -> index into _entries
        self._lengths: List[int] = []       # pattern_length(pattern)
        self._kinds: List[int] = []         # _KIND_*
        self._targets: List[str] = []       # what the fast match compares against
        self._matchers: List = []           # compiled regex for _KIND_WILDCARD, else None
        self._entries: List[DxccEntry] = []
        self._entry_index = {}              # description text -> entry index
        self._loading: List[tuple] = []     # (key, pattern, entry index) until sorted
        self._loaded = False
        self._source_name = ''
        self.on_message = on_message

    # --- loading -----------------------------------------------------------

    def _report(self, message: str) -> None:
        if self.on_message is not None:
            self.on_message(message)

    def _add_entry(self, description: str) -> int:
        text = description[:MAX_DESCRIPTION_LENGTH]

        # Descriptions repeat heavily -- 21560 marks share 9056 of them -- so
        # they are stored once and referenced.
        existing = self._entry_index.get(text)
        if existing is not None:
            return existing

        self._entries.append(parse_description(text))
        index = len(self._entries) - 1
        self._entry_index[text] = index
        return index

    def _add_marks(self, mark_part: str, entry_index: int) -> None:
        for raw in mark_part.split(' '):
            trimmed = pascal_trim(raw)
            if trimmed == '':
                continue
            if len(trimmed) > MAX_MARK_LENGTH:
                self._report('mark longer than %d characters, truncated: %s'
                             % (MAX_MARK_LENGTH, trimmed))
                trimmed = trimmed[:MAX_MARK_LENGTH]
            self._loading.append((sort_key(trimmed), trimmed, entry_index))

    def _add_record(self, mark_part: str, description: str) -> None:
        if mark_part == '' or description == '':
            return
        self._add_marks(mark_part, self._add_entry(description))

    def _add_line(self, line: str) -> None:
        bar = line.find('|')
        if bar < 0:
            return  # no description, nothing to record

        mark_part = line[:bar]
        description = line[bar + 1:]
        if len(mark_part) > _MAX_MARK_PART_LENGTH:
            mark_part = mark_part[:_MAX_MARK_PART_LENGTH]

        # A validity window holding two space-separated periods describes one
        # entity that was active twice, and becomes two records sharing
        # everything else.  No line in the current files does this, but the
        # loader has always supported it.
        last_bar = description.rfind('|')
        if last_bar >= 0:
            window = description[last_bar + 1:]
            space_pos = window.find(' ')
            if space_pos >= 0:
                head = description[:last_bar + 1]
                eq_pos = window.find('=')
                if eq_pos >= 0:
                    suffix = window[eq_pos:]
                else:
                    suffix = ''
                    eq_pos = len(window)
                tail = window[:space_pos]
                self._add_record(mark_part, head + tail + suffix)
                tail = window[space_pos + 1:eq_pos]
                self._add_record(mark_part, head + tail + suffix)
                return

        self._add_record(mark_part, description)

    def load_from_string(self, text: str) -> None:
        # Loading into an already-loaded instance appends, exactly as the
        # Pascal loader does, and the whole index is then re-sorted.
        self._loading = list(zip(self._keys, self._patterns, self._entry_of))
        self._patterns = []
        self._keys = []
        self._entry_of = []
        self._lengths = []
        self._kinds = []
        self._targets = []
        self._matchers = []

        for chunk in text.split('\n'):
            line = chunk.translate(_CONTROL_STRIP)
            if line != '':
                self._add_line(line)

        # Stability is not optional here: find scans the index in order and
        # keeps the first of two equally good candidates, so the relative
        # order of marks with identical keys decides which country a callsign
        # gets.  Python's sort is guaranteed stable, and the tuples are
        # keyed on the sort key alone.
        self._loading.sort(key=lambda mark: mark[0])
        # Wildcard patterns repeat heavily in the expanded table (each
        # %-expansion shares its tail), so compiled matchers are shared.
        compiled = {}
        for key, pattern, entry_index in self._loading:
            self._keys.append(key)
            self._patterns.append(pattern)
            self._entry_of.append(entry_index)
            self._lengths.append(pattern_length(pattern))
            if pattern[:1] == EXACT_MARKER:
                self._kinds.append(_KIND_EXACT)
                self._targets.append(pattern[1:])
                self._matchers.append(None)
            elif METACHARACTERS.isdisjoint(pattern):
                self._kinds.append(_KIND_LITERAL)
                self._targets.append(pattern)
                self._matchers.append(None)
            else:
                self._kinds.append(_KIND_WILDCARD)
                self._targets.append(pattern)
                if pattern not in compiled:
                    compiled[pattern] = _compile_wildcard(pattern)
                self._matchers.append(compiled[pattern])
        self._loading = []
        self._loaded = True

    def load_from_bytes(self, data: bytes) -> None:
        # Latin-1 is the byte-transparent decoding; see the package
        # docstring.
        self.load_from_string(data.decode('latin-1'))

    def load_from_file(self, file_name) -> None:
        self._source_name = str(file_name)
        if not os.path.isfile(file_name):
            # The legacy constructor reported this and carried on with a dead
            # table rather than raising, and callers rely on that.
            self._report('file not found: ' + str(file_name))
            self._loaded = False
            return
        with open(file_name, 'rb') as stream:
            self.load_from_bytes(stream.read())

    # --- lookup ------------------------------------------------------------

    def find(self, callsign: str, date: str, mode: MatchMode) -> int:
        """The best matching mark for the callsign on the date, or -1.  The
        date is 'YYYY/MM/DD', or '*' for "ignore dates" / '!' for "match
        nothing"."""
        best = -1
        found_exact = False
        call_length = len(callsign)

        keys = self._keys
        count = len(keys)
        patterns = self._patterns
        kinds = self._kinds
        targets = self._targets
        matchers = self._matchers
        lengths = self._lengths
        entries = self._entries
        entry_of = self._entry_of
        prefix_mode = mode is MatchMode.PREFIX
        skip_exact_entries = mode is MatchMode.EXACT_NO_EQUALS

        def scan(from_probe: str, to_probe: str) -> None:
            nonlocal best, found_exact
            if count == 0:
                return
            # Lower bound: the first mark whose key is >= the FROM probe's
            # key; nothing to do when every key is smaller.
            position = bisect_left(keys, sort_key(from_probe))
            if position >= count:
                return
            # Upper bound: the range runs up to and including the TO probe's
            # key with its last byte incremented, which is how a
            # one-character wildcard span such as 'O[' .. 'O?' is expressed
            # as a single comparison.  (No overflow: ranks stop at 254.)
            limit = sort_key(to_probe)
            if limit:
                limit = limit[:-1] + chr(ord(limit[-1]) + 1)
            # A post-checked loop, deliberately: when an '=' entry has
            # already ended one scan, the next scan still examines its first
            # in-range candidate -- and that candidate can displace the exact
            # winner through the tiebreak below.  Rewriting this as a
            # pre-checked loop is a silent behaviour change.
            while True:
                kind = kinds[position]
                if kind == _KIND_EXACT:
                    matched = targets[position] == callsign
                elif kind == _KIND_LITERAL:
                    matched = callsign.startswith(targets[position])
                else:
                    matched = matchers[position].match(callsign) is not None

                # The date filter sits INSIDE the candidate walk: an entry
                # that is out of its window never wins and then gets
                # rejected, it simply is not a candidate.
                if matched and _entry_is_valid_on(entries[entry_of[position]], date):
                    this_length = lengths[position]
                    is_exact_entry = kind == _KIND_EXACT

                    if not (skip_exact_entries and is_exact_entry):
                        if prefix_mode or this_length == call_length:
                            if is_exact_entry:
                                # An explicit callsign beats anything a
                                # pattern can offer, and ends the search.
                                found_exact = True
                                best = position
                            elif best == -1:
                                best = position
                            else:
                                best_length = lengths[best]
                                if this_length > best_length:
                                    best = position
                                elif this_length == best_length and \
                                        is_more_specific(patterns[position],
                                                         patterns[best]):
                                    best = position

                position += 1
                if position >= count or keys[position] > limit or found_exact:
                    break

        if call_length >= 2:
            # Marks whose first two characters are literal.
            scan(callsign[:2], callsign[:2])
            # Marks whose second character is a metacharacter.  One scan
            # covers all five of them because the collation keeps them
            # adjacent.
            scan(callsign[:1] + '[', callsign[:1] + '?')

        if call_length == 1 or best == -1:
            scan(callsign[:1], callsign[:1])

        return best

    # --- accessors ---------------------------------------------------------

    def pattern(self, index: int) -> str:
        if 0 <= index < len(self._patterns):
            return self._patterns[index]
        self._report('Pattern: index out of range: %d' % index)
        return ''

    def entry(self, index: int) -> DxccEntry:
        """The entry a mark points at.  The returned object is shared --
        treat it as read-only."""
        if 0 <= index < len(self._patterns):
            return self._entries[self._entry_of[index]]
        self._report('Entry: index out of range: %d' % index)
        return DxccEntry()

    def is_valid_on(self, index: int, date: str) -> bool:
        if 0 <= index < len(self._patterns):
            return _entry_is_valid_on(self._entries[self._entry_of[index]], date)
        self._report('IsValidOn: index out of range: %d' % index)
        return False

    @property
    def count(self) -> int:
        return len(self._patterns)

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def source_name(self) -> str:
        return self._source_name
