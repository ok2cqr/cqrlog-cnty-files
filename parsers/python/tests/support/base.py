"""Base class for the table tests: fixture building and match assertions.

new_table is a method, not a bare constructor call, on purpose.  It is the
seam a further implementation would be driven through -- wrap it behind
TableAdapter's surface, override this one method, and the whole suite runs
against the other engine.
"""

import unittest

from .adapter import MatchMode, TableAdapter

# A complete, valid description line -- everything after the marks.
STOCK_DESCRIPTION = '|Test Land|EU|-1|50.00N|14.00E|28|15||R|=100'

# Every table built here gets this extra entry appended.
#
# The legacy engine's binary search could leave its index one past the last
# entry when the probe key sorts above everything in the table, and the next
# dereference killed the process.  The real tables escape it only because
# they contain '%'-leading marks that sort above the probe key; '~' outranks
# every alphanumeric too, so this sentinel reproduces that protection for
# hand-written fixtures.  It is a plain literal, so it never matches a test
# callsign.
#
# DxccTable does not need this crutch -- test_robustness asserts that
# directly -- but the fixtures keep it so their contents stay exactly what
# the characterisation tests were written against.
SENTINEL_MARK = '~~~~'


class DxccTableTestCase(unittest.TestCase):
    def new_table(self, text: str) -> TableAdapter:
        """The seam.  text is the table content, not a filename."""
        return TableAdapter.from_text(text)

    def new_table_from_file(self, file_name) -> TableAdapter:
        """For the handful of tests that are specifically about loading a
        FILE."""
        return TableAdapter.from_file(file_name)

    def build_table(self, lines) -> TableAdapter:
        """Builds a throwaway table from literal lines, with the sentinel
        appended -- see SENTINEL_MARK above."""
        all_lines = list(lines) + [SENTINEL_MARK + STOCK_DESCRIPTION]
        return self.new_table(''.join(line + '\n' for line in all_lines))

    def single_pattern(self, marks: str) -> TableAdapter:
        """A table holding exactly one entry with the given mark(s).  The
        description is fixed so tests only have to think about the
        pattern."""
        return self.build_table([marks + STOCK_DESCRIPTION])

    def matches_mode(self, marks: str, callsign: str, mode: MatchMode) -> bool:
        return self.single_pattern(marks).find(callsign, '*', mode) >= 0

    def matches(self, marks: str, callsign: str) -> bool:
        """True when the callsign resolves to something in a single-pattern
        table."""
        return self.matches_mode(marks, callsign, MatchMode.PREFIX)

    def assert_matches(self, marks: str, callsign: str) -> None:
        self.assertTrue(self.matches(marks, callsign),
                        'pattern %s should match %s' % (marks, callsign))

    def assert_no_match(self, marks: str, callsign: str) -> None:
        self.assertFalse(self.matches(marks, callsign),
                         'pattern %s should not match %s' % (marks, callsign))
