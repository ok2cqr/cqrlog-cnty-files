package dxcc

// Test support: the adapter the characterisation tests are written against,
// the fixtures, the shared loaded tables, and a second, independent parser
// of the file format.
//
// The Pascal suite drives its engine through IDxccTable, and the Python one
// through tests/support/adapter.py; tableAdapter is the Go half of the same
// seam.  The field accessor is by NUMBER, not name, for exactly that reason:
// newTable is the one place a further implementation would be plugged in.

import (
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"testing"
)

// Field numbers accepted by tableAdapter.field -- the legacy c_pop_*
// constants.
const (
	fldCountry   = 0
	fldContinent = 1
	fldUTCOffset = 2
	fldLatitude  = 3
	fldLongitude = 4
	fldITU       = 5
	fldWAZ       = 6
	fldAdifCol   = 7 // ADIF from the 9th column of the source line
	fldFlag      = 8 // 'R', 'D' or empty
	fldValidFrom = 9
	fldValidTo   = 10
	fldAdif      = 11 // ADIF after '=' -- this is the one CQRLOG reads
)

// Returned by the legacy engine for an out-of-range index.
const outOfRangeMarker = "XXXXXXXX"

// A complete, valid description line -- everything after the marks.
const stockDescription = "|Test Land|EU|-1|50.00N|14.00E|28|15||R|=100"

// Every table built by buildTable gets this extra entry appended.  The
// legacy binary search could run one past the last entry when the probe key
// sorted above everything; '~' outranks every alphanumeric, so this
// sentinel reproduces the protection the real tables get from their
// '%'-leading marks.  Table does not need the crutch -- the robustness tests
// assert that -- but fixtures keep it so their contents stay exactly what
// the characterisation tests were written against.
const sentinelMark = "~~~~"

type tableAdapter struct {
	table *Table
}

func (a tableAdapter) count() int { return a.table.Count() }

// find truncates the callsign to the mark limit, as the legacy entry point
// (a string[40] by reference) did -- and only here: Table.Find does not.
func (a tableAdapter) find(callsign, date string, mode MatchMode) int {
	if len(callsign) > MaxMarkLength {
		callsign = callsign[:MaxMarkLength]
	}
	return a.table.Find(callsign, date, mode)
}

func (a tableAdapter) pattern(index int) string { return a.table.Pattern(index) }

func (a tableAdapter) field(index, fieldNo int) string {
	if index < 0 || index >= a.table.Count() {
		return outOfRangeMarker
	}
	e := a.table.Entry(index)
	switch fieldNo {
	case fldCountry:
		return e.Country
	case fldContinent:
		return e.Continent
	case fldUTCOffset:
		return e.UTCOffset
	case fldLatitude:
		return e.Latitude
	case fldLongitude:
		return e.Longitude
	case fldITU:
		return e.ITU
	case fldWAZ:
		return e.WAZ
	case fldAdifCol:
		return e.AdifColumn
	case fldFlag:
		return e.Flag
	case fldValidFrom:
		return e.ValidFrom
	case fldValidTo:
		return e.ValidTo
	case fldAdif:
		return e.Adif
	}
	return outOfRangeMarker
}

func (a tableAdapter) isValidOn(index int, date string) bool { return a.table.IsValidOn(index, date) }

// newTable is the seam.  text is the table content, not a filename.
func newTable(text string) tableAdapter { return tableAdapter{ParseTable(text, nil)} }

func newTableFromFile(name string) tableAdapter {
	t, _ := LoadTableFile(name, nil)
	return tableAdapter{t}
}

// buildTable builds a throwaway table from literal lines, with the sentinel
// appended.
func buildTable(lines ...string) tableAdapter {
	var b strings.Builder
	for _, line := range append(lines, sentinelMark+stockDescription) {
		b.WriteString(line)
		b.WriteByte('\n')
	}
	return newTable(b.String())
}

func singlePattern(marks string) tableAdapter { return buildTable(marks + stockDescription) }

func matchesMode(marks, callsign string, mode MatchMode) bool {
	return singlePattern(marks).find(callsign, "*", mode) >= 0
}

func matches(marks, callsign string) bool { return matchesMode(marks, callsign, MatchPrefix) }

func assertMatches(t *testing.T, marks, callsign string) {
	t.Helper()
	if !matches(marks, callsign) {
		t.Errorf("pattern %s should match %s", marks, callsign)
	}
}

func assertNoMatch(t *testing.T, marks, callsign string) {
	t.Helper()
	if matches(marks, callsign) {
		t.Errorf("pattern %s should not match %s", marks, callsign)
	}
}

// --- locating and building the real data --------------------------------

// findUpwards walks up from the test's working directory (the package
// directory under `go test`) looking for marker.
func findUpwards(marker string) string {
	dir, err := os.Getwd()
	if err != nil {
		return ""
	}
	for i := 0; i < 6; i++ {
		if _, err := os.Stat(filepath.Join(dir, marker)); err == nil {
			return dir
		}
		dir = filepath.Dir(dir)
	}
	return ""
}

type memo struct {
	once sync.Once
	val  interface{}
}

func (m *memo) get(build func() interface{}) interface{} {
	m.once.Do(func() { m.val = build() })
	return m.val
}

var (
	memoDataDir, memoPlain, memoExpanded, memoDeleted      memo
	memoPlainLoaded, memoExpandedLoaded, memoDeletedLoaded memo
	memoResolver                                           memo
)

func dxccDataDir(t testing.TB) string {
	dir := memoDataDir.get(func() interface{} {
		base := findUpwards(filepath.Join("data", "dxcc", "Country.tab"))
		if base == "" {
			return ""
		}
		return filepath.Join(base, "data", "dxcc")
	}).(string)
	if dir == "" {
		t.Fatal("cannot locate data/dxcc (Country.tab)")
	}
	return dir
}

func mustText(t testing.TB, m *memo, build func(dir string) (string, error)) string {
	dir := dxccDataDir(t)
	v := m.get(func() interface{} {
		text, err := build(dir)
		if err != nil {
			return err
		}
		return text
	})
	if err, ok := v.(error); ok {
		t.Fatal(err)
	}
	return v.(string)
}

func plainTable(t testing.TB) string {
	return mustText(t, &memoPlain, func(dir string) (string, error) { return BuildCountryTable(os.DirFS(dir), false) })
}

func expandedTable(t testing.TB) string {
	return mustText(t, &memoExpanded, func(dir string) (string, error) { return BuildCountryTable(os.DirFS(dir), true) })
}

func deletedTable(t testing.TB) string {
	return mustText(t, &memoDeleted, func(dir string) (string, error) { return BuildDeletedTable(os.DirFS(dir)) })
}

// canonicalTable is the table the parser is specified against: the
// %-expanded variant, which is what a CQRLOG user gets after running Import
// DXCC data.
func canonicalTable(t testing.TB) string { return expandedTable(t) }

// Shared loaded tables: a Table is immutable after load, so read-only tests
// share one instance.
func plainLoaded(t testing.TB) tableAdapter {
	text := plainTable(t)
	return memoPlainLoaded.get(func() interface{} { return newTable(text) }).(tableAdapter)
}

func expandedLoaded(t testing.TB) tableAdapter {
	text := expandedTable(t)
	return memoExpandedLoaded.get(func() interface{} { return newTable(text) }).(tableAdapter)
}

func deletedLoaded(t testing.TB) tableAdapter {
	text := deletedTable(t)
	return memoDeletedLoaded.get(func() interface{} { return newTable(text) }).(tableAdapter)
}

func canonicalLoaded(t testing.TB) tableAdapter { return expandedLoaded(t) }

func testResolver(t testing.TB) *Resolver {
	valid := canonicalLoaded(t).table
	deleted := deletedLoaded(t).table
	dir := dxccDataDir(t)
	return memoResolver.get(func() interface{} {
		return NewResolver(valid, deleted, LoadSuffixRules(os.DirFS(dir)))
	}).(*Resolver)
}

func miniTableFile() string { return filepath.Join("testdata", "mini.tab") }

func miniTable(t testing.TB) string {
	data, err := os.ReadFile(miniTableFile())
	if err != nil {
		t.Fatal(err)
	}
	var b strings.Builder
	for _, line := range splitPascalLines(string(data)) {
		b.WriteString(line)
		b.WriteByte('\n')
	}
	return b.String()
}

// --- the independent reference parser -----------------------------------
//
// Written straight from spec/FORMAT.md rather than from the engine code.
// Its only job is to disagree: if it and the engine produce the same
// (mark, fields) multiset for all 21000+ real entries, the meaning of the
// twelve field indices is established rather than assumed.  It therefore
// uses nothing from entry.go or table.go.

var markSplit = regexp.MustCompile(`[\x00-\x20]+`)

func flattenFields(mark string, fields []string) string {
	return mark + "\t" + strings.Join(fields, "\t")
}

// refParseLine splits one source line into marks and 12 fields; ok is false
// for a line the engine would skip.
func refParseLine(line string) (marks, fields []string, ok bool) {
	if line == "" {
		return nil, nil, false
	}
	bar := strings.Index(line, "|")
	if bar < 0 {
		return nil, nil, false
	}
	markPart := line[:bar]
	parts := strings.Split(line[bar+1:], "|")
	if len(parts) < 10 {
		return nil, nil, false
	}

	fields = make([]string, 12)
	// Segments 0..8 map one-to-one onto field indices 0..8.
	copy(fields, parts[:9])

	window := parts[9]
	// No '=' in the window: the engine appends '=' + the adif column.
	if !strings.Contains(window, "=") {
		window += "=" + parts[fldAdifCol]
	}
	eq := strings.Index(window, "=")
	// The first '-' before the '=' separates the two dates.
	dash := strings.Index(window[:eq], "-")
	if dash == -1 {
		dash = eq
	}
	fields[9] = window[:dash]
	if fields[9] == "" {
		fields[9] = "1945/01/01"
	}
	if dash < eq {
		fields[10] = window[dash+1 : eq]
	}
	if fields[10] == "" {
		fields[10] = "2050/01/01"
	}
	fields[11] = window[eq+1:]

	// Marks are whitespace separated; the engine trims and drops empties,
	// and truncates each one to the mark length limit.
	for _, token := range markSplit.Split(markPart, -1) {
		if token == "" {
			continue
		}
		if len(token) > MaxMarkLength {
			token = token[:MaxMarkLength]
		}
		marks = append(marks, token)
	}
	if len(marks) == 0 {
		return nil, nil, false
	}
	return marks, fields, true
}

// referenceEntries is every (mark, fields) tuple in the text, flattened and
// sorted.
func referenceEntries(tableText string) []string {
	var result []string
	for _, line := range strings.FieldsFunc(tableText, func(r rune) bool { return r == '\n' || r == '\r' }) {
		marks, fields, ok := refParseLine(line)
		if !ok {
			continue
		}
		for _, m := range marks {
			result = append(result, flattenFields(m, fields))
		}
	}
	sort.Strings(result)
	return result
}

// engineEntries is the same shape, taken from a loaded table.
func engineEntries(a tableAdapter) []string {
	result := make([]string, 0, a.count())
	for i := 0; i < a.count(); i++ {
		fields := make([]string, 12)
		for f := range fields {
			fields[f] = a.field(i, f)
		}
		result = append(result, flattenFields(a.pattern(i), fields))
	}
	sort.Strings(result)
	return result
}
