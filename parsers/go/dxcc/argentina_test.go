package dxcc

// Argentina, which is the hardest shape in the whole table.
//
// Argentine regions are encoded in the *fourth character* of the callsign,
// not in a prefix: LU1FAA is Santa Fe, LU1HAA is Cordoba, LU1AAA is Buenos
// Aires.  An operator transmitting from elsewhere appends a single letter,
// and the splitting layer turns LU1AAA/Z into the key LU1ZAA by overwriting
// character 4 -- which is what actually reaches the table.
//
// The stakes are higher than a wrong region name: LU#Z is *Antarctica*, a
// separate DXCC entity.  These tests exercise the table with the keys that
// layer produces; the transformation itself is covered by the splitting
// tests.

import (
	"fmt"
	"strings"
	"testing"
)

func argCountryOf(t *testing.T, callsign string) string {
	table := canonicalLoaded(t)
	found := table.find(callsign, "2020/01/01", MatchPrefix)
	if found < 0 {
		return "<no match>"
	}
	return table.field(found, fldCountry)
}

func argPatternOf(t *testing.T, callsign string) string {
	table := canonicalLoaded(t)
	found := table.find(callsign, "2020/01/01", MatchPrefix)
	if found < 0 {
		return "<no match>"
	}
	return table.pattern(found)
}

func assertCountry(t *testing.T, callsign, want string) {
	t.Helper()
	if got := argCountryOf(t, callsign); got != want {
		t.Errorf("resolving %s: got %q, want %q", callsign, got, want)
	}
}

func assertPattern(t *testing.T, callsign, want string) {
	t.Helper()
	if got := argPatternOf(t, callsign); got != want {
		t.Errorf("pattern matched for %s: got %q, want %q", callsign, got, want)
	}
}

// assertCountryContains matches on a distinctive fragment: the
// CallResolution descriptions for Antarctic bases are long prose.
func assertCountryContains(t *testing.T, callsign, fragment string) {
	t.Helper()
	if got := argCountryOf(t, callsign); !strings.Contains(got, fragment) {
		t.Errorf("resolving %s: expected something containing %q, got %q", callsign, fragment, got)
	}
}

func TestHomeRegionComesFromTheFourthCharacter(t *testing.T) {
	assertCountry(t, "LU1FAA", "Argentina, Santa Fe (SF)")
	assertCountry(t, "LU1HAA", "Argentina, Cordoba (CD)")
	assertCountry(t, "LU1JAA", "Argentina, Entre Rios (ER)")
	assertCountry(t, "LU1MAA", "Argentina, Mendoza (MZ)")
	assertCountry(t, "LU1WAA", "Argentina, Chubut (CH)")
	assertCountry(t, "LU1YAA", "Argentina, Neuquen (NQ)")
}

func TestBuenosAiresCityAndProvinceAreDifferent(t *testing.T) {
	// LU#[A-C] is the federal capital, LU#[D-E] the surrounding province.
	assertCountry(t, "LU1AAA", "Argentina, Buenos Aires (CF)")
	assertCountry(t, "LU1CAA", "Argentina, Buenos Aires (CF)")
	assertCountry(t, "LU1DAA", "Argentina, Buenos Aires Province (BA)")
	assertCountry(t, "LU1EAA", "Argentina, Buenos Aires Province (BA)")
}

func TestRegionLettersSplitByRange(t *testing.T) {
	// LU#G is split in two by the fifth character.
	assertCountry(t, "LU1GAA", "Argentina, Chaco (CC)")
	assertCountry(t, "LU1GOA", "Argentina, Chaco (CC)")
	assertCountry(t, "LU1GPA", "Argentina, Formosa (FO)")
	assertCountry(t, "LU1GZA", "Argentina, Formosa (FO)")
}

func TestSantaCruzAndTierraDelFuegoSplitByRange(t *testing.T) {
	// LU[1-9]X[A-O] versus LU[1-9]X[P-Z].
	assertCountry(t, "LU1XAA", "Argentina, Santa Cruz (SC)")
	assertCountry(t, "LU9XOA", "Argentina, Santa Cruz (SC)")
	assertCountry(t, "LU1XPA", "Argentina, Tierra del Fuego (TF)")
	assertCountry(t, "LU9XZA", "Argentina, Tierra del Fuego (TF)")
}

func TestLWPrefixResolvesLikeLU(t *testing.T) {
	// Every LU pattern has an LW twin on the same line.
	assertCountry(t, "LW1FAA", "Argentina, Santa Fe (SF)")
	assertCountry(t, "LW1AAA", "Argentina, Buenos Aires (CF)")
	assertCountry(t, "LW1XPA", "Argentina, Tierra del Fuego (TF)")
}

// --- the point of the whole suite -------------------------------------------

func TestSlashZKeyResolvesToAntarcticaNotBuenosAires(t *testing.T) {
	assertCountry(t, "LU1AAA", "Argentina, Buenos Aires (CF)")
	// LU1AAA/Z, after the splitter rewrites character 4, is a different
	// DXCC entity entirely.
	assertCountry(t, "LU1ZAA", "Antarctica")
	if argCountryOf(t, "LU1AAA") == argCountryOf(t, "LU1ZAA") {
		t.Error("LU1AAA and LU1AAA/Z must not resolve to the same entity")
	}
}

func TestAntarcticBasesBeatThePlainZRegion(t *testing.T) {
	// Named bases are '=' exact entries in CallResolution.tbl, and an exact
	// entry wins outright over any pattern.
	assertPattern(t, "LU1ZAB", "=LU1ZAB")
	assertCountryContains(t, "LU1ZAB", "Matienzo")
	assertPattern(t, "LU1ZD", "=LU1ZD")
	assertCountryContains(t, "LU1ZD", "San Martin")
	// ...but a Z with nothing special after it falls through to the area
	// pattern, which is plain Antarctica.
	assertPattern(t, "LU1ZAA", "LU#Z")
	assertCountry(t, "LU1ZAA", "Antarctica")
}

func TestExactEntryStopsWinningOnceItsWindowCloses(t *testing.T) {
	// =LU1ZBM ran only during 2004.  Inside that window the exact entry
	// wins; outside it the area pattern LU#ZB takes over -- which is the
	// entire reason lookups carry a date.
	table := canonicalLoaded(t)
	found := table.find("LU1ZBM", "2004/06/15", MatchPrefix)
	if found < 0 {
		t.Fatal("LU1ZBM should resolve in 2004")
	}
	if table.pattern(found) != "=LU1ZBM" {
		t.Errorf("inside its window the exact entry wins, got %s", table.pattern(found))
	}
	if c := table.field(found, fldCountry); !strings.Contains(c, "Marambio") {
		t.Errorf("expected the Marambio base description, got %s", c)
	}
	assertPattern(t, "LU1ZBM", "LU#ZB")
	if strings.Contains(argCountryOf(t, "LU1ZBM"), "Marambio") {
		t.Error("outside the window it must not resolve to Marambio")
	}
}

func TestSlashFormsStoredAsExactEntriesNeedNoSplitting(t *testing.T) {
	assertPattern(t, "LU2ERA/Z", "=LU2ERA/Z")
	assertCountryContains(t, "LU2ERA/Z", "Orcadas")
	assertPattern(t, "LU8DBS/Z", "=LU8DBS/Z")
	assertCountryContains(t, "LU8DBS/Z", "Esperanza")
}

func TestEveryRegionLetterResolvesToArgentinaOrAntarctica(t *testing.T) {
	var wrong []string
	for letter := 'A'; letter <= 'Z'; letter++ {
		key := fmt.Sprintf("LU1%cAA", letter)
		c := argCountryOf(t, key)
		if !strings.Contains(c, "Argent") && !strings.Contains(c, "Antarctica") {
			wrong = append(wrong, key+"="+c)
		}
	}
	if len(wrong) > 0 {
		t.Errorf("region keys landing outside Argentina/Antarctica: %v", wrong)
	}
}

func TestAllRegionKeysAreDistinctWhereExpected(t *testing.T) {
	// The fourth character really is doing the work: the 26 keys must
	// produce a good spread of entities, not one answer.
	seen := make(map[string]bool)
	for letter := 'A'; letter <= 'Z'; letter++ {
		if c := argCountryOf(t, fmt.Sprintf("LU1%cAA", letter)); c != "<no match>" {
			seen[c] = true
		}
	}
	if len(seen) < 18 {
		t.Errorf("expected many distinct entities across the region letters, got %d", len(seen))
	}
}
