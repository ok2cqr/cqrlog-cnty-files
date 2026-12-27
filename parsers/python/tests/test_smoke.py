"""Phase 0: proves the shipped data is present, that dxcc.source assembles it
and that the engine loads the result.  If this fails, nothing else in the
suite is meaningful."""

import os
import unittest

from dxcc.source import COUNTRY_FILE_NAMES

from tests.support import testdata
from tests.support.adapter import TableAdapter
from tests.support.refparser import reference_entries


class SmokeTest(unittest.TestCase):
    def test_dxcc_data_is_present(self):
        self.assertTrue(testdata.have_dxcc_data(),
                        'data/dxcc is incomplete -- expected the OK1RR files in '
                        + testdata.dxcc_data_dir())

    def test_mini_table_loads(self):
        table = TableAdapter.from_text(testdata.mini_table())
        # 30 lines, but several carry more than one mark.
        self.assertGreater(table.count(), 30,
                           'mini.tab should yield more than 30 marks, got %d'
                           % table.count())

    def test_plain_table_loads(self):
        table = testdata.plain_loaded()
        # Pinned so that a data refresh which silently loses half the file is
        # caught here, rather than as a puzzling resolution change somewhere
        # else.
        #
        # 21560 -> 21564 when the two OK1/OK2 lines from
        # docs/proposals/ctyfiles-ok-license-gap-1993-2005.md were applied to
        # AreaOK1RR.tbl: two lines carrying two marks each.
        #
        # 21564 -> 21566 when the India VU2[1-9]%% / VU3[1-9]%% lines from
        # docs/proposals/ctyfiles-india-vu22-vu33-2025.md were applied: two
        # new lines of one mark each (VU2 VU3 was split in two, marks
        # unchanged).
        #
        # 21566 -> 23707 when the 2141 exact-call CQ/ITU zone corrections
        # from docs/proposals/ctyfiles-zones-ad1c-2026.md were appended to
        # CallResolution.tbl, one mark each.
        #
        # 23707 -> 23925 with docs/proposals/ctyfiles-ad1c-review-2026.md:
        # 11 prefix marks in AreaOK1RR.tbl, 6 held-back zone calls and 201
        # entity corrections in CallResolution.tbl.
        #
        # 23925 -> 24008 with the second AD1C pass (same proposal): 14 UK
        # Intermediate/Foundation prefix marks in AreaOK1RR.tbl, 9 FCC-checked
        # US calls and 60 dated special/DXpedition/UK calls in
        # CallResolution.tbl.
        #
        # 24008 -> 24012 with docs/proposals/ctyfiles-prefix-schemes-2026.md:
        # DN9 class N, 9W3 class C, 5Z1/5Z2 in AreaOK1RR.tbl.
        #
        # 24012 -> 24053 with docs/proposals/ctyfiles-ad1c-cty3640.md: 25 zone,
        # 4 US-entity and 12 dated calls in CallResolution.tbl from AD1C
        # CTY-3640.
        #
        # 24053 -> 24100 with docs/proposals/ctyfiles-ad1c-cty3641.md: 47 dated
        # W1AW/<area><state> calls in CallResolution.tbl.  Any other movement
        # wants explaining before this number is edited.
        self.assertEqual(24100, table.count(),
                         'mark count of the plain country.tab')

    def test_expanded_table_is_larger(self):
        self.assertGreater(testdata.expanded_loaded().count(),
                           testdata.plain_loaded().count(),
                           'the %-expanded table must hold more marks')

    def test_deleted_table_loads(self):
        table = testdata.deleted_loaded()
        self.assertGreater(table.count(), 0,
                           'country_del.tab should hold marks, got %d'
                           % table.count())

    def test_missing_file_does_not_crash(self):
        # load_from_file reports the problem and marks the table unloaded; it
        # does not raise.
        table = TableAdapter.from_file(
            os.path.join(testdata.data_dir(), 'no-such-file.tab'))
        self.assertEqual(0, table.count(),
                         'a table that failed to load reports no marks')

    def test_merge_order_is_country_call_resolution_area(self):
        # The concatenation order is load-bearing: the sort is stable and
        # find keeps the first of two equally good candidates, so whichever
        # file contributed a mark first wins a tie.  Assert the order rather
        # than trusting the constant.
        self.assertEqual(3, len(COUNTRY_FILE_NAMES))
        self.assertEqual('Country.tab', COUNTRY_FILE_NAMES[0])
        self.assertEqual('CallResolution.tbl', COUNTRY_FILE_NAMES[1])
        self.assertEqual('AreaOK1RR.tbl', COUNTRY_FILE_NAMES[2])

    def test_distinct_description_count_is_pinned(self):
        # Addition over the Pascal 125: pins the no-capacity-ceiling claim of
        # spec/ALGORITHM.md section 8 -- the legacy engine capped
        # descriptions at 10000 and the current files already need 9056.
        # Moves on a data refresh, like the mark count above; 9056 -> 9059
        # with the India local patch (two lines replaced by four); 9059 ->
        # 9185 with the AD1C zone corrections; 9185 -> 9220 with the AD1C
        # review; 9220 -> 9280 with its second pass;
        # 9280 -> 9284 with the prefix-scheme review; 9284 -> 9318 with
        # AD1C CTY-3640; 9318 -> 9365 with CTY-3641.
        entries = reference_entries(testdata.plain_table())
        descriptions = {line.split('\t', 1)[1] for line in entries}
        self.assertEqual(9365, len(descriptions),
                         'distinct descriptions in the plain country.tab')


if __name__ == '__main__':
    unittest.main()
