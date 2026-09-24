package dxcc

import "strings"

// One DXCC table description, parsed into named fields.
//
// Spec: spec/FORMAT.md "The 12 description fields" and "Field 9: validity
// window and ADIF"; spec/ALGORITHM.md section 5 "Date validity".
//
// Source line format, uniform across all 11000+ lines of the current files:
//
//	mark[ mark...]|country|cont|utc|lat|long|itu|waz|adif|flag|window[=adif]
//
// The window is 'from-to'.  Either half may be empty and defaults in; the
// whole of it may be absent.  When the '=adif' suffix is missing -- 340 real
// lines -- it is synthesised from the adif column, so Adif is never empty
// when the column is not.

const (
	DefaultValidFrom = "1945/01/01"
	DefaultValidTo   = "2050/01/01"

	// AlwaysValid and NeverValid are the two sentinel dates.
	AlwaysValid = "*"
	NeverValid  = "!"
)

// Entry is one description.  Entries are shared between the marks that
// carry them; treat them as read-only.
type Entry struct {
	Country   string
	Continent string
	UTCOffset string
	Latitude  string
	Longitude string
	ITU       string
	WAZ       string
	// AdifColumn is the 9th column.  Usually agrees with Adif, but the '='
	// suffix wins when the two differ.
	AdifColumn string
	// Flag is "R", "D" or empty.
	Flag      string
	ValidFrom string
	ValidTo   string
	// Adif is the number CQRLOG actually uses, as written.
	Adif string
	// Raw is the description exactly as it appeared, minus the marks.
	Raw string
}

// ParseDescription splits a description -- everything after the first '|'
// of a source line.  Never fails: a malformed line simply yields empty
// fields.
func ParseDescription(description string) *Entry {
	// Only the first ten '|'-separated segments are looked at; an eleventh
	// or later is dropped, exactly as the legacy Split did.
	var segments [10]string
	for i, piece := range strings.SplitN(description, "|", 11) {
		if i > 9 {
			break
		}
		segments[i] = piece
	}

	e := &Entry{
		Raw:        description,
		Country:    segments[0],
		Continent:  segments[1],
		UTCOffset:  segments[2],
		Latitude:   segments[3],
		Longitude:  segments[4],
		ITU:        segments[5],
		WAZ:        segments[6],
		AdifColumn: segments[7],
		Flag:       segments[8],
	}

	window := segments[9]
	// No explicit ADIF: take the one from the column.
	if !strings.Contains(window, "=") {
		window = window + "=" + e.AdifColumn
	}
	eq := strings.IndexByte(window, '=')

	// The first '-' before the '=' splits the two dates.  A window of the
	// form '-to' therefore has an empty 'from', which then defaults.
	dash := strings.IndexByte(window[:eq], '-')
	if dash == -1 {
		dash = eq
	}

	e.ValidFrom = window[:dash]
	if dash+1 <= eq {
		e.ValidTo = window[dash+1 : eq]
	}
	e.Adif = window[eq+1:]

	if e.ValidFrom == "" {
		e.ValidFrom = DefaultValidFrom
	}
	if e.ValidTo == "" {
		e.ValidTo = DefaultValidTo
	}
	return e
}

// IsValidOn reports whether the entry is in force on the date.  The date is
// "YYYY/MM/DD", or one of two sentinels: "*" always matches and "!" never
// does.  Comparison is lexicographic, which is correct for this date format
// and is also why a bare year sorts below any full date within it.
func (e *Entry) IsValidOn(date string) bool {
	switch date {
	case AlwaysValid:
		return true
	case NeverValid:
		return false
	}
	return e.ValidFrom <= date && date <= e.ValidTo
}
