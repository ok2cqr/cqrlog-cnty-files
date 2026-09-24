// Package dxcc is a conforming Go implementation of the DXCC country-file
// engine specified in spec/FORMAT.md and spec/ALGORITHM.md.  The Pascal
// implementation in parsers/pascal/ remains the reference; this port is
// behaviourally equivalent to it -- same quirks, same answers -- and
// tools/compare-with-pascal.sh is how that claim is kept honest.
//
// Needs the standard library only, and no data preparation: the tables are
// assembled in memory from OK1RR's files in data/dxcc.
//
// # Representation
//
// Every engine-internal string is a Go string holding the file's bytes
// verbatim.  The engine's observable behaviour is per BYTE -- the 256-entry
// collation, the 40/250 truncations, the specificity walk's length byte --
// and a Go string already indexes, measures and compares by byte, so no
// decoding happens anywhere.  Do not convert to runes: country names such as
// "Rēkohu" are UTF-8 in the data, and counting them as characters would
// shift every length, truncation position and specificity index after them.
//
// # Two stages
//
// There is deliberately no single "callsign -> entity" function in the
// low-level API; callers compose the two stages, as CQRLOG's id_country does
// and discards part of what the first returns:
//
//	key := resolver.EffectiveCallsign(call, date).Key
//	index := deleted.Find(key, date, MatchPrefix)   // deleted FIRST
//	if index == -1 {
//		index = valid.Find(key, date, MatchPrefix)
//	}
//
// [Engine] packages exactly that composition -- the one dxcclookup uses --
// for callers such as a web service that only want the answer.
//
// # Concurrency
//
// A [Table] is immutable once built, so any number of goroutines may call
// Find on it, and on an [Engine], concurrently.  There is no reload in
// place: build a new Engine and swap the pointer (for example through an
// atomic.Pointer).
package dxcc
