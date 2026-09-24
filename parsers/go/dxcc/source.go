package dxcc

// Assembles the parser's input out of the raw data/dxcc directory.
//
// The table files CQRLOG feeds to the engine are not the files OK1RR ships:
// three of them are concatenated into one country.tab first.  The whole of
// that preparation is this file.  The rules are specified in
// spec/ALGORITHM.md section 1 "Assembling the tables", and they are
// load-bearing:
//
//  1. country.tab is Country.tab + CallResolution.tbl + AreaOK1RR.tbl, IN
//     THAT ORDER.  The index sort is stable and Find keeps the first of two
//     equally good candidates, so the order decides which of two identical
//     keys wins.
//  2. Optionally every line beginning with '%' is appended again 26 times
//     with that leading '%' replaced by 'A'..'Z'.  Lines produced this way
//     are NOT themselves re-expanded.
//  3. CountryDel.tab is a separate table, searched first.
//  4. CR is dropped, so the CRLF files in the set load like the LF ones.
//
// Rule 2 is optional because CQRLOG has two builders that disagree and both
// variants exist in the field.  The expanded form is the reference.
//
// Everything reads through an fs.FS rooted at the data/dxcc directory:
// os.DirFS for a checkout, or an embed.FS to carry the data inside a binary.

import (
	"io/fs"
	"strings"
)

// The file names inside the data directory.
const (
	DeletedFileName    = "CountryDel.tab"
	ExceptionsFileName = "Exceptions.tab"
	AmbiguousFileName  = "Ambiguous.tbl"
)

// CountryFileNames is the concatenation order of the valid table.  The
// order is load-bearing; see above.
var CountryFileNames = [...]string{"Country.tab", "CallResolution.tbl", "AreaOK1RR.tbl"}

// MissingFileError reports a data file that is not there.  Name is the path
// inside the fs.FS.
type MissingFileError struct {
	Name string
	Err  error
}

func (e *MissingFileError) Error() string { return "dxcc.source: missing " + e.Name }
func (e *MissingFileError) Unwrap() error { return e.Err }

// readNormalised reads a file verbatim, then normalises it to LF-terminated
// lines: CR is dropped and a final newline is added if the file lacks one,
// so that concatenating two files can never glue the last line of one onto
// the first line of the next.
//
// CR removal is the ONLY filtering done here -- the drop-everything-below-32
// rule belongs to table loading, not to the merge.  Conflating the two would
// break the byte-for-byte agreement between `dxcclookup --dump-tables` and
// tools/build-tables.sh.
func readNormalised(fsys fs.FS, name string) (string, error) {
	data, err := fs.ReadFile(fsys, name)
	if err != nil {
		return "", &MissingFileError{Name: name, Err: err}
	}
	text := strings.ReplaceAll(string(data), "\r", "")
	if text != "" && !strings.HasSuffix(text, "\n") {
		text += "\n"
	}
	return text, nil
}

// ExpandPercentLines is rule 2.  Every '%'-leading line is appended again
// with the leading '%' replaced by each letter in turn -- and only the
// leading one, so "%%%%/B[A-LRSTYZ]0[A-F]%" yields "A%%%/B[A-LRSTYZ]0[A-F]%"
// and so on.  The originals stay where they are and the generated lines all
// go after them, so the lines appended here are never revisited.
func ExpandPercentLines(text string) string {
	var b strings.Builder
	b.WriteString(text)
	for _, line := range splitPascalLines(text) {
		if line != "" && line[0] == '%' {
			rest := line[1:]
			for letter := byte('A'); letter <= 'Z'; letter++ {
				b.WriteByte(letter)
				b.WriteString(rest)
				b.WriteByte('\n')
			}
		}
	}
	return b.String()
}

// BuildCountryTable returns the merged valid-entity table text, ready for
// ParseTable.
func BuildCountryTable(fsys fs.FS, expand bool) (string, error) {
	var b strings.Builder
	for _, name := range CountryFileNames {
		text, err := readNormalised(fsys, name)
		if err != nil {
			return "", err
		}
		b.WriteString(text)
	}
	if expand {
		return ExpandPercentLines(b.String()), nil
	}
	return b.String(), nil
}

// BuildDeletedTable returns the deleted-entity table text.  No merging,
// only CR removal.
func BuildDeletedTable(fsys fs.FS) (string, error) {
	return readNormalised(fsys, DeletedFileName)
}
