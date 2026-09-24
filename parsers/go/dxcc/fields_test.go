package dxcc

// Pins down what the twelve field indices mean, by checking the engine
// against an independent parser (support_test.go, referenceEntries) over
// every entry in the real tables.

import (
	"fmt"
	"strings"
	"testing"
)

const sampleLine = "ZK1|Sample Land|OC|-11|21.20S|159.80W|62|32|191|R|1990/01/01-1999/12/31=234"

// fieldOf reads one field of a one-line table.
func fieldOf(t *testing.T, marks, line string, fieldNo int) string {
	t.Helper()
	table := buildTable(line)
	found := table.find(marks, "*", MatchPrefix)
	if found < 0 {
		t.Fatalf("fixture line should resolve: %s", line)
	}
	return table.field(found, fieldNo)
}

func assertField(t *testing.T, marks, line string, fieldNo int, want string) {
	t.Helper()
	if got := fieldOf(t, marks, line, fieldNo); got != want {
		t.Errorf("field %d of %s: got %q, want %q", fieldNo, marks, got, want)
	}
}

func compareWholeTable(t *testing.T, name, tableText string) {
	expected := referenceEntries(tableText)
	actual := engineEntries(newTable(tableText))

	if len(expected) == 0 {
		t.Fatal("the table should not be empty")
	}
	var diff []string
	for i, want := range expected {
		if len(diff) >= 10 {
			break
		}
		if i >= len(actual) {
			diff = append(diff, "missing: "+want)
		} else if want != actual[i] {
			diff = append(diff, "expected: "+want, "actual:   "+actual[i])
		}
	}
	if len(expected) != len(actual) || len(diff) > 0 {
		t.Errorf("%s: reference parser and engine disagree (%d vs %d entries)\n%s",
			name, len(expected), len(actual), strings.Join(diff, "\n"))
	}
}

func TestPlainTableMatchesReferenceParser(t *testing.T) {
	compareWholeTable(t, "country.tab (plain)", plainTable(t))
}

func TestExpandedTableMatchesReferenceParser(t *testing.T) {
	compareWholeTable(t, "country.tab (expanded)", expandedTable(t))
}

func TestDeletedTableMatchesReferenceParser(t *testing.T) {
	compareWholeTable(t, "country_del.tab", deletedTable(t))
}

// --- what each index actually holds -----------------------------------------

func TestCountryIsFieldZero(t *testing.T) {
	assertField(t, "ZK1", sampleLine, fldCountry, "Sample Land")
}

func TestContinentIsFieldOne(t *testing.T) { assertField(t, "ZK1", sampleLine, fldContinent, "OC") }

func TestUTCOffsetIsFieldTwo(t *testing.T) { assertField(t, "ZK1", sampleLine, fldUTCOffset, "-11") }

func TestCoordinatesAreFieldsThreeAndFour(t *testing.T) {
	assertField(t, "ZK1", sampleLine, fldLatitude, "21.20S")
	assertField(t, "ZK1", sampleLine, fldLongitude, "159.80W")
}

func TestITUIsFieldFiveAndWAZIsFieldSix(t *testing.T) {
	assertField(t, "ZK1", sampleLine, fldITU, "62")
	assertField(t, "ZK1", sampleLine, fldWAZ, "32")
}

func TestAdifIsFieldEleven(t *testing.T) {
	// This is the one CQRLOG reads.
	assertField(t, "ZK1", sampleLine, fldAdif, "234")
}

func TestAdifColumnIsFieldSevenAndFlagIsFieldEight(t *testing.T) {
	assertField(t, "ZK1", sampleLine, fldAdifCol, "191")
	assertField(t, "ZK1", sampleLine, fldFlag, "R")
}

// --- the '=' synthesis ------------------------------------------------------

func TestAdifIsSynthesisedWhenNoEqualsPresent(t *testing.T) {
	// 340 real lines have no '=' at all.  The engine appends one built from
	// the adif column, so field 11 is never empty.
	line := "ZK2|No Equals Land|OC|-11|21.20S|159.80W|62|32|191||"
	assertField(t, "ZK2", line, fldAdif, "191")
	// The window is empty, so the defaults apply.
	assertField(t, "ZK2", line, fldValidFrom, DefaultValidFrom)
	assertField(t, "ZK2", line, fldValidTo, DefaultValidTo)
}

func TestExplicitAdifOverridesTheColumn(t *testing.T) {
	// Column 9 says 191, the '=' says 234; field 11 follows the '='.
	assertField(t, "ZK1", sampleLine, fldAdif, "234")
	assertField(t, "ZK1", sampleLine, fldAdifCol, "191")
}

func TestOutOfRangeIndexIsReported(t *testing.T) {
	table := buildTable(sampleLine)
	if got := table.field(table.count()+10, fldCountry); got != outOfRangeMarker {
		t.Errorf("reading past the last entry yields the marker, got %s", fmt.Sprint(got))
	}
}
