package dxcc

// Phase 0: proves the shipped data is present, that source.go assembles it
// and that the engine loads the result.  If this fails, nothing else in the
// suite is meaningful.

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestDxccDataIsPresent(t *testing.T) {
	dir := dxccDataDir(t)
	names := append(CountryFileNames[:], DeletedFileName, ExceptionsFileName, AmbiguousFileName)
	for _, name := range names {
		if _, err := os.Stat(filepath.Join(dir, name)); err != nil {
			t.Errorf("data/dxcc is incomplete: %v", err)
		}
	}
}

func TestMiniTableLoads(t *testing.T) {
	// 30 lines, but several carry more than one mark.
	if n := newTable(miniTable(t)).count(); n <= 30 {
		t.Errorf("mini.tab should yield more than 30 marks, got %d", n)
	}
}

func TestPlainTableLoads(t *testing.T) {
	// Pinned so that a data refresh which silently loses half the file is
	// caught here, rather than as a puzzling resolution change elsewhere.
	//
	// 21560 -> 21564 when the two OK1/OK2 lines from
	// docs/proposals/ctyfiles-ok-license-gap-1993-2005.md were applied to
	// AreaOK1RR.tbl.
	//
	// 21564 -> 21566 when the India VU2[1-9]%% / VU3[1-9]%% lines from
	// docs/proposals/ctyfiles-india-vu22-vu33-2025.md were applied: two new
	// lines of one mark each (VU2 VU3 was split in two, marks unchanged).
	//
	// 21566 -> 23707 when the 2141 exact-call CQ/ITU zone corrections from
	// docs/proposals/ctyfiles-zones-ad1c-2026.md were appended to
	// CallResolution.tbl, one mark each.
	//
	// 23707 -> 23925 with docs/proposals/ctyfiles-ad1c-review-2026.md: 11
	// prefix marks in AreaOK1RR.tbl, 6 held-back zone calls and 201 entity
	// corrections in CallResolution.tbl.
	//
	// 23925 -> 24008 with the second AD1C pass (same proposal): 14 UK
	// Intermediate/Foundation prefix marks in AreaOK1RR.tbl, 9 FCC-checked US
	// calls and 60 dated special/DXpedition/UK calls in CallResolution.tbl.
	//
	// 24008 -> 24012 with docs/proposals/ctyfiles-prefix-schemes-2026.md: DN9
	// class N, 9W3 class C, 5Z1/5Z2 in AreaOK1RR.tbl.
	//
	// 24012 -> 24053 with docs/proposals/ctyfiles-ad1c-cty3640.md: 25 zone,
	// 4 US-entity and 12 dated calls in CallResolution.tbl from AD1C CTY-3640.
	//
	// 24053 -> 24100 with docs/proposals/ctyfiles-ad1c-cty3641.md: 47 dated
	// W1AW/<area><state> calls in CallResolution.tbl.
	// Any other movement wants explaining before this number is edited.
	if n := plainLoaded(t).count(); n != 24100 {
		t.Errorf("mark count of the plain country.tab = %d, want 24100", n)
	}
}

func TestExpandedTableIsLarger(t *testing.T) {
	if expandedLoaded(t).count() <= plainLoaded(t).count() {
		t.Errorf("the %%-expanded table must hold more marks")
	}
}

func TestDeletedTableLoads(t *testing.T) {
	if n := deletedLoaded(t).count(); n <= 0 {
		t.Errorf("country_del.tab should hold marks, got %d", n)
	}
}

func TestMissingFileDoesNotCrash(t *testing.T) {
	table, err := LoadTableFile(filepath.Join("testdata", "no-such-file.tab"), nil)
	if err == nil {
		t.Error("a missing file should be reported")
	}
	if table == nil || table.Count() != 0 || table.Loaded() {
		t.Error("a table that failed to load reports no marks and is not loaded")
	}
}

func TestMergeOrderIsCountryCallResolutionArea(t *testing.T) {
	// The concatenation order is load-bearing: the sort is stable and Find
	// keeps the first of two equally good candidates.  Assert the order
	// rather than trusting the constant.
	want := [...]string{"Country.tab", "CallResolution.tbl", "AreaOK1RR.tbl"}
	if CountryFileNames != want {
		t.Errorf("merge order = %v, want %v", CountryFileNames, want)
	}
}

func TestDistinctDescriptionCountIsPinned(t *testing.T) {
	// Addition over the Pascal 125: pins the no-capacity-ceiling claim of
	// spec/ALGORITHM.md section 8 -- the legacy engine capped descriptions
	// at 10000 and the current files already need 9056.  Moves on a data
	// refresh, like the mark count above; 9056 -> 9059 with the India local
	// patch (two lines replaced by four); 9059 -> 9185 with the AD1C zone
	// corrections; 9185 -> 9220 with the AD1C review;
	// 9220 -> 9280 with its second pass; 9280 -> 9284 with the prefix-scheme
	// review; 9284 -> 9318 with AD1C CTY-3640;
	// 9318 -> 9365 with CTY-3641.
	seen := make(map[string]bool)
	for _, line := range referenceEntries(plainTable(t)) {
		seen[line[strings.IndexByte(line, '\t')+1:]] = true
	}
	if len(seen) != 9365 {
		t.Errorf("distinct descriptions in the plain country.tab = %d, want 9365", len(seen))
	}
}
