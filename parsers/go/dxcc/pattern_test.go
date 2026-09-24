package dxcc

// Characterisation of the pattern matcher.
//
// The matching helpers are exercised through the public Find, which is also
// the only surface real callers use: the contract that must not change is
// the one callers can see.  The last three tests are additions over the
// Pascal suite and poke quirks directly.

import (
	"strings"
	"testing"
)

// --- literals -------------------------------------------------------------

func TestLiteralExact(t *testing.T) { assertMatches(t, "OK", "OK") }

func TestLiteralIsAPrefixMatch(t *testing.T) {
	// A pattern may be shorter than the callsign; this is how prefixes work.
	assertMatches(t, "OK", "OK1ABC")
}

func TestCallsignShorterThanPatternDoesNotMatch(t *testing.T) { assertNoMatch(t, "OK1", "OK") }

func TestLiteralMismatch(t *testing.T) { assertNoMatch(t, "OK", "DL") }

// --- '#' digit class ------------------------------------------------------

func TestHashMatchesDigit(t *testing.T) { assertMatches(t, "OK#", "OK1") }

func TestHashRejectsLetter(t *testing.T) { assertNoMatch(t, "OK#", "OKA") }

// --- '%' and '?' any-character --------------------------------------------

func TestPercentMatchesLetter(t *testing.T) { assertMatches(t, "OK%", "OKA") }

func TestPercentMatchesDigit(t *testing.T) { assertMatches(t, "OK%", "OK1") }

func TestQuestionMatchesLetter(t *testing.T) { assertMatches(t, "OK?", "OKA") }

func TestQuestionMatchesDigit(t *testing.T) { assertMatches(t, "OK?", "OK1") }

// --- '[...]' character classes ----------------------------------------------

func TestRangeClassMatchesInside(t *testing.T) { assertMatches(t, "OK[A-C]", "OKB") }

func TestRangeClassRejectsOutside(t *testing.T) { assertNoMatch(t, "OK[A-C]", "OKD") }

func TestRangeClassMatchesBothBounds(t *testing.T) {
	assertMatches(t, "OK[A-C]", "OKA")
	assertMatches(t, "OK[A-C]", "OKC")
}

func TestEnumClassMatches(t *testing.T) { assertMatches(t, "OK[XYZ]", "OKY") }

func TestEnumClassRejectsOutside(t *testing.T) { assertNoMatch(t, "OK[XYZ]", "OKW") }

func TestMixedClassMatchesRangeAndLiteral(t *testing.T) {
	// Real data uses this shape, e.g. B[A-LRSTYZ] in the China entries.
	assertMatches(t, "OK[A-CXZ]", "OKB")
	assertMatches(t, "OK[A-CXZ]", "OKX")
	assertMatches(t, "OK[A-CXZ]", "OKZ")
	assertNoMatch(t, "OK[A-CXZ]", "OKY")
}

func TestReversedRangeMatchesNothingInBetween(t *testing.T) {
	// 'C-A' is an empty range; only the literal endpoints can still match.
	assertNoMatch(t, "OK[C-A]", "OKB")
}

func TestClassCountsAsOneCharacter(t *testing.T) {
	// A whole [..] class consumes exactly one callsign character, so this
	// pattern has effective length 3 and matches a 3-character callsign in
	// exact mode.
	if !matchesMode("OK[A-C]", "OKB", MatchExact) {
		t.Error("[A-C] should count as one character")
	}
}

// --- '=' exact-match entries ------------------------------------------------

func TestEqualsRequiresWholeCallsign(t *testing.T) { assertMatches(t, "=OK1ABC", "OK1ABC") }

func TestEqualsRejectsLongerCallsign(t *testing.T) { assertNoMatch(t, "=OK1ABC", "OK1ABCD") }

func TestEqualsRejectsShorterCallsign(t *testing.T) { assertNoMatch(t, "=OK1ABC", "OK1AB") }

// --- match modes ------------------------------------------------------------

func TestPrefixModeAllowsLongerCallsign(t *testing.T) {
	if !matchesMode("OK", "OK1ABC", MatchPrefix) {
		t.Error("prefix mode should allow a longer callsign")
	}
}

func TestExactModeRejectsLongerCallsign(t *testing.T) {
	if matchesMode("OK", "OK1ABC", MatchExact) {
		t.Error("exact mode should reject a longer callsign")
	}
}

func TestExactModeAcceptsEqualEffectiveLength(t *testing.T) {
	if !matchesMode("OK1", "OK1", MatchExact) {
		t.Error("exact mode should accept equal effective length")
	}
}

func TestExactNoEqualsIgnoresEqualsEntries(t *testing.T) {
	// This is the whole point of the third mode: skip '=' exact entries.
	if !matchesMode("=OK1ABC", "OK1ABC", MatchExact) {
		t.Error("=entry is found in exact mode")
	}
	if matchesMode("=OK1ABC", "OK1ABC", MatchExactNoEquals) {
		t.Error("=entry must be skipped in exact-no-equals mode")
	}
}

func TestExactNoEqualsStillFindsPatterns(t *testing.T) {
	if !matchesMode("OK1", "OK1", MatchExactNoEquals) {
		t.Error("plain patterns are still found")
	}
}

// --- winner selection -------------------------------------------------------

func assertWinner(t *testing.T, table tableAdapter, callsign, want, why string) {
	t.Helper()
	found := table.find(callsign, "*", MatchPrefix)
	if found < 0 {
		t.Fatalf("something should match %s", callsign)
	}
	if got := table.pattern(found); got != want {
		t.Errorf("%s: got %s, want %s", why, got, want)
	}
}

func TestLongerPatternWins(t *testing.T) {
	table := buildTable("OK"+stockDescription, "OK1"+stockDescription)
	assertWinner(t, table, "OK1ABC", "OK1", "the longer pattern must win")
}

func TestExactEntryBeatsPattern(t *testing.T) {
	table := buildTable("OK1"+stockDescription, "=OK1ABC"+stockDescription)
	assertWinner(t, table, "OK1ABC", "=OK1ABC", "the = entry must win outright")
}

func TestLiteralBeatsMetacharacter(t *testing.T) {
	// Same effective length, so specificity decides: a literal is more
	// specific than any metacharacter.
	table := buildTable("OK%X"+stockDescription, "OK1X"+stockDescription)
	assertWinner(t, table, "OK1X", "OK1X", "the literal must win")
}

func TestEarlierInCollationWinsTie(t *testing.T) {
	// '#' and '%' are equally specific -- the specificity walk lumps
	// [ ] # % ? together as "metacharacter".  So neither can displace the
	// other, and the one the scan reaches first wins.  The scan runs in
	// collation order, where '%' (rank 124) precedes '#' (rank 125),
	// regardless of the order in the source file.
	table := buildTable("OK#X"+stockDescription, "OK%X"+stockDescription)
	assertWinner(t, table, "OK1X", "OK%X", "the earlier pattern in collation order must win")
}

// --- reachability of the range scan -----------------------------------------

func TestWildcardInSecondPositionIsReachable(t *testing.T) {
	// Find runs a second range scan over first-char + [ .. first-char + ?
	// precisely so that patterns whose second character is a metacharacter
	// are still found.  This only works because the collation keeps
	// [ ] % # ? adjacent.
	assertMatches(t, "O#1", "O11")
	assertMatches(t, "O[A-C]1", "OB1")
	assertMatches(t, "O%1", "OX1")
}

// --- additions over the Pascal suite ----------------------------------------

func TestSecondScanCanDisplaceAnExactWinner(t *testing.T) {
	// Addition: pins the post-checked scan loop.  The two-character scan
	// finds the '=' entry and ends -- but the metacharacter scan that
	// follows still examines its first in-range candidate, which can
	// displace the exact winner through the specificity tiebreak.  The only
	// way a non-exact candidate outranks an exact one is the phantom length
	// byte: the '=' entry is 37 characters, so its phantom position-0
	// character is '%' (a metacharacter), while the candidate's is
	// chr(38) = '&' (a literal).  A pre-checked loop would never look at the
	// candidate and would return the '=' entry.
	callsign := "OK" + strings.Repeat("A", 34) // 36 characters
	candidate := "O[K]" + strings.Repeat("A", 34)
	table := buildTable(
		"="+callsign+stockDescription, // 37 chars, phantom '%'
		candidate+stockDescription,    // 38 chars, phantom '&'
	)
	assertWinner(t, table, callsign, candidate,
		"the second scan must displace the exact winner of the first through the phantom length byte")
}

func TestSpecificityWalkIsOffByOneAtBothEnds(t *testing.T) {
	// Addition: pins spec/ALGORITHM.md section 4 on IsMoreSpecific directly.
	//
	// Start: index 0 is the shortstring length byte compared as a character,
	// so a 35-character pattern opens with a phantom '#'.
	literal35 := strings.Repeat("A", 35)
	also35 := strings.Repeat("B", 35)
	if IsMoreSpecific(literal35, also35) {
		t.Error("length bytes compare equal (both metacharacter #)")
	}
	// 34 vs 35: chr(34) is '"' (literal), chr(35) is '#' (metacharacter) --
	// the 34-character pattern wins the phantom position outright.
	literal34 := strings.Repeat("A", 34)
	if !IsMoreSpecific(literal34, also35) {
		t.Error("the phantom length byte decides: 34 beats 35")
	}
	if IsMoreSpecific(also35, literal34) {
		t.Error("35 must not beat 34")
	}
	// End: the final character is never examined.
	if IsMoreSpecific("AB1", "AB%") || IsMoreSpecific("AB%", "AB1") {
		t.Error("the last character is never examined")
	}
}

func TestFastPathAgreesWithPatternMatches(t *testing.T) {
	// Addition: Find short-cuts literal and '=' marks (string prefix /
	// equality) instead of running PatternMatches on them.  PatternMatches
	// is the normative matcher; this sweeps every mark of the real expanded
	// table and asserts that the kind-dispatched match agrees with it on a
	// bundle of probes derived from the mark itself.
	table := expandedLoaded(t).table
	checked := 0
	for i := range table.marks {
		m := &table.marks[i]
		base := m.target
		if m.kind == kindWildcard {
			base = fillPattern(m.pattern)
		}
		probes := []string{base, base + "X", "Q" + base}
		if len(base) > 0 {
			probes = append(probes, base[:len(base)-1], base[1:])
		}
		for p := 0; p < len(base); p++ {
			probes = append(probes, base[:p]+"0"+base[p+1:], base[:p]+"Z"+base[p+1:])
		}
		for _, probe := range probes {
			var fast bool
			switch m.kind {
			case kindExact:
				fast = m.target == probe
			case kindLiteral:
				fast = strings.HasPrefix(probe, m.target)
			default:
				fast = PatternMatches(m.pattern, probe)
			}
			if fast != PatternMatches(m.pattern, probe) {
				t.Fatalf("fast path disagrees: pattern %q, callsign %q", m.pattern, probe)
			}
		}
		checked++
	}
	if checked == 0 {
		t.Fatal("no marks checked")
	}
}

// fillPattern produces a callsign the mark should match, wildcards filled
// deterministically.
func fillPattern(pattern string) string {
	var b strings.Builder
	for i := 0; i < len(pattern); i++ {
		switch ch := pattern[i]; ch {
		case '#':
			b.WriteByte('5')
		case '%', '?':
			b.WriteByte('J')
		case '[':
			if i+1 < len(pattern) && pattern[i+1] != ']' {
				b.WriteByte(pattern[i+1])
			} else {
				b.WriteByte('A')
			}
			for i < len(pattern) && pattern[i] != ']' {
				i++
			}
		default:
			b.WriteByte(ch)
		}
	}
	return b.String()
}
