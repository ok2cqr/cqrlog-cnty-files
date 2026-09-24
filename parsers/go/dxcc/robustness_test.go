package dxcc

// Sweeps the real tables with every plausible callsign shape and asserts
// that nothing panics.
//
// The legacy engine's binary search could leave its index one past the last
// entry and die on the next dereference; whether that happened depended on
// whether the table contained a mark sorting above the probe key -- a
// property of the data, not of the code.  These tests pin down that a
// future country-file update or collation change cannot break it quietly.

import (
	"fmt"
	"strings"
	"testing"
)

const sweepAlphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

// findSafely reports a panic as an error instead of taking the test binary
// down.
func findSafely(table tableAdapter, callsign string, mode MatchMode) (err error) {
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("%q (%v): %v", callsign, mode, r)
		}
	}()
	table.find(callsign, "2020/01/01", mode)
	return nil
}

func sweepPrefixes(t *testing.T, table tableAdapter, length int) {
	t.Helper()
	for _, first := range sweepAlphabet {
		for _, second := range sweepAlphabet {
			prefix := string(first)
			if length == 2 {
				prefix += string(second)
			}
			for _, mode := range []MatchMode{MatchPrefix, MatchExact, MatchExactNoEquals} {
				if err := findSafely(table, prefix+"9ZZ", mode); err != nil {
					t.Fatalf("prefix panicked: %v", err)
				}
			}
			if length == 1 {
				break
			}
		}
	}
}

func TestPlainTableSurvivesOneCharPrefixes(t *testing.T) { sweepPrefixes(t, plainLoaded(t), 1) }

func TestPlainTableSurvivesTwoCharPrefixes(t *testing.T) { sweepPrefixes(t, plainLoaded(t), 2) }

func TestExpandedTableSurvivesTwoCharPrefixes(t *testing.T) { sweepPrefixes(t, expandedLoaded(t), 2) }

func TestDeletedTableSurvivesTwoCharPrefixes(t *testing.T) {
	// Only 63 entries, so this is the table most exposed to the overrun.
	sweepPrefixes(t, deletedLoaded(t), 2)
}

func TestEmptyCallsignDoesNotCrash(t *testing.T) {
	if got := plainLoaded(t).find("", "2020/01/01", MatchPrefix); got != -1 {
		t.Errorf("an empty callsign resolves to nothing, got %d", got)
	}
}

func mustNotPanic(t *testing.T, table tableAdapter, callsigns ...string) {
	t.Helper()
	for _, c := range callsigns {
		if err := findSafely(table, c, MatchPrefix); err != nil {
			t.Error(err)
		}
	}
}

func TestOverlongCallsignDoesNotCrash(t *testing.T) {
	// Longer than the 40-character mark limit; the legacy engine truncated
	// silently when the value was assigned to its string[40] parameter,
	// which is what the adapter reproduces.
	mustNotPanic(t, plainLoaded(t), strings.Repeat("O", 60), "OK1ABC"+strings.Repeat("X", 50))
	// And Table.Find itself, which does not truncate.
	if err := findSafely(tableAdapter{plainLoaded(t).table}, strings.Repeat("O", 300), MatchPrefix); err != nil {
		t.Error(err)
	}
}

func TestLowercaseCallsignDoesNotCrash(t *testing.T) {
	// Lowercase sorts above every uppercase mark, so this is the shape most
	// likely to run the search index off the end.
	mustNotPanic(t, plainLoaded(t), "ok1abc", "zz9zz")
}

func TestPunctuationCallsignDoesNotCrash(t *testing.T) {
	mustNotPanic(t, plainLoaded(t), "/", "OK1/", "-", "?")
}
