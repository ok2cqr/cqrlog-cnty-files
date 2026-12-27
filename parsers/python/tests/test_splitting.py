"""The callsign-splitting layer: DxccResolver.

The Pascal originals of these tests were written differentially, against a
verbatim copy of the original CQRLOG engine, to show that exactly one
behavioural change was intended -- the Argentine province suffixes -- and
that nothing else moved.  Where a comment says "the original produced X", X
was measured from that engine before it was retired; the values live on here
as literals."""

import unittest

from dxcc.resolver import DxccResolver
from dxcc.suffix_rules import DxccSuffixRules
from dxcc.table import DxccTable

from tests.support import testdata

ARGENTINE_PREFIX_LIST = ('LU', 'LW', 'AY', 'AZ', 'LO', 'LP', 'LQ', 'LR',
                         'LS', 'LT', 'LV')

# The letters the original leaves out of its suffix-letter set AND that the
# country files do not patch up with an explicit slash pattern.
#
# The original omits F, G, I, K and W because each is a major DXCC prefix.
# For W the data authors added L[O-W][1-9]%%%/W -> Chubut, and for X they
# added /X[A-O] and /X[P-Z], so those two resolve correctly through the table
# before the splitting rules ever run.  F, G, I and K got no such entry, so
# they are the four that actually break.
MISSED_LETTERS = 'FGIK'

# The key the original produced for LU1AAA/<missed letter>: its generic
# branch set the key to the bare suffix, then probed prefix[1..2]+'/'+suffix
# in prefix mode.  Measured from the legacy engine.
OLD_KEY_FOR_MISSED_LETTER = 'LU/'

_shared = {}


def _resolver() -> DxccResolver:
    # Built once; every part of it is immutable after load.
    if 'resolver' not in _shared:
        valid = DxccTable()
        valid.load_from_string(testdata.canonical_table())
        deleted = DxccTable()
        deleted.load_from_string(testdata.deleted_table())
        rules = DxccSuffixRules()
        rules.load_exceptions(testdata.exceptions_file())
        rules.load_ambiguous(testdata.ambiguous_file())
        _shared['resolver'] = DxccResolver(valid, deleted, rules)
    return _shared['resolver']


class SplittingTests(unittest.TestCase):
    def setUp(self):
        self.resolver = _resolver()

    def new_key(self, callsign: str, date: str = '2020/01/01') -> str:
        return self.resolver.effective_callsign(callsign, date).key

    def country_for(self, callsign: str) -> str:
        found = self.resolver.lookup(self.new_key(callsign), '2020/01/01')
        if found.found:
            return found.entry.country
        return '<no match>'

    def adif_for(self, callsign: str) -> int:
        found = self.resolver.lookup(self.new_key(callsign), '2020/01/01')
        if found.found:
            return found.adif
        return 0

    # --- the fix ----------------------------------------------------------

    def test_argentine_region_suffix_rewrites_character_four(self):
        self.assertEqual('LU1ZAA', self.new_key('LU1AAA/Z'))
        self.assertEqual('LU1MAA', self.new_key('LU1AAA/M'))
        self.assertEqual('LU1HAA', self.new_key('LU1AAA/H'))

    def test_argentine_letters_the_original_missed(self):
        # F G I K W were absent from the original's suffix-letter set because
        # they are foreign DXCC prefixes; for Argentine calls they are
        # provinces.
        for letter in MISSED_LETTERS:
            self.assertEqual('LU1' + letter + 'AA',
                             self.new_key('LU1AAA/' + letter),
                             'LU1AAA/' + letter + ' should rewrite character 4')
            # The original fell through to its generic branch and probed
            # 'LU/<letter>' instead -- measured, before the legacy engine was
            # retired.  Asserting it here is what makes this a test of the
            # fix rather than of the fixture: if the new key ever equalled
            # the old one, the province would be lost again and this would
            # fail.
            self.assertNotEqual(OLD_KEY_FOR_MISSED_LETTER + letter,
                                self.new_key('LU1AAA/' + letter),
                                'the fix must differ from the original key LU/'
                                + letter)

    def test_argentine_letters_already_patched_in_the_table(self):
        # /W and /X are carried by explicit slash patterns in AreaOK1RR.tbl,
        # so the exact-match attempt at the top of the splitter answers them
        # before any rewriting happens.  Both implementations must leave
        # these alone -- the fix must not "helpfully" take them over.
        # The original produced 'LU1AAA/W' here too.
        self.assertEqual('LU1AAA/W', self.new_key('LU1AAA/W'))
        self.assertEqual('Argentina, Chubut (CH)', self.country_for('LU1AAA/W'))

        self.assertEqual('LU1AAA/XA', self.new_key('LU1AAA/XA'))
        self.assertEqual('Argentina, Santa Cruz (SC)', self.country_for('LU1AAA/XA'))
        self.assertEqual('Argentina, Tierra del Fuego (TF)',
                         self.country_for('LU1AAA/XZ'))

    def test_argentine_mobile_and_portable_keep_their_region(self):
        # /M and /P are mobile and portable for everyone else, but Mendoza
        # and San Juan for Argentina.  The original special-cased this for LU
        # only.
        self.assertEqual('LU1MAA', self.new_key('LU1AAA/M'))
        self.assertEqual('LU1PAA', self.new_key('LU1AAA/P'))
        self.assertEqual('LW1MAA', self.new_key('LW1AAA/M'))
        self.assertEqual('LW1PAA', self.new_key('LW1AAA/P'))

        # ...and stay mobile/portable for everyone else.
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/M'))
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/P'))
        self.assertEqual('DL1ABC', self.new_key('DL1ABC/M'))

    def test_companion_prefixes_behave_like_lu(self):
        for prefix in ARGENTINE_PREFIX_LIST:
            self.assertEqual(prefix + '1ZAA', self.new_key(prefix + '1AAA/Z'),
                             prefix + '1AAA/Z should become ' + prefix + '1ZAA')

    def test_argentine_suffix_resolves_to_the_right_province(self):
        # End to end: the key the splitter produces, resolved through the
        # table.
        self.assertEqual('Argentina, Buenos Aires (CF)', self.country_for('LU1AAA'))
        self.assertEqual('Antarctica', self.country_for('LU1AAA/Z'))
        self.assertEqual('Argentina, Santa Fe (SF)', self.country_for('LU1AAA/F'))
        self.assertEqual('Argentina, Cordoba (CD)', self.country_for('LU1AAA/H'))
        self.assertEqual('Argentina, Misiones (MN)', self.country_for('LU1AAA/I'))
        self.assertEqual('Argentina, Tucuman (TM)', self.country_for('LU1AAA/K'))
        self.assertEqual('Argentina, Mendoza (MZ)', self.country_for('LU1AAA/M'))
        self.assertEqual('Argentina, San Juan (SJ)', self.country_for('LU1AAA/P'))
        # Chubut arrives via the table's own /W pattern rather than a
        # rewrite.
        self.assertEqual('Argentina, Chubut (CH)', self.country_for('LU1AAA/W'))

    def test_the_fix_changes_the_province_not_the_entity(self):
        # The six forms the fix actually touches, and what the original
        # resolved each of them to -- measured.  All ADIF 100.
        affected = ('LU1AAA/F', 'LU1AAA/G', 'LU1AAA/I', 'LU1AAA/K',
                    'LW1AAA/M', 'LW1AAA/P')
        old_country = ('Argentina', 'Argentina', 'Argentina', 'Argentina',
                       'Argentina, Buenos Aires (CF)',
                       'Argentina, Buenos Aires (CF)')

        # It is tempting to read the original as "F is France, so LU1AAA/F
        # resolved as France".  It did not.  The branch sets the key to the
        # bare suffix, but the statement right after it probes
        # prefix[:2] + '/' + suffix in PREFIX mode, where the callsign may be
        # longer than the pattern -- and 'LU' is itself a mark.  So the probe
        # hit, and the old answer was plain Argentina: measured key 'LU/F',
        # measured country 'Argentina'.
        self.assertEqual('Argentina, Santa Fe (SF)', self.country_for('LU1AAA/F'))

        # The same mechanism for a non-Argentine call, where both engines
        # agree: DL1ABC/F resolves through 'DL/F' as Germany, not France.
        self.assertEqual('DL/F', self.new_key('DL1ABC/F'))
        self.assertEqual('Federal Republic of Germany', self.country_for('DL1ABC/F'))

        # Which is why the fix moves no DXCC entity: every Argentine province
        # shares ADIF 100.  It sharpens the province, and the province is
        # what the log shows.  Confirmed over a 58184-QSO log -- zero ADIF
        # differences; see docs/EQUIVALENCE.md.
        for callsign, old in zip(affected, old_country):
            self.assertEqual(100, self.adif_for(callsign),
                             callsign + ' should still be ADIF 100')
            self.assertNotEqual(old, self.country_for(callsign),
                                callsign + ' should change province, but still '
                                'reads ' + old)

    # --- everything else must be unchanged --------------------------------

    def test_non_argentine_slash_forms_are_unchanged(self):
        cases = (
            'OK1ABC/P', 'OK1ABC/M', 'OK1ABC/QRP', 'OK1ABC/1', 'OK1ABC/OK2',
            'DL1ABC/LH', 'DL1ABC/F', 'DL1ABC/A', 'KL7AA/1', 'W1AW/4',
            'SP2AD/1', 'ZL1AMO/C', 'RA1AAA/2/M', 'VP2E/G4XYZ', 'G4XYZ/VP2E',
            'F/OK1ABC', 'OK1ABC/MM', 'OK1ABC/AM')
        # The key the original produced for each, measured before it was
        # retired.  '?' is the splitter's "maritime or aeronautical mobile,
        # no country".
        expected = (
            'OK1ABC', 'OK1ABC', 'OK1ABC', 'OK1ABC', 'OK1ABC',
            'DL1ABC', 'DL/F', 'DL/A', 'W1', 'W4',
            'SP1AD', 'ZL/C', 'RA2AAA', 'VP2E', 'VP2E',
            'F', '?', '?')
        for callsign, want in zip(cases, expected):
            self.assertEqual(want, self.new_key(callsign),
                             'splitting ' + callsign)

    # --- ported behaviour worth stating outright --------------------------

    def test_maritime_and_aeronautical_mobile_have_no_country(self):
        self.assertEqual('?', self.new_key('OK1ABC/MM'))
        self.assertEqual('?', self.new_key('OK1ABC/AM'))
        self.assertEqual('?', self.new_key('OK1ABC/MM1'))
        self.assertEqual('?', self.new_key('OK1ABC/1/MM'))

    def test_ignored_suffixes_fall_back_to_the_operator_call(self):
        # /LH is a lighthouse, not the LH prefix.
        self.assertEqual('DL1ABC', self.new_key('DL1ABC/LH'))
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/QRP'))
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/QRPP'))
        # A long all-letter suffix is free text.
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/PORTABLE'))

    def test_digit_suffix_renumbers_the_call_area(self):
        # SP2AD/1 -> SP1AD: the digit replaces character 3.
        self.assertEqual('SP1AD', self.new_key('SP2AD/1'))
        # A multi-digit suffix is a serial, not an area.
        self.assertEqual('OK1ABC', self.new_key('OK1ABC/12'))

    def test_us_calls_move_to_the_w_district(self):
        self.assertEqual('W1', self.new_key('KL7AA/1'))
        self.assertEqual('W4', self.new_key('W1AW/4'))

    def test_verbatim_slash_entries_need_no_splitting(self):
        # Listed with the slash in CallResolution.tbl, so the first
        # exact-match attempt wins and nothing is rewritten.
        result = self.resolver.effective_callsign('LU2ERA/Z', '2020/01/01')
        self.assertEqual('LU2ERA/Z', result.key)
        self.assertTrue(result.already_resolved,
                        'an exact hit should report the answer as already resolved')

    def test_short_callsigns_do_not_corrupt_memory(self):
        # The original wrote character 3 and 4 of the prefix without checking
        # the length, which is undefined behaviour on anything shorter.
        # These must simply return something.
        for short in ('LU/Z', 'LU1/Z', 'L/Z', '/Z', 'LU/', 'A/1', 'LU/1',
                      'X/', '//'):
            self.assertNotEqual('\x01', self.new_key(short),
                                'splitting ' + short + ' should not raise')

    # --- the ambiguous-prefix warning -------------------------------------

    def check_ambiguous(self, calls, expected: bool) -> None:
        rules = DxccSuffixRules()
        rules.load_ambiguous(testdata.ambiguous_file())
        for call in calls:
            with self.subTest(call=call):
                self.assertEqual(expected, rules.is_ambiguous(call))

    def test_ambiguous_without_slash_matches_from_the_start(self):
        self.check_ambiguous(('3D2', '3D2AG', 'R1ABC', 'J42004P'), True)
        self.check_ambiguous(('', '3D', '3d2ag', 'OK1AA', 'LU1ABC', 'LU1ZA'), False)

    def test_ambiguous_with_slash_probes_two_characters_and_the_suffix_initial(self):
        self.check_ambiguous(('LU1ABC/Z', 'LU1ABC/ZA', 'LU/Z'), True)
        # 3D2/OK1AA probes 3D/O and 3D2AG/P probes 3D/P, so neither is
        # flagged even though 3D2 is listed.  That is what CQRLOG does.
        self.check_ambiguous((
            'LU1ABC/P', 'LU1ABC/P/Z', 'LU1ABC/', 'L/Z', '/Z', '3D2/OK1AA',
            '3D2AG/P', 'OK1AA/Z'), False)

    def test_blank_ambiguous_line_matches_nothing(self):
        rules = DxccSuffixRules()
        rules.ambiguous = ['']
        for call in ('', 'OK1AA', 'LU1ABC/Z'):
            self.assertFalse(rules.is_ambiguous(call))


if __name__ == '__main__':
    unittest.main()
