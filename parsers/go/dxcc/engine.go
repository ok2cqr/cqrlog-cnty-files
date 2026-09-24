package dxcc

import (
	"io/fs"
	"time"
)

// Engine is everything a resolution needs, loaded once: both tables, the
// suffix rules and the resolver over them.  It is immutable, so one Engine
// serves any number of goroutines -- the shape a web service wants.  To pick
// up new country files, load a new Engine and swap the pointer.
type Engine struct {
	Valid    *Table
	Deleted  *Table
	Rules    *SuffixRules
	Resolver *Resolver
	// Expanded records which variant of the valid table was built.
	Expanded bool
}

// LoadEngine assembles an Engine from fsys, which must be rooted at the
// data/dxcc directory -- os.DirFS("data/dxcc"), or an embed.FS sub-tree.
// expanded selects the %-expanded valid table, which is the reference (see
// spec/ALGORITHM.md section 1); pass true unless you are reproducing a
// first-run CQRLOG install.  report, which may be nil, receives the loader's
// warnings.
func LoadEngine(fsys fs.FS, expanded bool, report func(string)) (*Engine, error) {
	validText, err := BuildCountryTable(fsys, expanded)
	if err != nil {
		return nil, err
	}
	deletedText, err := BuildDeletedTable(fsys)
	if err != nil {
		return nil, err
	}
	valid := ParseTable(validText, report)
	deleted := ParseTable(deletedText, report)
	rules := LoadSuffixRules(fsys)
	return &Engine{
		Valid:    valid,
		Deleted:  deleted,
		Rules:    rules,
		Resolver: NewResolver(valid, deleted, rules),
		Expanded: expanded,
	}, nil
}

// Answer is one resolved callsign.
type Answer struct {
	// Key is what the tables were probed with; "?" for maritime or
	// aeronautical mobile.
	Key   string
	Found bool
	// Deleted is true when the answer came from CountryDel.tab.
	Deleted bool
	// Pattern is the mark that won.
	Pattern string
	// Entry is never nil; when nothing was found all its fields are empty.
	Entry *Entry
}

// Resolve is the composition CQRLOG's id_country performs and dxcclookup
// reproduces: reduce the callsign to a key, then look the key up in the
// deleted table FIRST and the valid one second, both in prefix mode.
//
// The callsign is used as given -- upper-case it (ASCII only, as the CLI
// does) before calling if the input may be lower case; the tables are upper
// case and lower case sorts above them.  The date is "YYYY/MM/DD"; see
// FormatDate.
func (e *Engine) Resolve(callsign, date string) Answer {
	answer := Answer{Key: e.Resolver.EffectiveCallsign(callsign, date).Key}

	// Deleted entities are consulted first: that is what makes OK1AYY in
	// 1992 Czechoslovakia rather than the Czech Republic.
	if index := e.Deleted.Find(answer.Key, date, MatchPrefix); index != -1 {
		answer.Found = true
		answer.Deleted = true
		answer.Pattern = e.Deleted.Pattern(index)
		answer.Entry = e.Deleted.Entry(index)
		return answer
	}
	if index := e.Valid.Find(answer.Key, date, MatchPrefix); index != -1 {
		answer.Found = true
		answer.Pattern = e.Valid.Pattern(index)
		answer.Entry = e.Valid.Entry(index)
		return answer
	}
	answer.Entry = &Entry{}
	return answer
}

// FormatDate renders t in the "YYYY/MM/DD" form the tables compare against.
func FormatDate(t time.Time) string {
	return t.Format("2006/01/02")
}

// UpperCase is FPC UpperCase: 'a'..'z' only, every other byte untouched.
// This is how dxcclookup normalises input callsigns.
func UpperCase(s string) string {
	return asciiUpper(s)
}

// Trim is FPC Trim: strips every byte <= ' ' from both ends.
func Trim(s string) string {
	return pascalTrim(s)
}

// SplitLines is TStrings line splitting: CR, LF and CRLF all break, a final
// fragment without a terminator is kept, and a trailing terminator does not
// create an empty last line.
func SplitLines(text string) []string {
	return splitPascalLines(text)
}
