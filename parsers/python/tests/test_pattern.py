"""Characterisation of the pattern matcher.

The matching helpers are exercised through the public find, which is also the
only surface real callers use.  That is deliberate: the contract that must
not change is the one the callers can see.  The last two tests are additions
over the Pascal suite and poke two quirks directly."""

import unittest

from dxcc.pattern import is_more_specific, pattern_matches
from dxcc.table import _KIND_WILDCARD

from tests.support import testdata
from tests.support.adapter import MatchMode
from tests.support.base import DxccTableTestCase, STOCK_DESCRIPTION


class PatternTests(DxccTableTestCase):
    # --- literals ---------------------------------------------------------

    def test_literal_exact(self):
        self.assert_matches('OK', 'OK')

    def test_literal_is_a_prefix_match(self):
        # A pattern may be shorter than the callsign; this is how prefixes
        # work.
        self.assert_matches('OK', 'OK1ABC')

    def test_callsign_shorter_than_pattern_does_not_match(self):
        self.assert_no_match('OK1', 'OK')

    def test_literal_mismatch(self):
        self.assert_no_match('OK', 'DL')

    # --- '#' digit class --------------------------------------------------

    def test_hash_matches_digit(self):
        self.assert_matches('OK#', 'OK1')

    def test_hash_rejects_letter(self):
        self.assert_no_match('OK#', 'OKA')

    # --- '%' and '?' any-character ----------------------------------------

    def test_percent_matches_letter(self):
        self.assert_matches('OK%', 'OKA')

    def test_percent_matches_digit(self):
        self.assert_matches('OK%', 'OK1')

    def test_question_matches_letter(self):
        self.assert_matches('OK?', 'OKA')

    def test_question_matches_digit(self):
        self.assert_matches('OK?', 'OK1')

    # --- '[...]' character classes ----------------------------------------

    def test_range_class_matches_inside(self):
        self.assert_matches('OK[A-C]', 'OKB')

    def test_range_class_rejects_outside(self):
        self.assert_no_match('OK[A-C]', 'OKD')

    def test_range_class_matches_both_bounds(self):
        self.assert_matches('OK[A-C]', 'OKA')
        self.assert_matches('OK[A-C]', 'OKC')

    def test_enum_class_matches(self):
        self.assert_matches('OK[XYZ]', 'OKY')

    def test_enum_class_rejects_outside(self):
        self.assert_no_match('OK[XYZ]', 'OKW')

    def test_mixed_class_matches_range_and_literal(self):
        # Real data uses this shape, e.g. B[A-LRSTYZ] in the China entries.
        self.assert_matches('OK[A-CXZ]', 'OKB')
        self.assert_matches('OK[A-CXZ]', 'OKX')
        self.assert_matches('OK[A-CXZ]', 'OKZ')
        self.assert_no_match('OK[A-CXZ]', 'OKY')

    def test_reversed_range_matches_nothing_in_between(self):
        # 'C-A' is an empty range; only the literal endpoints can still
        # match.
        self.assert_no_match('OK[C-A]', 'OKB')

    def test_class_counts_as_one_character(self):
        # A whole [..] class consumes exactly one callsign character, so this
        # pattern has effective length 3 and matches a 3-character callsign
        # in exact mode.
        self.assertTrue(self.matches_mode('OK[A-C]', 'OKB', MatchMode.EXACT),
                        '[A-C] should count as one character')

    # --- '=' exact-match entries ------------------------------------------

    def test_equals_requires_whole_callsign(self):
        self.assert_matches('=OK1ABC', 'OK1ABC')

    def test_equals_rejects_longer_callsign(self):
        self.assert_no_match('=OK1ABC', 'OK1ABCD')

    def test_equals_rejects_shorter_callsign(self):
        self.assert_no_match('=OK1ABC', 'OK1AB')

    # --- match modes ------------------------------------------------------

    def test_prefix_mode_allows_longer_callsign(self):
        self.assertTrue(self.matches_mode('OK', 'OK1ABC', MatchMode.PREFIX))

    def test_exact_mode_rejects_longer_callsign(self):
        self.assertFalse(self.matches_mode('OK', 'OK1ABC', MatchMode.EXACT))

    def test_exact_mode_accepts_equal_effective_length(self):
        self.assertTrue(self.matches_mode('OK1', 'OK1', MatchMode.EXACT))

    def test_exact_no_equals_ignores_equals_entries(self):
        # This is the whole point of the third mode: skip '=' exact entries.
        self.assertTrue(self.matches_mode('=OK1ABC', 'OK1ABC', MatchMode.EXACT),
                        '=entry is found in exact mode')
        self.assertFalse(
            self.matches_mode('=OK1ABC', 'OK1ABC', MatchMode.EXACT_NO_EQUALS),
            '=entry must be skipped in exact-no-equals mode')

    def test_exact_no_equals_still_finds_patterns(self):
        self.assertTrue(self.matches_mode('OK1', 'OK1', MatchMode.EXACT_NO_EQUALS))

    # --- winner selection -------------------------------------------------

    def test_longer_pattern_wins(self):
        table = self.build_table([
            'OK' + STOCK_DESCRIPTION,
            'OK1' + STOCK_DESCRIPTION,
        ])
        found = table.find('OK1ABC', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'something should match')
        self.assertEqual('OK1', table.pattern(found),
                         'the longer pattern must win')

    def test_exact_entry_beats_pattern(self):
        table = self.build_table([
            'OK1' + STOCK_DESCRIPTION,
            '=OK1ABC' + STOCK_DESCRIPTION,
        ])
        found = table.find('OK1ABC', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'something should match')
        self.assertEqual('=OK1ABC', table.pattern(found),
                         'the = entry must win outright')

    def test_literal_beats_metacharacter(self):
        table = self.build_table([
            'OK%X' + STOCK_DESCRIPTION,
            'OK1X' + STOCK_DESCRIPTION,
        ])
        # Same effective length, so specificity decides: a literal is more
        # specific than any metacharacter.
        found = table.find('OK1X', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'something should match')
        self.assertEqual('OK1X', table.pattern(found), 'the literal must win')

    def test_earlier_in_collation_wins_tie(self):
        table = self.build_table([
            'OK#X' + STOCK_DESCRIPTION,
            'OK%X' + STOCK_DESCRIPTION,
        ])
        # '#' and '%' are equally specific -- the specificity walk lumps
        # [ ] # % ? together as "metacharacter" and does not rank them
        # against each other.  So neither can displace the other, and the one
        # the scan reaches first wins.  The scan runs in collation order,
        # where '%' (rank 124) precedes '#' (rank 125), regardless of the
        # order in the source file.
        found = table.find('OK1X', '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'something should match')
        self.assertEqual('OK%X', table.pattern(found),
                         'the earlier pattern in collation order must win')

    # --- reachability of the range scan -----------------------------------

    def test_wildcard_in_second_position_is_reachable(self):
        # find runs a second range scan over first-char + [ .. first-char + ?
        # precisely so that patterns whose second character is a
        # metacharacter are still found.  This only works because the
        # collation keeps [ ] % # ? adjacent.
        self.assert_matches('O#1', 'O11')
        self.assert_matches('O[A-C]1', 'OB1')
        self.assert_matches('O%1', 'OX1')

    # --- additions over the Pascal suite ----------------------------------

    def test_second_scan_can_displace_an_exact_winner(self):
        # Addition: pins the post-checked scan loop.  The two-character scan
        # finds the '=' entry and ends -- but the metacharacter scan that
        # follows still examines its first in-range candidate, which can
        # displace the exact winner through the specificity tiebreak.  The
        # only way a non-exact candidate outranks an exact one is the
        # phantom length byte: the '=' entry is 37 characters, so its
        # phantom position-0 character is '%' (a metacharacter), while the
        # candidate's is chr(38) = '&' (a literal) -- and a literal beats a
        # metacharacter on the first comparison.  A pre-checked scan loop
        # would never look at the candidate and would return the '=' entry.
        callsign = 'OK' + 'A' * 34                    # 36 characters
        table = self.build_table([
            '=' + callsign + STOCK_DESCRIPTION,       # 37 chars, phantom '%'
            'O[K]' + 'A' * 34 + STOCK_DESCRIPTION,    # 38 chars, phantom '&'
        ])
        found = table.find(callsign, '*', MatchMode.PREFIX)
        self.assertGreaterEqual(found, 0, 'something should match')
        self.assertEqual('O[K]' + 'A' * 34, table.pattern(found),
                         'the second scan must displace the exact winner of '
                         'the first through the phantom length byte')

    def test_specificity_walk_is_off_by_one_at_both_ends(self):
        # Addition: pins spec/ALGORITHM.md section 4 "The specificity walk is
        # off by one at both ends" on is_more_specific directly.
        #
        # Start: index 0 is the shortstring length byte compared as a
        # character, so a 35-character pattern opens with a phantom '#'.
        # Against an equally long all-literal pattern, that phantom
        # metacharacter loses the first comparison.
        literal_35 = 'A' * 35
        also_35 = 'B' * 35
        self.assertFalse(is_more_specific(literal_35, also_35),
                         'length bytes compare equal (both metacharacter #)')
        literal_34 = 'A' * 34
        # 34 vs 35: chr(34) is '"' (literal), chr(35) is '#' (metacharacter)
        # -- the 34-character pattern wins the phantom position outright.
        self.assertTrue(is_more_specific(literal_34, also_35),
                        'the phantom length byte decides: 34 beats 35')
        self.assertFalse(is_more_specific(also_35, literal_34))
        # End: the final character is never examined, so a trailing
        # metacharacter difference in the last position is invisible.
        self.assertFalse(is_more_specific('AB1', 'AB%'),
                         'the last character is never examined')
        self.assertFalse(is_more_specific('AB%', 'AB1'))

    def test_compiled_matchers_agree_with_pattern_matches(self):
        # Addition: DxccTable accelerates wildcard candidates with regexes
        # compiled mechanically from the pattern (table._compile_wildcard);
        # pattern_matches remains the normative matcher.  This sweeps every
        # distinct wildcard pattern of the real expanded table and asserts
        # the two agree on a bundle of probes derived from the pattern
        # itself: an exact fill, the fill perturbed at each position, and
        # length variants.
        table = testdata.expanded_loaded().table
        checked = set()
        for index, kind in enumerate(table._kinds):
            if kind != _KIND_WILDCARD:
                continue
            pattern = table._patterns[index]
            if pattern in checked:
                continue
            checked.add(pattern)
            matcher = table._matchers[index]

            fill = []
            i = 0
            while i < len(pattern):
                ch = pattern[i]
                if ch == '#':
                    fill.append('5')
                elif ch in '%?':
                    fill.append('J')
                elif ch == '[':
                    body = pattern[i + 1] if i + 1 < len(pattern) else ''
                    fill.append(body if body and body != ']' else 'A')
                    while i < len(pattern) and pattern[i] != ']':
                        i += 1
                else:
                    fill.append(ch)
                i += 1
            base = ''.join(fill)

            probes = {base, base + 'X', base[:-1], base[1:], 'Q' + base[1:]}
            for position in range(len(base)):
                probes.add(base[:position] + '0' + base[position + 1:])
                probes.add(base[:position] + 'Z' + base[position + 1:])
            for probe in probes:
                self.assertEqual(
                    pattern_matches(pattern, probe),
                    matcher.match(probe) is not None,
                    'compiled matcher disagrees: pattern %r, callsign %r'
                    % (pattern, probe))
        self.assertGreater(len(checked), 0)


if __name__ == '__main__':
    unittest.main()
