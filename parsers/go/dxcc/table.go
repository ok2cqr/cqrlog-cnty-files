package dxcc

// A DXCC prefix table: the marks from country.tab, indexed for lookup.
//
// Spec: spec/ALGORITHM.md sections 1 (loading), 2 (collation), 3 (matching),
// 4 (winner selection) and 5 (dates).
//
// Capacity: there is no ceiling on entries or descriptions.  That matters --
// the legacy engine capped descriptions at 10000, the current files already
// need 9056, and overflowing it there did not fail loudly: it disabled the
// table and every subsequent lookup silently returned "no country".

import (
	"fmt"
	"os"
	"sort"
	"strings"
)

// MatchMode says how closely a pattern has to fit the callsign.  Maps onto
// the legacy NotExactly / Exactly / ExNoEquals.
type MatchMode int

const (
	// MatchPrefix: the callsign may be longer than the pattern.
	MatchPrefix MatchMode = iota
	// MatchExact: pattern and callsign must be the same length.
	MatchExact
	// MatchExactNoEquals: as MatchExact, and '=' entries are skipped.
	MatchExactNoEquals
)

func (m MatchMode) String() string {
	switch m {
	case MatchPrefix:
		return "prefix"
	case MatchExact:
		return "exact"
	case MatchExactNoEquals:
		return "exactnoequals"
	}
	return fmt.Sprintf("MatchMode(%d)", int(m))
}

// The legacy loader accumulated the mark half of a line in a shortstring, so
// anything past this length was dropped before it could be stored.
const maxMarkPartLength = 255

// Match kinds, precomputed per mark at load time.  All of it is derivable
// from the pattern alone -- a pattern without metacharacters matches exactly
// when it is a byte prefix of the callsign -- so the observable behaviour is
// identical to calling PatternMatches candidate by candidate;
// TestFastPathAgreesWithPatternMatches asserts it over the real tables.
const (
	kindExact    = iota // leading '=': the rest must equal the whole callsign
	kindLiteral         // no metacharacters: matches iff it prefixes the callsign
	kindWildcard        // anything else goes through PatternMatches
)

type mark struct {
	key     string // SortKey(pattern); the index order
	pattern string
	target  string // what the fast match compares against
	length  int    // PatternLength(pattern)
	kind    int
	entry   int // index into Table.entries
}

// Table is a loaded, indexed table.  It is immutable once built, so Find may
// be called from any number of goroutines concurrently.
type Table struct {
	marks   []mark
	entries []*Entry
	loaded  bool
	source  string
}

type tableBuilder struct {
	marks      []mark
	entries    []*Entry
	entryIndex map[string]int
	report     func(string)
}

func (b *tableBuilder) addEntry(description string) int {
	text := description
	if len(text) > MaxDescriptionLength {
		text = text[:MaxDescriptionLength]
	}
	// Descriptions repeat heavily -- 21564 marks share 9056 of them -- so
	// they are stored once and referenced.
	if existing, ok := b.entryIndex[text]; ok {
		return existing
	}
	b.entries = append(b.entries, ParseDescription(text))
	index := len(b.entries) - 1
	b.entryIndex[text] = index
	return index
}

func (b *tableBuilder) addMarks(markPart string, entryIndex int) {
	for _, raw := range strings.Split(markPart, " ") {
		trimmed := pascalTrim(raw)
		if trimmed == "" {
			continue
		}
		if len(trimmed) > MaxMarkLength {
			if b.report != nil {
				b.report(fmt.Sprintf("mark longer than %d characters, truncated: %s", MaxMarkLength, trimmed))
			}
			trimmed = trimmed[:MaxMarkLength]
		}
		b.marks = append(b.marks, mark{key: SortKey(trimmed), pattern: trimmed, entry: entryIndex})
	}
}

func (b *tableBuilder) addRecord(markPart, description string) {
	if markPart == "" || description == "" {
		return
	}
	b.addMarks(markPart, b.addEntry(description))
}

func (b *tableBuilder) addLine(line string) {
	bar := strings.IndexByte(line, '|')
	if bar < 0 {
		return // no description, nothing to record
	}
	markPart := line[:bar]
	description := line[bar+1:]
	if len(markPart) > maxMarkPartLength {
		markPart = markPart[:maxMarkPartLength]
	}

	// A validity window holding two space-separated periods describes one
	// entity that was active twice, and becomes two records sharing
	// everything else.  No line in the current files does this, but the
	// loader has always supported it.
	if lastBar := strings.LastIndexByte(description, '|'); lastBar >= 0 {
		window := description[lastBar+1:]
		if spacePos := strings.IndexByte(window, ' '); spacePos >= 0 {
			head := description[:lastBar+1]
			suffix := ""
			eqPos := strings.IndexByte(window, '=')
			if eqPos >= 0 {
				suffix = window[eqPos:]
			} else {
				eqPos = len(window)
			}
			b.addRecord(markPart, head+window[:spacePos]+suffix)
			// Python-style slicing: a '=' before the space leaves the
			// second period empty rather than reversed.
			second := ""
			if spacePos+1 <= eqPos {
				second = window[spacePos+1 : eqPos]
			}
			b.addRecord(markPart, head+second+suffix)
			return
		}
	}
	b.addRecord(markPart, description)
}

func stripControl(s string) string {
	for i := 0; i < len(s); i++ {
		if s[i] < 32 {
			out := make([]byte, 0, len(s))
			for j := 0; j < len(s); j++ {
				if s[j] >= 32 {
					out = append(out, s[j])
				}
			}
			return string(out)
		}
	}
	return s
}

// ParseTable builds a table from its text.  report, which may be nil,
// receives the loader's warnings (truncated marks).
func ParseTable(text string, report func(string)) *Table {
	b := &tableBuilder{entryIndex: make(map[string]int), report: report}
	for _, chunk := range strings.Split(text, "\n") {
		// Every byte below 32 goes -- how CRLF files load cleanly.
		if line := stripControl(chunk); line != "" {
			b.addLine(line)
		}
	}

	// Stability is not optional here: Find scans the index in order and
	// keeps the first of two equally good candidates, so the relative order
	// of marks with identical keys decides which country a callsign gets.
	sort.SliceStable(b.marks, func(i, j int) bool { return b.marks[i].key < b.marks[j].key })

	for i := range b.marks {
		m := &b.marks[i]
		m.length = PatternLength(m.pattern)
		switch {
		case m.pattern[0] == ExactMarker:
			m.kind = kindExact
			m.target = m.pattern[1:]
		case !hasMetacharacter(m.pattern):
			m.kind = kindLiteral
			m.target = m.pattern
		default:
			m.kind = kindWildcard
			m.target = m.pattern
		}
	}
	return &Table{marks: b.marks, entries: b.entries, loaded: true}
}

// LoadTableFile builds a table from a file.  A file that cannot be read
// yields an empty, not-loaded table together with the error -- the legacy
// constructor carried on with a dead table rather than failing, and the
// returned table behaves the same way.
func LoadTableFile(name string, report func(string)) (*Table, error) {
	data, err := os.ReadFile(name)
	if err != nil {
		if report != nil {
			report("file not found: " + name)
		}
		return &Table{source: name}, err
	}
	t := ParseTable(string(data), report)
	t.source = name
	return t, nil
}

// Find returns the index of the best matching mark for the callsign on the
// date, or -1.  The date is "YYYY/MM/DD", or "*" for "ignore dates" / "!"
// for "match nothing".
func (t *Table) Find(callsign, date string, mode MatchMode) int {
	best := -1
	foundExact := false
	callLength := len(callsign)
	marks := t.marks
	count := len(marks)
	prefixMode := mode == MatchPrefix
	skipExactEntries := mode == MatchExactNoEquals

	scan := func(fromProbe, toProbe string) {
		if count == 0 {
			return
		}
		// Lower bound: the first mark whose key is >= the FROM probe's key;
		// nothing to do when every key is smaller.
		fromKey := SortKey(fromProbe)
		position := sort.Search(count, func(i int) bool { return marks[i].key >= fromKey })
		if position >= count {
			return
		}
		// Upper bound: the range runs up to and including the TO probe's key
		// with its last byte incremented, which is how a one-character
		// wildcard span such as 'O[' .. 'O?' is expressed as a single
		// comparison.  (No overflow: ranks stop at 254.)
		limit := SortKey(toProbe)
		if limit != "" {
			limit = limit[:len(limit)-1] + string([]byte{limit[len(limit)-1] + 1})
		}
		// A post-checked loop, deliberately: when an '=' entry has already
		// ended one scan, the next scan still examines its first in-range
		// candidate -- and that candidate can displace the exact winner
		// through the tiebreak below.  Rewriting this as a pre-checked loop
		// is a silent behaviour change.
		for {
			m := &marks[position]
			var matched bool
			switch m.kind {
			case kindExact:
				matched = m.target == callsign
			case kindLiteral:
				matched = strings.HasPrefix(callsign, m.target)
			default:
				matched = PatternMatches(m.pattern, callsign)
			}

			// The date filter sits INSIDE the candidate walk: an entry that
			// is out of its window never wins and then gets rejected, it
			// simply is not a candidate.
			if matched && t.entries[m.entry].IsValidOn(date) {
				isExactEntry := m.kind == kindExact
				if !(skipExactEntries && isExactEntry) && (prefixMode || m.length == callLength) {
					switch {
					case isExactEntry:
						// An explicit callsign beats anything a pattern can
						// offer, and ends the search.
						foundExact = true
						best = position
					case best == -1:
						best = position
					default:
						bestLength := marks[best].length
						if m.length > bestLength ||
							(m.length == bestLength && IsMoreSpecific(m.pattern, marks[best].pattern)) {
							best = position
						}
					}
				}
			}

			position++
			if position >= count || marks[position].key > limit || foundExact {
				break
			}
		}
	}

	if callLength >= 2 {
		// Marks whose first two characters are literal.
		scan(callsign[:2], callsign[:2])
		// Marks whose second character is a metacharacter.  One scan covers
		// all five of them because the collation keeps them adjacent.
		scan(callsign[:1]+"[", callsign[:1]+"?")
	}
	if callLength == 1 || best == -1 {
		first := callsign
		if len(first) > 1 {
			first = first[:1]
		}
		scan(first, first)
	}
	return best
}

// Count is the number of marks in the index.
func (t *Table) Count() int { return len(t.marks) }

// Loaded is false for a table whose file could not be read.
func (t *Table) Loaded() bool { return t.loaded }

// SourceName is the file a table was loaded from, if any.
func (t *Table) SourceName() string { return t.source }

// Pattern is the mark at index, or "" when index is out of range.
func (t *Table) Pattern(index int) string {
	if index >= 0 && index < len(t.marks) {
		return t.marks[index].pattern
	}
	return ""
}

// Entry is the description the mark at index points at, or an empty entry
// when index is out of range.  The returned value is shared -- treat it as
// read-only.
func (t *Table) Entry(index int) *Entry {
	if index >= 0 && index < len(t.marks) {
		return t.entries[t.marks[index].entry]
	}
	return &Entry{}
}

// IsValidOn reports whether the mark at index is in force on the date.
func (t *Table) IsValidOn(index int, date string) bool {
	if index >= 0 && index < len(t.marks) {
		return t.entries[t.marks[index].entry].IsValidOn(date)
	}
	return false
}
