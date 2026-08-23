"""Argentina, which is the hardest shape in the whole table.

Argentine regions are encoded in the *fourth character* of the callsign, not
in a prefix: LU1FAA is Santa Fe, LU1HAA is Cordoba, LU1AAA is Buenos Aires.
When an operator transmits from somewhere else they append a single letter,
so LU1AAA becomes LU1AAA/Z -- and the splitting layer turns that into a
lookup key by overwriting character 4:

    LU1AAA + /Z  ->  LU1ZAA

which is what actually reaches this parser.

The stakes are higher than a wrong region name: LU#Z is not an Argentine
province at all, it is *Antarctica* -- a separate DXCC entity.  Resolving
LU1AAA/Z as Buenos Aires would put a QSO in the wrong country, and a wrong
country changes the DXCC standings.

These tests exercise the parser with the keys that layer produces.  The
transformation itself lives in dxcc.resolver and is covered by
test_splitting."""

import unittest

from tests.support import testdata
from tests.support.adapter import FLD_COUNTRY, MatchMode


class ArgentinaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Shared and read-only; the table is immutable after load.
        cls.table = testdata.canonical_loaded()

    def country_of(self, callsign: str) -> str:
        found = self.table.find(callsign, '2020/01/01', MatchMode.PREFIX)
        if found < 0:
            return '<no match>'
        return self.table.field(found, FLD_COUNTRY)

    def pattern_of(self, callsign: str) -> str:
        found = self.table.find(callsign, '2020/01/01', MatchMode.PREFIX)
        if found < 0:
            return '<no match>'
        return self.table.pattern(found)

    def assert_country(self, callsign: str, expected: str) -> None:
        self.assertEqual(expected, self.country_of(callsign),
                         'resolving ' + callsign)

    def assert_pattern(self, callsign: str, expected: str) -> None:
        self.assertEqual(expected, self.pattern_of(callsign),
                         'pattern matched for ' + callsign)

    def assert_country_contains(self, callsign: str, fragment: str) -> None:
        # The CallResolution descriptions for Antarctic bases are long prose,
        # so match on a distinctive fragment rather than pinning the whole
        # sentence.
        country = self.country_of(callsign)
        self.assertIn(fragment, country,
                      'resolving %s: expected something containing "%s", got '
                      '"%s"' % (callsign, fragment, country))

    def test_home_region_comes_from_the_fourth_character(self):
        # Same operator prefix, different fourth character, different
        # province.
        self.assert_country('LU1FAA', 'Argentina, Santa Fe (SF)')
        self.assert_country('LU1HAA', 'Argentina, Cordoba (CD)')
        self.assert_country('LU1JAA', 'Argentina, Entre Rios (ER)')
        self.assert_country('LU1MAA', 'Argentina, Mendoza (MZ)')
        self.assert_country('LU1WAA', 'Argentina, Chubut (CH)')
        self.assert_country('LU1YAA', 'Argentina, Neuquen (NQ)')

    def test_buenos_aires_city_and_province_are_different(self):
        # LU#[A-C] is the federal capital, LU#[D-E] the surrounding province.
        self.assert_country('LU1AAA', 'Argentina, Buenos Aires (CF)')
        self.assert_country('LU1CAA', 'Argentina, Buenos Aires (CF)')
        self.assert_country('LU1DAA', 'Argentina, Buenos Aires Province (BA)')
        self.assert_country('LU1EAA', 'Argentina, Buenos Aires Province (BA)')

    def test_region_letters_split_by_range(self):
        # LU#G is split in two by the fifth character.
        self.assert_country('LU1GAA', 'Argentina, Chaco (CC)')
        self.assert_country('LU1GOA', 'Argentina, Chaco (CC)')
        self.assert_country('LU1GPA', 'Argentina, Formosa (FO)')
        self.assert_country('LU1GZA', 'Argentina, Formosa (FO)')

    def test_santa_cruz_and_tierra_del_fuego_split_by_range(self):
        # LU[1-9]X[A-O] versus LU[1-9]X[P-Z].
        self.assert_country('LU1XAA', 'Argentina, Santa Cruz (SC)')
        self.assert_country('LU9XOA', 'Argentina, Santa Cruz (SC)')
        self.assert_country('LU1XPA', 'Argentina, Tierra del Fuego (TF)')
        self.assert_country('LU9XZA', 'Argentina, Tierra del Fuego (TF)')

    def test_lw_prefix_resolves_like_lu(self):
        # Every LU pattern has an LW twin on the same line, sharing the
        # description.
        self.assert_country('LW1FAA', 'Argentina, Santa Fe (SF)')
        self.assert_country('LW1AAA', 'Argentina, Buenos Aires (CF)')
        self.assert_country('LW1XPA', 'Argentina, Tierra del Fuego (TF)')

    # --- the point of the whole unit --------------------------------------

    def test_slash_z_key_resolves_to_antarctica_not_buenos_aires(self):
        # LU1AAA at home.
        self.assert_country('LU1AAA', 'Argentina, Buenos Aires (CF)')
        # LU1AAA/Z, after the splitter rewrites character 4, is a different
        # DXCC entity entirely -- not a different Argentine province.
        self.assert_country('LU1ZAA', 'Antarctica')
        self.assertNotEqual(self.country_of('LU1AAA'), self.country_of('LU1ZAA'),
                            'LU1AAA and LU1AAA/Z must not resolve to the same entity')

    def test_antarctic_bases_beat_the_plain_z_region(self):
        # Named bases are '=' exact entries in CallResolution.tbl, and an
        # exact entry wins outright over any pattern -- so these beat both
        # LU#Z from AreaOK1RR.tbl and the LU#ZAB area pattern.
        self.assert_pattern('LU1ZAB', '=LU1ZAB')
        self.assert_country_contains('LU1ZAB', 'Matienzo')

        self.assert_pattern('LU1ZD', '=LU1ZD')
        self.assert_country_contains('LU1ZD', 'San Martin')

        # ...but a Z with nothing special after it falls through to the area
        # pattern, which is plain Antarctica.
        self.assert_pattern('LU1ZAA', 'LU#Z')
        self.assert_country('LU1ZAA', 'Antarctica')

    def test_exact_entry_stops_winning_once_its_window_closes(self):
        # =LU1ZBM is a real operation that ran only during 2004.  Inside that
        # window the exact entry wins; outside it the area pattern LU#ZB
        # takes over.  So the same callsign legitimately resolves to two
        # different places depending on the QSO date -- which is the entire
        # reason lookups carry a date.
        found = self.table.find('LU1ZBM', '2004/06/15', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'LU1ZBM should resolve in 2004')
        self.assertEqual('=LU1ZBM', self.table.pattern(found),
                         'inside its window the exact entry wins')
        self.assertIn('Marambio', self.table.field(found, FLD_COUNTRY),
                      'expected the Marambio base description, got '
                      + self.table.field(found, FLD_COUNTRY))

        self.assert_pattern('LU1ZBM', 'LU#ZB')
        self.assertNotIn('Marambio', self.country_of('LU1ZBM'),
                         'outside the window it must not resolve to Marambio')

    def test_slash_forms_stored_as_exact_entries_need_no_splitting(self):
        # Some Argentine portable calls are listed verbatim, slash and all,
        # so the splitter's first move -- try the whole string as an exact
        # match -- resolves them without any rewriting.
        self.assert_pattern('LU2ERA/Z', '=LU2ERA/Z')
        self.assert_country_contains('LU2ERA/Z', 'Orcadas')
        self.assert_pattern('LU8DBS/Z', '=LU8DBS/Z')
        self.assert_country_contains('LU8DBS/Z', 'Esperanza')

    def test_every_region_letter_resolves_to_argentina_or_antarctica(self):
        # Whatever letter the operator appends, the resulting key must land
        # on an Argentine or Antarctic entity -- never on some unrelated
        # country that happens to own that letter as a prefix.
        wrong = ''
        for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            country = self.country_of('LU1' + letter + 'AA')
            if 'Argent' not in country and 'Antarctica' not in country:
                wrong += 'LU1%sAA=%s ' % (letter, country)
        self.assertEqual('', wrong,
                         'region keys landing outside Argentina/Antarctica')

    def test_all_region_keys_are_distinct_where_expected(self):
        # Sanity check that the fourth character really is doing the work:
        # the 26 possible keys must produce a good spread of entities, not
        # one answer.
        seen = set()
        for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            country = self.country_of('LU1' + letter + 'AA')
            if country != '<no match>':
                seen.add(country)
        self.assertGreaterEqual(len(seen), 18,
                                'expected many distinct entities across the '
                                'region letters, got %d' % len(seen))


if __name__ == '__main__':
    unittest.main()
