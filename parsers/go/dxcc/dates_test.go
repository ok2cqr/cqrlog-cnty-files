package dxcc

// Characterisation of prefix validity over time.
//
// Dates are compared as plain strings in 'YYYY/MM/DD' form, which works only
// because that format sorts chronologically.  Two sentinel values
// short-circuit the comparison entirely: '*' always matches, '!' never does.

import "testing"

// tableWithWindow is a table with one entry whose validity window is given
// literally, e.g. "1990/01/01-1999/12/31".  Pass "" for no dates at all.
func tableWithWindow(window string) tableAdapter {
	return buildTable("OK1|Test Land|EU|-1|50.00N|14.00E|28|15||R|" + window + "=100")
}

func resolvesOn(window, date string) bool {
	return tableWithWindow(window).find("OK1", date, MatchPrefix) >= 0
}

func assertResolves(t *testing.T, window, date string, want bool) {
	t.Helper()
	if got := resolvesOn(window, date); got != want {
		t.Errorf("window %q on %s: got %v, want %v", window, date, got, want)
	}
}

// --- the two sentinel dates -------------------------------------------------

func TestStarAlwaysMatches(t *testing.T) { assertResolves(t, "1990/01/01-1999/12/31", "*", true) }

func TestBangNeverMatches(t *testing.T) { assertResolves(t, "1990/01/01-1999/12/31", "!", false) }

func TestStarMatchesEvenOutsideWindow(t *testing.T) {
	// '*' short-circuits before the window is looked at.
	assertResolves(t, "1990/01/01-1990/01/02", "*", true)
}

func TestBangRejectsEvenInsideWindow(t *testing.T) {
	assertResolves(t, "1945/01/01-2050/01/01", "!", false)
}

// --- ordinary windows -------------------------------------------------------

func TestInsideWindowMatches(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/31", "1995/06/15", true)
}

func TestBeforeWindowDoesNotMatch(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/31", "1980/06/15", false)
}

func TestAfterWindowDoesNotMatch(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/31", "2005/06/15", false)
}

func TestWindowStartIsInclusive(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/31", "1990/01/01", true)
}

func TestWindowEndIsInclusive(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/31", "1999/12/31", true)
}

func TestDayBeforeStartDoesNotMatch(t *testing.T) {
	assertResolves(t, "1990/01/02-1999/12/31", "1990/01/01", false)
}

func TestDayAfterEndDoesNotMatch(t *testing.T) {
	assertResolves(t, "1990/01/01-1999/12/30", "1999/12/31", false)
}

// --- absent dates -----------------------------------------------------------

func TestMissingDatesUseDefaults(t *testing.T) {
	// An entry with an empty window is valid across the whole default range.
	assertResolves(t, "", "1945/01/01", true)
	assertResolves(t, "", "2020/06/15", true)
	assertResolves(t, "", "2050/01/01", true)
}

func TestMissingDatesRejectBeforeDefaultStart(t *testing.T) {
	// The default window starts at 1945/01/01.
	assertResolves(t, "", "1944/12/31", false)
}

func TestMissingDatesRejectAfterDefaultEnd(t *testing.T) {
	// The default window ends at 2050/01/01.
	assertResolves(t, "", "2050/01/02", false)
}

// --- half-open windows ------------------------------------------------------

func TestOpenEndedStartUsesDefaultEnd(t *testing.T) {
	// 'from' only, no '-': everything after the given date, up to the
	// default end.  Real data uses this shape.
	assertResolves(t, "2000/06/15", "2000/06/14", false)
	assertResolves(t, "2000/06/15", "2000/06/15", true)
	assertResolves(t, "2000/06/15", "2049/12/31", true)
	assertResolves(t, "2000/06/15", "2050/01/02", false)
}

func TestOpenEndedEndUsesDefaultStart(t *testing.T) {
	// '-to': everything from the default start up to the given date.  This
	// is the shape CountryDel.tab uses for deleted entities.
	assertResolves(t, "-1975/07/01", "1960/01/01", true)
	assertResolves(t, "-1975/07/01", "1975/07/01", true)
	assertResolves(t, "-1975/07/01", "1975/07/02", false)
}

// --- string comparison artefacts --------------------------------------------

func TestYearOnlySortsBelowFullDate(t *testing.T) {
	// Comparison is lexicographic, so a bare year is smaller than any date
	// in that same year: '2006' < '2006/01/01' because the shorter string
	// runs out first.  Entries in the wild rely on this.
	assertResolves(t, "2006-2006/12/31", "2006/01/01", true)  // bare year as start: the very start of it
	assertResolves(t, "2000/01/01-2006", "2006/01/01", false) // bare year as END excludes the whole year
}

// --- consistency ------------------------------------------------------------

func TestIsValidOnAgreesWithFind(t *testing.T) {
	table := tableWithWindow("1990/01/01-1999/12/31")
	found := table.find("OK1", "*", MatchPrefix)
	if found < 0 {
		t.Fatal("the entry should exist")
	}
	for date, want := range map[string]bool{
		"1995/06/15": true, "1980/06/15": false, "2005/06/15": false, "*": true, "!": false,
	} {
		if got := table.isValidOn(found, date); got != want {
			t.Errorf("isValidOn(%s) = %v, want %v", date, got, want)
		}
	}
}
