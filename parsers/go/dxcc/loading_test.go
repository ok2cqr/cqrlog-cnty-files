package dxcc

// How the table file is turned into entries: mark splitting, trimming,
// truncation, and the difference between the two country.tab variants
// CQRLOG builds.

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func patternFor(table tableAdapter, callsign string) string {
	found := table.find(callsign, "2020/01/01", MatchPrefix)
	if found < 0 {
		return "<none>"
	}
	return table.pattern(found)
}

func TestSeveralMarksOnOneLineBecomeSeveralEntries(t *testing.T) {
	table := buildTable("AA AB AC" + stockDescription)
	// three marks, plus the sentinel buildTable appends
	if table.count() != 4 {
		t.Errorf("count = %d, want 4", table.count())
	}
	for _, m := range []string{"AA", "AB", "AC"} {
		if table.find(m, "*", MatchPrefix) < 0 {
			t.Errorf("%s should resolve", m)
		}
	}
}

func TestMarksOnOneLineShareTheDescription(t *testing.T) {
	table := buildTable("AA AB|Shared Land|EU|-1|50.00N|14.00E|28|15||R|=100")
	a := table.find("AA", "*", MatchPrefix)
	b := table.find("AB", "*", MatchPrefix)
	if a < 0 || b < 0 {
		t.Fatal("both marks should resolve")
	}
	if table.field(a, fldCountry) != "Shared Land" || table.field(b, fldCountry) != "Shared Land" {
		t.Error("both marks should carry the shared country")
	}
	if table.field(a, fldAdif) != table.field(b, fldAdif) {
		t.Error("both marks should carry the same ADIF")
	}
}

func TestLeadingAndTrailingSpacesAreTrimmed(t *testing.T) {
	table := buildTable("  AA  " + stockDescription)
	found := table.find("AA", "*", MatchPrefix)
	if found < 0 {
		t.Fatal("the trimmed mark should resolve")
	}
	if table.pattern(found) != "AA" {
		t.Errorf("pattern = %q, want AA", table.pattern(found))
	}
}

func TestRunsOfSpacesDoNotCreateEmptyEntries(t *testing.T) {
	table := buildTable("AA   AB" + stockDescription)
	if table.count() != 3 {
		t.Errorf("count = %d, want 3 (two marks plus the sentinel)", table.count())
	}
}

func TestOverlongMarkIsTruncated(t *testing.T) {
	// The current CallResolution.tbl really does contain a 42-character
	// token, so this path is live.
	longMark := strings.Repeat("Q", MaxMarkLength+5)
	truncated := strings.Repeat("Q", MaxMarkLength)
	table := buildTable(longMark + stockDescription)
	found := table.find(truncated, "*", MatchPrefix)
	if found < 0 {
		t.Fatal("the truncated mark should resolve")
	}
	if len(table.pattern(found)) != MaxMarkLength {
		t.Errorf("the stored mark is cut to the limit, got %d", len(table.pattern(found)))
	}
}

func TestMissingFileYieldsAnEmptyTable(t *testing.T) {
	// LoadTableFile reports the problem and returns an empty table rather
	// than nil, so callers see an empty table.
	table := newTableFromFile(filepath.Join("testdata", "definitely-not-here.tab"))
	if table.count() != 0 {
		t.Errorf("count = %d, want 0", table.count())
	}
	if table.find("OK1ABC", "*", MatchPrefix) != -1 {
		t.Error("an empty table finds nothing")
	}
}

func TestEmptyFileYieldsAnEmptyTable(t *testing.T) {
	name := filepath.Join(t.TempDir(), "empty.tab")
	if err := os.WriteFile(name, nil, 0o644); err != nil {
		t.Fatal(err)
	}
	if table := newTableFromFile(name); table.count() != 0 {
		t.Errorf("count = %d, want 0", table.count())
	}
}

func TestLineWithoutDescriptionIsIgnored(t *testing.T) {
	// No '|' means nothing to describe, so the marks are dropped.
	table := buildTable("JUNKLINE", "AA"+stockDescription)
	if table.count() != 2 {
		t.Errorf("count = %d, want 2 (only the real mark and the sentinel survive)", table.count())
	}
	if table.find("JUNKLINE", "*", MatchExact) != -1 {
		t.Error("JUNKLINE must not resolve")
	}
}

func TestCarriageReturnsAreStripped(t *testing.T) {
	// CountryDel.tab ships with CRLF endings; the loader drops every byte
	// below 32, so the CR never reaches a field.
	name := filepath.Join(t.TempDir(), "crlf.tab")
	content := "AA" + stockDescription + "\r\n" + sentinelMark + stockDescription + "\r\n"
	if err := os.WriteFile(name, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	table := newTableFromFile(name)
	found := table.find("AA", "*", MatchPrefix)
	if found < 0 {
		t.Fatal("the mark should resolve")
	}
	if got := table.field(found, fldAdif); got != "100" {
		t.Errorf("ADIF = %q, want 100", got)
	}
}

// --- the two country.tab variants -------------------------------------------

func TestPlainAndExpandedDifferOnGuestOperatorCalls(t *testing.T) {
	// Every '%'-leading line in the data is a guest-operator pattern of the
	// shape %%%%/B[A-LRSTYZ]0[A-F]%.  In the plain table those sort under
	// '%', above every alphanumeric, so no scan keyed on the callsign's
	// first character can reach them.  The expanded variant duplicates them
	// under 'A'..'Z'.  Same callsign, two different answers.
	callsign := "OK1A/BA0AX"
	plain := patternFor(plainLoaded(t), callsign)
	expanded := patternFor(expandedLoaded(t), callsign)
	if plain == expanded {
		t.Errorf("the two variants should resolve %s differently, but both gave %s", callsign, plain)
	}
}

func TestExpandedTableResolvesLeadingPercentPattern(t *testing.T) {
	expanded := expandedLoaded(t)
	found := expanded.find("OK1A/BA0AX", "2020/01/01", MatchPrefix)
	if found < 0 {
		t.Fatal("the expanded copy should be reachable")
	}
	want := "China, Xin Jiang (Urumqi City), Guest Operators"
	if got := expanded.field(found, fldCountry); got != want {
		t.Errorf("country = %q, want %q", got, want)
	}
}
