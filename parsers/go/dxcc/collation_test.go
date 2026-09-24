package dxcc

// Characterisation of the custom collation the table index is sorted by.
//
// The expected values below were lifted byte for byte from the original
// odbec.pas -- via parsers/pascal/tests/tCollation.pas, which remains the
// authoritative copy -- and are kept as literals on purpose: they are the
// specification, not a snapshot of whatever collation.go produces today.

import (
	"fmt"
	"sort"
	"strings"
	"testing"
)

// The collation for bytes 0..255, transcribed from odbec.pas chr2bec.
const expectedMapping = "000102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F" +
	"2021227D237C2425262728292A2B792C2D2E2F303132333435363738393A3B7E" +
	"3C3D3E3F404142434445464748494A4B4C4D4E4F505152535455567A577B5859" +
	"5A5B5C5D5E5F606162636465666768696A6B6C6D6E6F7071727374757677787F" +
	"808182838485868788898A8B8C8D8E8F909192939495969798999A9B9C9D9E9F" +
	"A0A1A2A3A4A5A6A7A8A9AAABACADAEAFB0B1B2B3B4B5B6B7B8B9BABBBCBDBEBF" +
	"C0C1C2C3C4C5C6C7C8C9CACBCCCDCECFD0D1D2D3D4D5D6D7D8D9DADBDCDDDEDF" +
	"E0E1E2E3E4E5E6E7E8E9EAEBECEDEEEFF0F1F2F3F4F5F6F7F8F9FAFBFCFDFEFE"

// All printable characters, lowest rank first.
const expectedOrder = ` !"$&'()*+,-/0123456789:;<=>@ABCDEFGHIJKLMNOPQRSTUVWXYZ` +
	"\\^_`abcdefghijklmnopqrstuvwxyz{|}~.[]%#?"

func TestCollationWholeMappingIsUnchanged(t *testing.T) {
	var b strings.Builder
	for i := 0; i < 256; i++ {
		fmt.Fprintf(&b, "%02X", CollationRank(byte(i)))
	}
	if b.String() != expectedMapping {
		t.Errorf("the collation mapping must not drift:\nwant %s\n got %s", expectedMapping, b.String())
	}
}

func TestCollationPrintableOrder(t *testing.T) {
	var chars []byte
	for c := 32; c < 127; c++ {
		chars = append(chars, byte(c))
	}
	sort.SliceStable(chars, func(i, j int) bool { return CollationRank(chars[i]) < CollationRank(chars[j]) })
	if string(chars) != expectedOrder {
		t.Errorf("printable order:\nwant %s\n got %s", expectedOrder, chars)
	}
}

func TestCollationMetacharactersAreContiguous(t *testing.T) {
	// The five characters the second range scan depends on.
	for i, c := range []byte("[]%#?") {
		if got := CollationRank(c); got != byte(122+i) {
			t.Errorf("rank of %c = %d, want %d", c, got, 122+i)
		}
	}
}

func TestCollationMetacharactersOutrankEveryAlphanumeric(t *testing.T) {
	bracket := CollationRank('[')
	for _, c := range []byte("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") {
		if CollationRank(c) >= bracket {
			t.Errorf("%c must rank below [", c)
		}
	}
}

func TestCollationDigitsSortBelowLetters(t *testing.T) {
	if CollationRank('9') >= CollationRank('A') {
		t.Error("9 must rank below A")
	}
}

func TestCollationLowercaseOutranksUppercase(t *testing.T) {
	// Why a lowercase callsign is the shape most likely to run the search
	// index off the end of the table; see the robustness tests.
	if CollationRank('Z') >= CollationRank('a') {
		t.Error("Z must rank below a")
	}
}

func TestSortKeyStripsALeadingEquals(t *testing.T) {
	if SortKey("OK1ABC") != SortKey("=OK1ABC") {
		t.Error("exact-match entries must sort next to the patterns they compete with")
	}
}

func TestSortKeyOfEmptyStringIsEmpty(t *testing.T) {
	if len(SortKey("")) != 0 {
		t.Error("expected empty key")
	}
}

func TestSortKeyOfLoneEqualsIsEmpty(t *testing.T) {
	if len(SortKey("=")) != 0 {
		t.Error("expected empty key")
	}
}

func TestSortKeyPreservesLength(t *testing.T) {
	if len(SortKey("OK1ABC")) != 6 {
		t.Error("key of OK1ABC should be 6 bytes")
	}
	if len(SortKey("=OK1ABC")) != 6 {
		t.Error("the = is dropped, so the key is one shorter")
	}
}

func TestSortKeyOrdersLikeTheRanks(t *testing.T) {
	for _, pair := range [][2]string{{"OK", "O["}, {"O[", "O?"}, {"OZ", "Oa"}, {"O9", "OA"}} {
		if !(SortKey(pair[0]) < SortKey(pair[1])) {
			t.Errorf("%s should sort before %s", pair[0], pair[1])
		}
	}
}

func TestCollationHighBytesCollapseOntoOneRank(t *testing.T) {
	// The legacy builder scans with 'x < 254' where 255 was meant
	// (odbec.pas:68), so the last two bytes end up sharing rank 254.
	if CollationRank(0xFE) != 254 || CollationRank(0xFF) != 254 {
		t.Errorf("ranks of FE/FF = %d/%d, want 254/254", CollationRank(0xFE), CollationRank(0xFF))
	}
}
