"""Characterisation of prefix validity over time.

Dates are compared as plain strings in 'YYYY/MM/DD' form, which works only
because that format sorts chronologically.  Two sentinel values short-circuit
the comparison entirely: '*' always matches, '!' never does."""

import unittest

from tests.support.adapter import MatchMode, TableAdapter
from tests.support.base import DxccTableTestCase


class DateTests(DxccTableTestCase):
    def table_with_window(self, window: str) -> TableAdapter:
        """A table with one entry whose validity window is given literally,
        e.g. '1990/01/01-1999/12/31'.  Pass '' for an entry with no dates at
        all."""
        # Same shape as the real files: nine data columns, a flag, then the
        # validity window and the ADIF number after '='.
        return self.build_table(
            ['OK1|Test Land|EU|-1|50.00N|14.00E|28|15||R|' + window + '=100'])

    def resolves_on(self, window: str, date: str) -> bool:
        return self.table_with_window(window).find('OK1', date, MatchMode.PREFIX) >= 0

    # --- the two sentinel dates -------------------------------------------

    def test_star_always_matches(self):
        self.assertTrue(self.resolves_on('1990/01/01-1999/12/31', '*'))

    def test_bang_never_matches(self):
        self.assertFalse(self.resolves_on('1990/01/01-1999/12/31', '!'))

    def test_star_matches_even_outside_window(self):
        # '*' short-circuits before the window is looked at.
        self.assertTrue(self.resolves_on('1990/01/01-1990/01/02', '*'))

    def test_bang_rejects_even_inside_window(self):
        self.assertFalse(self.resolves_on('1945/01/01-2050/01/01', '!'))

    # --- ordinary windows -------------------------------------------------

    def test_inside_window_matches(self):
        self.assertTrue(self.resolves_on('1990/01/01-1999/12/31', '1995/06/15'))

    def test_before_window_does_not_match(self):
        self.assertFalse(self.resolves_on('1990/01/01-1999/12/31', '1980/06/15'))

    def test_after_window_does_not_match(self):
        self.assertFalse(self.resolves_on('1990/01/01-1999/12/31', '2005/06/15'))

    def test_window_start_is_inclusive(self):
        self.assertTrue(self.resolves_on('1990/01/01-1999/12/31', '1990/01/01'))

    def test_window_end_is_inclusive(self):
        self.assertTrue(self.resolves_on('1990/01/01-1999/12/31', '1999/12/31'))

    def test_day_before_start_does_not_match(self):
        self.assertFalse(self.resolves_on('1990/01/02-1999/12/31', '1990/01/01'))

    def test_day_after_end_does_not_match(self):
        self.assertFalse(self.resolves_on('1990/01/01-1999/12/30', '1999/12/31'))

    # --- absent dates -----------------------------------------------------

    def test_missing_dates_use_defaults(self):
        # An entry with an empty window is valid across the whole default
        # range.
        self.assertTrue(self.resolves_on('', '1945/01/01'))
        self.assertTrue(self.resolves_on('', '2020/06/15'))
        self.assertTrue(self.resolves_on('', '2050/01/01'))

    def test_missing_dates_reject_before_default_start(self):
        self.assertFalse(self.resolves_on('', '1944/12/31'),
                         'the default window starts at 1945/01/01')

    def test_missing_dates_reject_after_default_end(self):
        self.assertFalse(self.resolves_on('', '2050/01/02'),
                         'the default window ends at 2050/01/01')

    # --- half-open windows ------------------------------------------------

    def test_open_ended_start_uses_default_end(self):
        # 'from' only, no '-': everything after the given date, up to the
        # default end.  Real data uses this shape.
        self.assertFalse(self.resolves_on('2000/06/15', '2000/06/14'))
        self.assertTrue(self.resolves_on('2000/06/15', '2000/06/15'))
        self.assertTrue(self.resolves_on('2000/06/15', '2049/12/31'))
        self.assertFalse(self.resolves_on('2000/06/15', '2050/01/02'))

    def test_open_ended_end_uses_default_start(self):
        # '-to': everything from the default start up to the given date.
        # This is the shape CountryDel.tab uses for deleted entities.
        self.assertTrue(self.resolves_on('-1975/07/01', '1960/01/01'))
        self.assertTrue(self.resolves_on('-1975/07/01', '1975/07/01'))
        self.assertFalse(self.resolves_on('-1975/07/01', '1975/07/02'))

    # --- string comparison artefacts --------------------------------------

    def test_year_only_sorts_below_full_date(self):
        # Comparison is lexicographic, so a bare year is smaller than any
        # date in that same year.  '2006' < '2006/01/01' because the shorter
        # string runs out first.  Entries in the wild rely on this.
        self.assertTrue(self.resolves_on('2006-2006/12/31', '2006/01/01'),
                        'bare year as window start behaves as the very start of it')
        self.assertFalse(self.resolves_on('2000/01/01-2006', '2006/01/01'),
                         'a bare year as window END excludes the whole year')

    # --- consistency ------------------------------------------------------

    def test_is_valid_on_agrees_with_find(self):
        table = self.table_with_window('1990/01/01-1999/12/31')
        found = table.find('OK1', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'the entry should exist')
        self.assertTrue(table.is_valid_on(found, '1995/06/15'))
        self.assertFalse(table.is_valid_on(found, '1980/06/15'))
        self.assertFalse(table.is_valid_on(found, '2005/06/15'))
        self.assertTrue(table.is_valid_on(found, '*'))
        self.assertFalse(table.is_valid_on(found, '!'))


if __name__ == '__main__':
    unittest.main()
