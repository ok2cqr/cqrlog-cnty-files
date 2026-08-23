"""Characterisation of the custom collation the table index is sorted by.

The expected values below were lifted byte for byte from the original
odbec.pas -- via parsers/pascal/tests/tCollation.pas, which remains the
authoritative copy -- and are kept as literals on purpose: they are the
specification, not a snapshot of whatever dxcc.collation happens to produce
today.

This is not a cosmetic ordering.  find locates patterns whose second
character is a metacharacter by scanning the single range
firstchar+'[' .. firstchar+'?'.  That works only because '[' ']' '%' '#' '?'
occupy five consecutive ranks, above every alphanumeric.  Change this
ordering and DXCC resolution silently changes with it, so the whole 256-byte
mapping is pinned here byte for byte."""

import unittest

from dxcc.collation import collation_rank, sort_key

# The collation for bytes 0..255, transcribed from odbec.pas chr2bec.
EXPECTED_MAPPING = (
    '000102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F'
    '2021227D237C2425262728292A2B792C2D2E2F303132333435363738393A3B7E'
    '3C3D3E3F404142434445464748494A4B4C4D4E4F505152535455567A577B5859'
    '5A5B5C5D5E5F606162636465666768696A6B6C6D6E6F7071727374757677787F'
    '808182838485868788898A8B8C8D8E8F909192939495969798999A9B9C9D9E9F'
    'A0A1A2A3A4A5A6A7A8A9AAABACADAEAFB0B1B2B3B4B5B6B7B8B9BABBBCBDBEBF'
    'C0C1C2C3C4C5C6C7C8C9CACBCCCDCECFD0D1D2D3D4D5D6D7D8D9DADBDCDDDEDF'
    'E0E1E2E3E4E5E6E7E8E9EAEBECEDEEEFF0F1F2F3F4F5F6F7F8F9FAFBFCFDFEFE'
)

# All printable characters, lowest rank first.
EXPECTED_ORDER = (
    ' !"$&\'()*+,-/0123456789:;<=>@ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    '\\^_`abcdefghijklmnopqrstuvwxyz{|}~.[]%#?'
)


class CollationTests(unittest.TestCase):
    def test_whole_mapping_is_unchanged(self):
        actual = ''.join('%02X' % collation_rank(chr(i)) for i in range(256))
        self.assertEqual(EXPECTED_MAPPING, actual,
                         'the collation mapping must not drift')

    def test_printable_characters_are_in_the_expected_order(self):
        ordered = sorted((chr(code) for code in range(32, 127)),
                         key=collation_rank)
        self.assertEqual(EXPECTED_ORDER, ''.join(ordered))

    def test_metacharacters_are_contiguous(self):
        # The five characters the second range scan depends on.
        self.assertEqual(122, collation_rank('['))
        self.assertEqual(123, collation_rank(']'))
        self.assertEqual(124, collation_rank('%'))
        self.assertEqual(125, collation_rank('#'))
        self.assertEqual(126, collation_rank('?'))

    def test_metacharacters_outrank_every_alphanumeric(self):
        bracket = collation_rank('[')
        for group in ('0123456789',
                      'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                      'abcdefghijklmnopqrstuvwxyz'):
            for ch in group:
                self.assertLess(collation_rank(ch), bracket,
                                ch + ' must rank below [')

    def test_digits_sort_below_letters(self):
        self.assertLess(collation_rank('9'), collation_rank('A'))

    def test_lowercase_outranks_uppercase(self):
        # Why a lowercase callsign is the shape most likely to run the search
        # index off the end of the table; see test_robustness.
        self.assertLess(collation_rank('Z'), collation_rank('a'))

    def test_sort_key_strips_a_leading_equals(self):
        # Exact-match entries must sort next to the patterns they compete
        # with, so the '=' marker is dropped before the key is built.
        self.assertEqual(sort_key('OK1ABC'), sort_key('=OK1ABC'))

    def test_sort_key_of_empty_string_is_empty(self):
        self.assertEqual(0, len(sort_key('')))

    def test_sort_key_of_lone_equals_is_empty(self):
        self.assertEqual(0, len(sort_key('=')))

    def test_sort_key_preserves_length(self):
        self.assertEqual(6, len(sort_key('OK1ABC')))
        self.assertEqual(6, len(sort_key('=OK1ABC')),
                         'the = is dropped, so the key is one shorter')

    def test_sort_key_orders_like_the_ranks(self):
        self.assertLess(sort_key('OK'), sort_key('O['), 'OK sorts before O[')
        self.assertLess(sort_key('O['), sort_key('O?'), 'O[ sorts before O?')
        self.assertLess(sort_key('OZ'), sort_key('Oa'), 'OZ sorts before Oa')
        self.assertLess(sort_key('O9'), sort_key('OA'), 'O9 sorts before OA')

    def test_high_bytes_collapse_onto_one_rank(self):
        # The legacy builder scans with 'x < 254' where 255 was meant
        # (odbec.pas:68), so the last two bytes end up sharing rank 254.
        # Harmless for the ASCII data the tables actually contain, but it is
        # behaviour, so it is pinned.
        self.assertEqual(254, collation_rank('\xfe'))
        self.assertEqual(254, collation_rank('\xff'))
        self.assertEqual(collation_rank('\xfe'), collation_rank('\xff'),
                         'the two highest bytes are indistinguishable after collation')


if __name__ == '__main__':
    unittest.main()
