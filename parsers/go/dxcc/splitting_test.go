package dxcc

// The callsign-splitting layer: Resolver.
//
// The Pascal originals of these tests were written differentially, against
// a verbatim copy of the original CQRLOG engine, to show that exactly one
// behavioural change was intended -- the Argentine province suffixes -- and
// that nothing else moved.  Where a comment says "the original produced X",
// X was measured from that engine before it was retired.

import (
	"os"
	"testing"
)

// The letters the original leaves out of its suffix-letter set AND that the
// country files do not patch up with an explicit slash pattern.  /W and /X
// are rescued by AreaOK1RR.tbl; F, G, I and K are the four that break.
const missedLetters = "FGIK"

// The key the original produced for LU1AAA/<missed letter>: its generic
// branch set the key to the bare suffix, then probed prefix[1..2]+'/'+suffix
// in prefix mode.  Measured from the legacy engine.
const oldKeyForMissedLetter = "LU/"

func newKey(t *testing.T, callsign string) string {
	return testResolver(t).EffectiveCallsign(callsign, "2020/01/01").Key
}

func countryFor(t *testing.T, callsign string) string {
	found := testResolver(t).Lookup(newKey(t, callsign), "2020/01/01", MatchPrefix)
	if found.Found {
		return found.Entry.Country
	}
	return "<no match>"
}

func adifFor(t *testing.T, callsign string) int {
	found := testResolver(t).Lookup(newKey(t, callsign), "2020/01/01", MatchPrefix)
	if found.Found {
		return found.Adif
	}
	return 0
}

func assertKey(t *testing.T, callsign, want string) {
	t.Helper()
	if got := newKey(t, callsign); got != want {
		t.Errorf("splitting %s: got %q, want %q", callsign, got, want)
	}
}

func assertResolvesTo(t *testing.T, callsign, want string) {
	t.Helper()
	if got := countryFor(t, callsign); got != want {
		t.Errorf("country for %s: got %q, want %q", callsign, got, want)
	}
}

// --- the fix ----------------------------------------------------------------

func TestArgentineRegionSuffixRewritesCharacterFour(t *testing.T) {
	assertKey(t, "LU1AAA/Z", "LU1ZAA")
	assertKey(t, "LU1AAA/M", "LU1MAA")
	assertKey(t, "LU1AAA/H", "LU1HAA")
}

func TestArgentineLettersTheOriginalMissed(t *testing.T) {
	for _, letter := range missedLetters {
		call := "LU1AAA/" + string(letter)
		assertKey(t, call, "LU1"+string(letter)+"AA")
		// The original probed 'LU/<letter>' instead -- measured.  Asserting
		// it is what makes this a test of the fix rather than of the
		// fixture.
		if newKey(t, call) == oldKeyForMissedLetter+string(letter) {
			t.Errorf("the fix must differ from the original key LU/%c", letter)
		}
	}
}

func TestArgentineLettersAlreadyPatchedInTheTable(t *testing.T) {
	// /W and /X are carried by explicit slash patterns in AreaOK1RR.tbl, so
	// the exact-match attempt at the top of the splitter answers them before
	// any rewriting happens.  The fix must not "helpfully" take them over.
	assertKey(t, "LU1AAA/W", "LU1AAA/W")
	assertResolvesTo(t, "LU1AAA/W", "Argentina, Chubut (CH)")
	assertKey(t, "LU1AAA/XA", "LU1AAA/XA")
	assertResolvesTo(t, "LU1AAA/XA", "Argentina, Santa Cruz (SC)")
	assertResolvesTo(t, "LU1AAA/XZ", "Argentina, Tierra del Fuego (TF)")
}

func TestArgentineMobileAndPortableKeepTheirRegion(t *testing.T) {
	// /M and /P are mobile and portable for everyone else, but Mendoza and
	// San Juan for Argentina.  The original special-cased this for LU only.
	assertKey(t, "LU1AAA/M", "LU1MAA")
	assertKey(t, "LU1AAA/P", "LU1PAA")
	assertKey(t, "LW1AAA/M", "LW1MAA")
	assertKey(t, "LW1AAA/P", "LW1PAA")
	// ...and stay mobile/portable for everyone else.
	assertKey(t, "OK1ABC/M", "OK1ABC")
	assertKey(t, "OK1ABC/P", "OK1ABC")
	assertKey(t, "DL1ABC/M", "DL1ABC")
}

func TestCompanionPrefixesBehaveLikeLU(t *testing.T) {
	for _, prefix := range ArgentinePrefixes {
		assertKey(t, prefix+"1AAA/Z", prefix+"1ZAA")
	}
}

func TestArgentineSuffixResolvesToTheRightProvince(t *testing.T) {
	assertResolvesTo(t, "LU1AAA", "Argentina, Buenos Aires (CF)")
	assertResolvesTo(t, "LU1AAA/Z", "Antarctica")
	assertResolvesTo(t, "LU1AAA/F", "Argentina, Santa Fe (SF)")
	assertResolvesTo(t, "LU1AAA/H", "Argentina, Cordoba (CD)")
	assertResolvesTo(t, "LU1AAA/I", "Argentina, Misiones (MN)")
	assertResolvesTo(t, "LU1AAA/K", "Argentina, Tucuman (TM)")
	assertResolvesTo(t, "LU1AAA/M", "Argentina, Mendoza (MZ)")
	assertResolvesTo(t, "LU1AAA/P", "Argentina, San Juan (SJ)")
	// Chubut arrives via the table's own /W pattern rather than a rewrite.
	assertResolvesTo(t, "LU1AAA/W", "Argentina, Chubut (CH)")
}

func TestTheFixChangesTheProvinceNotTheEntity(t *testing.T) {
	// The six forms the fix touches, and what the original resolved each of
	// them to -- measured.  All ADIF 100.
	affected := []string{"LU1AAA/F", "LU1AAA/G", "LU1AAA/I", "LU1AAA/K", "LW1AAA/M", "LW1AAA/P"}
	oldCountry := []string{"Argentina", "Argentina", "Argentina", "Argentina",
		"Argentina, Buenos Aires (CF)", "Argentina, Buenos Aires (CF)"}

	// The original did NOT resolve LU1AAA/F as France: it probed 'LU/F' in
	// prefix mode, 'LU' is itself a mark, and the old answer was plain
	// Argentina.
	assertResolvesTo(t, "LU1AAA/F", "Argentina, Santa Fe (SF)")

	// The same mechanism for a non-Argentine call, where both engines agree:
	// DL1ABC/F resolves through 'DL/F' as Germany, not France.
	assertKey(t, "DL1ABC/F", "DL/F")
	assertResolvesTo(t, "DL1ABC/F", "Federal Republic of Germany")

	// Every Argentine province shares ADIF 100, so the fix moves no DXCC
	// entity.  Confirmed over a 58184-QSO log; see docs/EQUIVALENCE.md.
	for i, call := range affected {
		if adif := adifFor(t, call); adif != 100 {
			t.Errorf("%s should still be ADIF 100, got %d", call, adif)
		}
		if countryFor(t, call) == oldCountry[i] {
			t.Errorf("%s should change province, but still reads %s", call, oldCountry[i])
		}
	}
}

// --- everything else must be unchanged --------------------------------------

func TestNonArgentineSlashFormsAreUnchanged(t *testing.T) {
	// The key the original produced for each, measured before it was
	// retired.  '?' is "maritime or aeronautical mobile, no country".
	cases := []struct{ call, want string }{
		{"OK1ABC/P", "OK1ABC"}, {"OK1ABC/M", "OK1ABC"}, {"OK1ABC/QRP", "OK1ABC"},
		{"OK1ABC/1", "OK1ABC"}, {"OK1ABC/OK2", "OK1ABC"}, {"DL1ABC/LH", "DL1ABC"},
		{"DL1ABC/F", "DL/F"}, {"DL1ABC/A", "DL/A"}, {"KL7AA/1", "W1"}, {"W1AW/4", "W4"},
		{"SP2AD/1", "SP1AD"}, {"ZL1AMO/C", "ZL/C"}, {"RA1AAA/2/M", "RA2AAA"},
		{"VP2E/G4XYZ", "VP2E"}, {"G4XYZ/VP2E", "VP2E"}, {"F/OK1ABC", "F"},
		{"OK1ABC/MM", "?"}, {"OK1ABC/AM", "?"},
	}
	for _, c := range cases {
		assertKey(t, c.call, c.want)
	}
}

// --- ported behaviour worth stating outright --------------------------------

func TestMaritimeAndAeronauticalMobileHaveNoCountry(t *testing.T) {
	for _, call := range []string{"OK1ABC/MM", "OK1ABC/AM", "OK1ABC/MM1", "OK1ABC/1/MM"} {
		assertKey(t, call, "?")
	}
}

func TestIgnoredSuffixesFallBackToTheOperatorCall(t *testing.T) {
	// /LH is a lighthouse, not the LH prefix.
	assertKey(t, "DL1ABC/LH", "DL1ABC")
	assertKey(t, "OK1ABC/QRP", "OK1ABC")
	assertKey(t, "OK1ABC/QRPP", "OK1ABC")
	// A long all-letter suffix is free text.
	assertKey(t, "OK1ABC/PORTABLE", "OK1ABC")
}

func TestDigitSuffixRenumbersTheCallArea(t *testing.T) {
	// SP2AD/1 -> SP1AD: the digit replaces character 3.
	assertKey(t, "SP2AD/1", "SP1AD")
	// A multi-digit suffix is a serial, not an area.
	assertKey(t, "OK1ABC/12", "OK1ABC")
}

func TestUSCallsMoveToTheWDistrict(t *testing.T) {
	assertKey(t, "KL7AA/1", "W1")
	assertKey(t, "W1AW/4", "W4")
}

func TestVerbatimSlashEntriesNeedNoSplitting(t *testing.T) {
	// Listed with the slash in CallResolution.tbl, so the first exact-match
	// attempt wins and nothing is rewritten.
	result := testResolver(t).EffectiveCallsign("LU2ERA/Z", "2020/01/01")
	if result.Key != "LU2ERA/Z" {
		t.Errorf("key = %q, want LU2ERA/Z", result.Key)
	}
	if !result.AlreadyResolved {
		t.Error("an exact hit should report the answer as already resolved")
	}
}

func TestShortCallsignsDoNotCorruptMemory(t *testing.T) {
	// The original wrote characters 3 and 4 of the prefix without checking
	// the length.  These must simply return something, not panic.
	for _, short := range []string{"LU/Z", "LU1/Z", "L/Z", "/Z", "LU/", "A/1", "LU/1", "X/", "//"} {
		func() {
			defer func() {
				if r := recover(); r != nil {
					t.Errorf("splitting %q panicked: %v", short, r)
				}
			}()
			newKey(t, short)
		}()
	}
}

// --- the ambiguous-prefix warning ------------------------------------------

func checkAmbiguous(t *testing.T, rules *SuffixRules, calls []string, expected bool) {
	t.Helper()
	for _, call := range calls {
		if got := rules.IsAmbiguous(call); got != expected {
			t.Errorf("IsAmbiguous(%q) = %v, want %v", call, got, expected)
		}
	}
}

func TestAmbiguousWithoutSlashMatchesFromTheStart(t *testing.T) {
	rules := LoadSuffixRules(os.DirFS(dxccDataDir(t)))
	checkAmbiguous(t, rules, []string{"3D2", "3D2AG", "R1ABC", "J42004P"}, true)
	checkAmbiguous(t, rules, []string{"", "3D", "3d2ag", "OK1AA", "LU1ABC", "LU1ZA"}, false)
}

func TestAmbiguousWithSlashProbesTwoCharactersAndTheSuffixInitial(t *testing.T) {
	rules := LoadSuffixRules(os.DirFS(dxccDataDir(t)))
	checkAmbiguous(t, rules, []string{"LU1ABC/Z", "LU1ABC/ZA", "LU/Z"}, true)
	// 3D2/OK1AA probes 3D/O and 3D2AG/P probes 3D/P, so neither is flagged
	// even though 3D2 is listed.  That is what CQRLOG does.
	checkAmbiguous(t, rules, []string{
		"LU1ABC/P", "LU1ABC/P/Z", "LU1ABC/", "L/Z", "/Z", "3D2/OK1AA", "3D2AG/P",
		"OK1AA/Z",
	}, false)
}

func TestBlankAmbiguousLineMatchesNothing(t *testing.T) {
	checkAmbiguous(t, NewSuffixRules("", "\n"), []string{"", "OK1AA", "LU1ABC/Z"}, false)
}
