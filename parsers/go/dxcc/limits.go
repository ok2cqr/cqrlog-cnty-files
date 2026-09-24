package dxcc

// Size limits of the table file format.
//
// In the legacy engine these are shortstring type widths (znacmech.pas:41-43),
// so exceeding one truncates silently.  They are named here because the
// truncation is observable behaviour that the tests pin down.
//
// Measured against the current country files:
//
//	marks        longest 42  -> exceeds MaxMarkLength, gets truncated
//	description  longest 226 -> fits
//	entries      21564       -> fits
//	descriptions 9056 unique -> 90.6% of the legacy popisu_max of 10000
//
// The length limits are kept, because they change results; the capacity
// ceilings are not, because hitting one disabled the whole legacy table.
// See spec/ALGORITHM.md section 8.
const (
	MaxMarkLength        = 40  // znacmech.max_delka_znacky
	MaxDescriptionLength = 250 // znacmech.max_delka_popisu
)
