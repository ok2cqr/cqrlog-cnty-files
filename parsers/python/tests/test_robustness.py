"""Sweeps the real tables with every plausible callsign shape and asserts
that nothing raises.

This is not paranoia.  The legacy engine's binary search could leave its
index one past the last entry and die on the next dereference; whether that
happened depended entirely on whether the table contained a mark that sorts
above the probe key -- a property of the data, not of the code.  The real
tables survive today.  These tests pin that down so a future country-file
update, or a change to the collation order, cannot break it quietly."""

import unittest

from tests.support import testdata
from tests.support.adapter import MatchMode, TableAdapter
from tests.support.base import DxccTableTestCase

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'


class RobustnessTests(DxccTableTestCase):
    def sweep_prefixes(self, table: TableAdapter, length: int) -> str:
        """Returns a space-separated list of the prefixes that raised, or ''
        if none."""
        result = ''
        for first in ALPHABET:
            for second in ALPHABET:
                prefix = first if length == 1 else first + second
                for mode in MatchMode:
                    try:
                        table.find(prefix + '9ZZ', '2020/01/01', mode)
                    except Exception as error:  # noqa: BLE001 -- the point of the test
                        # one example is enough; keep the message readable
                        return result + prefix + '(' + type(error).__name__ + ') '
                if length == 1:
                    break
        return result

    def test_plain_table_survives_one_char_prefixes(self):
        self.assertEqual('', self.sweep_prefixes(testdata.plain_loaded(), 1),
                         'prefixes that raised')

    def test_plain_table_survives_two_char_prefixes(self):
        self.assertEqual('', self.sweep_prefixes(testdata.plain_loaded(), 2),
                         'prefixes that raised')

    def test_expanded_table_survives_two_char_prefixes(self):
        self.assertEqual('', self.sweep_prefixes(testdata.expanded_loaded(), 2),
                         'prefixes that raised')

    def test_deleted_table_survives_two_char_prefixes(self):
        # Only 63 entries, so this is the table most exposed to the overrun.
        self.assertEqual('', self.sweep_prefixes(testdata.deleted_loaded(), 2),
                         'prefixes that raised')

    def test_empty_callsign_does_not_crash(self):
        self.assertEqual(-1,
                         testdata.plain_loaded().find('', '2020/01/01',
                                                      MatchMode.PREFIX),
                         'an empty callsign resolves to nothing')

    def test_overlong_callsign_does_not_crash(self):
        # Longer than the 40-character mark limit; the legacy engine
        # truncated silently when the value was assigned to its string[40]
        # parameter, which is what the adapter reproduces.
        table = testdata.plain_loaded()
        table.find('O' * 60, '2020/01/01', MatchMode.PREFIX)
        table.find('OK1ABC' + 'X' * 50, '2020/01/01', MatchMode.PREFIX)

    def test_lowercase_callsign_does_not_crash(self):
        # Lowercase sorts above every uppercase mark, so this is the shape
        # most likely to run the search index off the end.
        table = testdata.plain_loaded()
        table.find('ok1abc', '2020/01/01', MatchMode.PREFIX)
        table.find('zz9zz', '2020/01/01', MatchMode.PREFIX)

    def test_punctuation_callsign_does_not_crash(self):
        table = testdata.plain_loaded()
        table.find('/', '2020/01/01', MatchMode.PREFIX)
        table.find('OK1/', '2020/01/01', MatchMode.PREFIX)
        table.find('-', '2020/01/01', MatchMode.PREFIX)
        table.find('?', '2020/01/01', MatchMode.PREFIX)


if __name__ == '__main__':
    unittest.main()
