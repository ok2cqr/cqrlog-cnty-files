"""Pins down what the twelve field indices mean, by checking the engine
against an independent parser (tests.support.refparser) over every entry in
the real tables."""

import unittest

from tests.support import testdata
from tests.support.adapter import (FLD_ADIF, FLD_ADIF_COL, FLD_CONTINENT,
                                   FLD_COUNTRY, FLD_FLAG, FLD_ITU,
                                   FLD_LATITUDE, FLD_LONGITUDE,
                                   FLD_UTC_OFFSET, FLD_VALID_FROM,
                                   FLD_VALID_TO, FLD_WAZ, MatchMode,
                                   OUT_OF_RANGE_MARKER)
from tests.support.base import DxccTableTestCase
from tests.support.refparser import engine_entries, reference_entries

DEFAULT_VALID_FROM = '1945/01/01'
DEFAULT_VALID_TO = '2050/01/01'

SAMPLE = 'ZK1|Sample Land|OC|-11|21.20S|159.80W|62|32|191|R|1990/01/01-1999/12/31=234'


class FieldTests(DxccTableTestCase):
    def field_of(self, marks: str, line: str, field_no: int) -> str:
        """Reads one field of a one-line table."""
        table = self.build_table([line])
        found = table.find(marks, '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0,
                                'fixture line should resolve: ' + line)
        return table.field(found, field_no)

    def compare_whole_table(self, name: str, table_text: str) -> None:
        expected = reference_entries(table_text)
        actual = engine_entries(self.new_table(table_text))

        if expected != actual:
            diff = []
            shown = 0
            for i, want in enumerate(expected):
                if i >= len(actual):
                    diff.append('missing: ' + want)
                    shown += 1
                elif want != actual[i]:
                    diff.append('expected: ' + want)
                    diff.append('actual:   ' + actual[i])
                    shown += 1
                if shown >= 5:
                    break
            self.fail('%s: reference parser and engine disagree (%d vs %d '
                      'entries)\n%s'
                      % (name, len(expected), len(actual), '\n'.join(diff)))

        self.assertGreater(len(expected), 0, 'the table should not be empty')

    def test_plain_table_matches_reference_parser(self):
        self.compare_whole_table('country.tab (plain)', testdata.plain_table())

    def test_expanded_table_matches_reference_parser(self):
        self.compare_whole_table('country.tab (expanded)', testdata.expanded_table())

    def test_deleted_table_matches_reference_parser(self):
        self.compare_whole_table('country_del.tab', testdata.deleted_table())

    # --- what each index actually holds -----------------------------------

    def test_country_is_field_zero(self):
        self.assertEqual('Sample Land', self.field_of('ZK1', SAMPLE, FLD_COUNTRY))

    def test_continent_is_field_one(self):
        self.assertEqual('OC', self.field_of('ZK1', SAMPLE, FLD_CONTINENT))

    def test_utc_offset_is_field_two(self):
        self.assertEqual('-11', self.field_of('ZK1', SAMPLE, FLD_UTC_OFFSET))

    def test_coordinates_are_fields_three_and_four(self):
        self.assertEqual('21.20S', self.field_of('ZK1', SAMPLE, FLD_LATITUDE))
        self.assertEqual('159.80W', self.field_of('ZK1', SAMPLE, FLD_LONGITUDE))

    def test_itu_is_field_five_and_waz_is_field_six(self):
        self.assertEqual('62', self.field_of('ZK1', SAMPLE, FLD_ITU))
        self.assertEqual('32', self.field_of('ZK1', SAMPLE, FLD_WAZ))

    def test_adif_is_field_eleven(self):
        # This is the one CQRLOG reads.
        self.assertEqual('234', self.field_of('ZK1', SAMPLE, FLD_ADIF))

    def test_adif_column_is_field_seven_and_flag_is_field_eight(self):
        self.assertEqual('191', self.field_of('ZK1', SAMPLE, FLD_ADIF_COL))
        self.assertEqual('R', self.field_of('ZK1', SAMPLE, FLD_FLAG))

    # --- the '=' synthesis ------------------------------------------------

    def test_adif_is_synthesised_when_no_equals_present(self):
        # 340 real lines have no '=' at all.  The engine appends one built
        # from the adif column, so field 11 is never empty.
        line = 'ZK2|No Equals Land|OC|-11|21.20S|159.80W|62|32|191||'
        self.assertEqual('191', self.field_of('ZK2', line, FLD_ADIF))
        self.assertEqual(DEFAULT_VALID_FROM,
                         self.field_of('ZK2', line, FLD_VALID_FROM),
                         'the window is empty, so the defaults apply')
        self.assertEqual(DEFAULT_VALID_TO, self.field_of('ZK2', line, FLD_VALID_TO))

    def test_explicit_adif_overrides_the_column(self):
        # Column 9 says 191, the '=' says 234; field 11 follows the '='.
        self.assertEqual('234', self.field_of('ZK1', SAMPLE, FLD_ADIF))
        self.assertEqual('191', self.field_of('ZK1', SAMPLE, FLD_ADIF_COL))

    def test_out_of_range_index_is_reported(self):
        table = self.build_table([SAMPLE])
        self.assertEqual(OUT_OF_RANGE_MARKER,
                         table.field(table.count() + 10, FLD_COUNTRY),
                         'reading past the last entry yields the marker')


if __name__ == '__main__':
    unittest.main()
