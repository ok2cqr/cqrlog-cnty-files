package dxcc

// The collation the DXCC table index is sorted by.
//
// Spec: spec/ALGORITHM.md section 2 "Collation".  The authoritative copy of
// the 256-byte mapping is the literal in parsers/pascal/tests/tCollation.pas,
// and collation_test.go pins this file against it byte for byte.
//
// This is a load-bearing ordering, not a cosmetic one.  Table.Find locates
// patterns whose second character is a metacharacter by scanning the single
// range  firstchar + '['  ..  firstchar + '?'.  That one scan covers all
// five metacharacters only because '[' ']' '%' '#' '?' are given five
// consecutive ranks, placed above every alphanumeric.  Reorder them and DXCC
// resolution changes with no other symptom.

// Printable characters in sort order.  Everything below 32 and above 126
// keeps its own value.  Note where the five metacharacters live: at the very
// top, together, which is the entire point of this table.
const printableOrder = ` !"$&'()*+,-/0123456789:;<=>@ABCDEFGHIJKLMNOPQRSTUVWXYZ` +
	"\\^_`abcdefghijklmnopqrstuvwxyz{|}~.[]%#?"

const (
	firstPrintable = 32
	lastPrintable  = 126

	// odbec.pas:68 scans with 'x < 254' where 255 was meant, so byte 255
	// never finds itself and falls out of the loop at 254 -- the same rank
	// as byte 254.  Reproduced deliberately.
	highestScannedRank = 254
)

var ranks = buildRankTable()

func buildRankTable() [256]byte {
	// The sort alphabet: identity outside the printable range,
	// printableOrder within it.
	var alphabet [256]byte
	for code := 0; code < 256; code++ {
		alphabet[code] = byte(code)
	}
	for rank := firstPrintable; rank <= lastPrintable; rank++ {
		alphabet[rank] = printableOrder[rank-firstPrintable]
	}

	// Invert it, with odbec's scan bound preserved.
	var result [256]byte
	for code := 0; code < 256; code++ {
		rank := 0
		for alphabet[rank] != byte(code) && rank < highestScannedRank {
			rank++
		}
		result[code] = byte(rank)
	}
	return result
}

// CollationRank is the rank of a single byte: its position in the sort
// alphabet.
func CollationRank(c byte) byte {
	return ranks[c]
}

// SortKey is the sort key for a mark.  A leading '=' -- the exact-match
// marker -- is dropped first, so "=OK1ABC" and "OK1ABC" sort to the same
// place and compete with each other during a scan.  The key is a string of
// rank bytes; ordinary string comparison on keys is exactly the Pascal
// per-byte key comparison.
func SortKey(s string) string {
	if len(s) > 0 && s[0] == ExactMarker {
		s = s[1:]
	}
	key := make([]byte, len(s))
	for i := 0; i < len(s); i++ {
		key[i] = ranks[s[i]]
	}
	return string(key)
}
