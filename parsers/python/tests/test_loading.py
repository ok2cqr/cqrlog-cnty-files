"""How the table file is turned into entries: mark splitting, trimming,
truncation, and the difference between the two country.tab variants CQRLOG
builds."""

import os
import tempfile
import unittest

from dxcc.limits import MAX_MARK_LENGTH

from tests.support import testdata
from tests.support.adapter import FLD_ADIF, FLD_COUNTRY, MatchMode, TableAdapter
from tests.support.base import (DxccTableTestCase, SENTINEL_MARK,
                                STOCK_DESCRIPTION)


class LoadingTests(DxccTableTestCase):
    def pattern_for(self, table: TableAdapter, callsign: str) -> str:
        found = table.find(callsign, '2020/01/01', MatchMode.PREFIX)
        if found < 0:
            return '<none>'
        return table.pattern(found)

    def test_several_marks_on_one_line_become_several_entries(self):
        table = self.build_table(['AA AB AC' + STOCK_DESCRIPTION])
        # three marks, plus the sentinel build_table appends
        self.assertEqual(4, table.count())
        self.assertGreaterEqual(table.find('AA', '*', MatchMode.PREFIX), 0)
        self.assertGreaterEqual(table.find('AB', '*', MatchMode.PREFIX), 0)
        self.assertGreaterEqual(table.find('AC', '*', MatchMode.PREFIX), 0)

    def test_marks_on_one_line_share_the_description(self):
        table = self.build_table(['AA AB|Shared Land|EU|-1|50.00N|14.00E|28|15||R|=100'])
        a = table.find('AA', '*', MatchMode.PREFIX)
        b = table.find('AB', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(a, 0)
        self.assertGreaterEqual(b, 0)
        self.assertEqual('Shared Land', table.field(a, FLD_COUNTRY))
        self.assertEqual('Shared Land', table.field(b, FLD_COUNTRY))
        self.assertEqual(table.field(a, FLD_ADIF), table.field(b, FLD_ADIF))

    def test_leading_and_trailing_spaces_are_trimmed(self):
        table = self.build_table(['  AA  ' + STOCK_DESCRIPTION])
        found = table.find('AA', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'the trimmed mark should resolve')
        self.assertEqual('AA', table.pattern(found))

    def test_runs_of_spaces_do_not_create_empty_entries(self):
        table = self.build_table(['AA   AB' + STOCK_DESCRIPTION])
        self.assertEqual(3, table.count(), 'two marks plus the sentinel')

    def test_overlong_mark_is_truncated(self):
        # The current CallResolution.tbl really does contain a 42-character
        # token, so this path is live.
        long_mark = 'Q' * (MAX_MARK_LENGTH + 5)
        truncated = 'Q' * MAX_MARK_LENGTH
        table = self.build_table([long_mark + STOCK_DESCRIPTION])
        found = table.find(truncated, '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'the truncated mark should resolve')
        self.assertEqual(MAX_MARK_LENGTH, len(table.pattern(found)),
                         'the stored mark is cut to the limit')

    def test_missing_file_yields_an_empty_table(self):
        # load_from_file reports the problem and marks the table unloaded
        # rather than raising, so callers see an empty table.
        table = self.new_table_from_file(
            os.path.join(testdata.data_dir(), 'definitely-not-here.tab'))
        self.assertEqual(0, table.count())
        self.assertEqual(-1, table.find('OK1ABC', '*', MatchMode.PREFIX))

    def test_empty_file_yields_an_empty_table(self):
        handle, file_name = tempfile.mkstemp(suffix='.tab', prefix='dxcctest-empty')
        os.close(handle)
        try:
            table = self.new_table_from_file(file_name)
            self.assertEqual(0, table.count())
        finally:
            os.unlink(file_name)

    def test_line_without_description_is_ignored(self):
        # No '|' means nothing to describe, so the marks are dropped.
        table = self.build_table(['JUNKLINE', 'AA' + STOCK_DESCRIPTION])
        self.assertEqual(2, table.count(),
                         'only the real mark and the sentinel survive')
        self.assertEqual(-1, table.find('JUNKLINE', '*', MatchMode.EXACT))

    def test_carriage_returns_are_stripped(self):
        # CountryDel.tab ships with CRLF endings; the loader drops every byte
        # below 32, so the CR never reaches a field.
        handle, file_name = tempfile.mkstemp(suffix='.tab', prefix='dxcctest-crlf')
        try:
            with os.fdopen(handle, 'wb') as stream:
                stream.write(('AA' + STOCK_DESCRIPTION + '\r\n').encode('latin-1'))
                stream.write((SENTINEL_MARK + STOCK_DESCRIPTION + '\r\n').encode('latin-1'))
            table = self.new_table_from_file(file_name)
            found = table.find('AA', '*', MatchMode.PREFIX)
            self.assertGreaterEqual(found, 0, 'the mark should resolve')
            self.assertEqual('100', table.field(found, FLD_ADIF))
        finally:
            os.unlink(file_name)

    # --- the two country.tab variants -------------------------------------

    def test_plain_and_expanded_differ_on_guest_operator_calls(self):
        # Every '%'-leading line in the data is a guest-operator pattern of
        # the shape %%%%/B[A-LRSTYZ]0[A-F]%.  In country-plain.tab those sort
        # under '%', above every alphanumeric, so no scan keyed on the
        # callsign's first character can reach them.  The expanded variant
        # duplicates them under 'A'..'Z'; the plain one does not.  Same
        # callsign, two different answers.
        callsign = 'OK1A/BA0AX'
        plain = self.pattern_for(testdata.plain_loaded(), callsign)
        expanded = self.pattern_for(testdata.expanded_loaded(), callsign)
        self.assertNotEqual(plain, expanded,
                            'the two country.tab variants should resolve %s '
                            'differently, but both gave %s' % (callsign, plain))

    def test_expanded_table_resolves_leading_percent_pattern(self):
        expanded = testdata.expanded_loaded()
        found = expanded.find('OK1A/BA0AX', '2020/01/01', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'the expanded copy should be reachable')
        self.assertEqual('China, Xin Jiang (Urumqi City), Guest Operators',
                         expanded.field(found, FLD_COUNTRY))


if __name__ == '__main__':
    unittest.main()
