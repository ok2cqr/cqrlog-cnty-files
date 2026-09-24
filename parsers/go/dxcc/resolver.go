package dxcc

// Reducing a callsign to something the table can be looked up with.
//
// Spec: spec/ALGORITHM.md sections 6 "Resolving a callsign" and 7
// "Argentina".
//
// A callsign that went on the air rarely matches the tables directly:
// DL1ABC/P, OK1ABC/OK2, KL7AA/1, LU1AAA/Z all have to be reduced to a key
// first, and the rules for doing so are a pile of special cases accumulated
// over decades.  The port keeps them, with one deliberate exception
// documented under "Argentina" below.
//
// Lookup order matches the original: deleted entities first, then valid
// ones.

import "strings"

// ArgentinePrefixes are Argentina and its companion prefixes.  All of them
// carry the province in the fourth character of the callsign.
var ArgentinePrefixes = [...]string{"LU", "LW", "AY", "AZ", "LO", "LP", "LQ", "LR", "LS", "LT", "LV"}

// isLocationSuffixLetter is the set of suffix letters the original treats
// as "operating from that place" rather than as a region marker.  F, G, I,
// K and W are absent because they are major DXCC prefixes in their own
// right.  See the Argentina note in EffectiveCallsign.
func isLocationSuffixLetter(c byte) bool {
	return strings.IndexByte("ABCDEHJLMNOPQRSTUVXYZ", c) >= 0
}

// LookupResult is the outcome of Resolver.Lookup.
type LookupResult struct {
	Found   bool
	Deleted bool
	Adif    int
	Entry   *Entry
}

// EffectiveKey is the result of EffectiveCallsign.
//
// AlreadyResolved reports the original's UzNasel: the reduction itself
// established the answer and the caller should not keep searching.  Adif
// carries the side-effect ADIF the original produced along the way.  A Key
// of "?" means maritime or aeronautical mobile -- no country.
type EffectiveKey struct {
	Key             string
	AlreadyResolved bool
	Adif            int
}

// callsignToInt is tryPascalInt32, except that a leading 'X' is not read as
// hexadecimal -- XE1 is a Mexican prefix, not a number.
func callsignToInt(s string) bool {
	upper := asciiUpper(s)
	if len(upper) > 0 && upper[0] == 'X' {
		return false
	}
	_, ok := tryPascalInt32(upper)
	return ok
}

// charAt is Pascal S[index] with a NUL for anything out of range; index is
// 1-based, as in the original.
func charAt(s string, index int) byte {
	if index >= 1 && index <= len(s) {
		return s[index-1]
	}
	return 0
}

func isDigit(c byte) bool { return c >= '0' && c <= '9' }
func isUpper(c byte) bool { return c >= 'A' && c <= 'Z' }

// applyArgentineRegion places the Argentine province letter in slot 4.  The
// original wrote Prefix[4] unconditionally, which corrupts memory for
// anything shorter than four characters; here a three-character prefix
// simply grows into the slot and anything shorter is left alone.
func applyArgentineRegion(prefix string, region byte) (string, bool) {
	if len(prefix) >= 4 {
		return prefix[:3] + string([]byte{region}) + prefix[4:], true
	}
	if len(prefix) == 3 {
		return prefix + string([]byte{region}), true
	}
	return prefix, false
}

// isUSCall is the original's "moves to the W district" test.
func isUSCall(before string, withN bool) bool {
	first := charAt(before, 1)
	second := charAt(before, 2)
	if first == 'A' && second >= 'A' && second <= 'L' {
		return true
	}
	return first == 'K' || first == 'W' || (withN && first == 'N')
}

// Resolver turns callsigns into lookup keys.  It does not own the tables;
// either may be nil.  Safe for concurrent use.
type Resolver struct {
	valid   *Table
	deleted *Table
	rules   *SuffixRules
}

// NewResolver builds a resolver over the two tables and the suffix rules.
func NewResolver(valid, deleted *Table, rules *SuffixRules) *Resolver {
	if rules == nil {
		rules = &SuffixRules{}
	}
	return &Resolver{valid: valid, deleted: deleted, rules: rules}
}

// IsArgentinePrefix is true for the prefixes that encode a province in
// character 4.
func IsArgentinePrefix(prefix string) bool {
	for _, candidate := range ArgentinePrefixes {
		if strings.HasPrefix(prefix, candidate) {
			return true
		}
	}
	return false
}

// Lookup is the deleted-then-valid search the whole layer is built on.
func (r *Resolver) Lookup(callsign, date string, mode MatchMode) LookupResult {
	if r.deleted != nil {
		if index := r.deleted.Find(callsign, date, mode); index >= 0 {
			entry := r.deleted.Entry(index)
			adif, _ := tryPascalInt32(entry.Adif)
			return LookupResult{Found: true, Deleted: true, Adif: int(adif), Entry: entry}
		}
	}
	if r.valid != nil {
		if index := r.valid.Find(callsign, date, mode); index >= 0 {
			entry := r.valid.Entry(index)
			adif, _ := tryPascalInt32(entry.Adif)
			return LookupResult{Found: true, Adif: int(adif), Entry: entry}
		}
	}
	return LookupResult{Entry: &Entry{}}
}

// EffectiveCallsign reduces the callsign to the key the tables should be
// searched with.  Every table probe below passes the date, so this stage is
// date-sensitive throughout.
func (r *Resolver) EffectiveCallsign(callsign, date string) EffectiveKey {
	alreadyResolved := false
	adif := 0
	result := callsign

	if !strings.Contains(callsign, "/") {
		return EffectiveKey{Key: result}
	}

	// A callsign listed verbatim, slash and all, needs no reduction.
	// Plenty of Antarctic and expedition calls are stored that way
	// (=LU2ERA/Z).
	if found := r.Lookup(callsign, date, MatchExact); found.Found {
		return EffectiveKey{Key: callsign, AlreadyResolved: true, Adif: found.Adif}
	}

	parts := strings.Split(callsign, "/")
	switch len(parts) - 1 {
	case 1:
		before, after := parts[0], parts[1]

		// A multi-digit suffix is a serial or year, not a location.
		if callsignToInt(after) && len(after) > 1 {
			return EffectiveKey{Key: before, AlreadyResolved: alreadyResolved, Adif: adif}
		}
		if len(before) == 0 {
			return EffectiveKey{Key: after, AlreadyResolved: alreadyResolved, Adif: adif}
		}
		if len(after) == 0 {
			return EffectiveKey{Key: before, AlreadyResolved: alreadyResolved, Adif: adif}
		}

		// Maritime and aeronautical mobile belong to no country.
		switch after {
		case "MM", "MM1", "MM2", "MM3", "AM":
			return EffectiveKey{Key: "?", AlreadyResolved: alreadyResolved, Adif: adif}
		}

		if len(after) == 1 {
			suffix := after[0]

			// --- Argentina ---------------------------------------------
			// Argentine provinces live in character 4, so LU1AAA/Z means
			// "the LU1AAA operator, transmitting from region Z" and the key
			// is LU1ZAA.  LU#Z is Antarctica, a different DXCC entity, so
			// getting this wrong moves the QSO to another country.
			//
			// This test comes first and covers the whole alphabet, which is
			// the one deliberate departure from the original engine -- there
			// the check sat below the /M and /P shortcut and used the
			// narrower location-letter set, so LU1AAA/F, /G, /I and /K lost
			// their province, and the ten companion prefixes lost Mendoza
			// and San Juan.  /W and /X are NOT taken over here:
			// AreaOK1RR.tbl carries explicit L[O-W][1-9]%%%/W and /X[A-O]
			// /X[P-Z] patterns, so the exact-match attempt above answers
			// them before this code runs.  See spec/ALGORITHM.md section 7.
			if IsArgentinePrefix(before) && isUpper(suffix) {
				if rewritten, ok := applyArgentineRegion(before, suffix); ok {
					return EffectiveKey{Key: rewritten, AlreadyResolved: alreadyResolved, Adif: adif}
				}
			}

			// /M mobile and /P portable say nothing about location.
			if suffix == 'M' || suffix == 'P' {
				return EffectiveKey{Key: before, AlreadyResolved: alreadyResolved, Adif: adif}
			}

			if isDigit(suffix) {
				// A single digit renumbers the call area.  US calls move to
				// the W district; everyone else keeps their prefix with the
				// digit swapped in.
				if isUSCall(before, true) {
					result = "W" + after
				} else if len(before) >= 3 {
					result = before[:2] + after + before[3:]
				} else {
					result = before
				}
			} else {
				if isLocationSuffixLetter(suffix) {
					// Not Argentine, so leave the callsign as it stands.
					result = callsign
				} else {
					alreadyResolved = true
					result = after
				}

				// A prefix/suffix pair may itself be a table entry, e.g.
				// VP2/E.
				probe := before
				if len(probe) > 2 {
					probe = probe[:2]
				}
				probe += "/" + after
				if found := r.Lookup(probe, date, MatchPrefix); found.Found {
					return EffectiveKey{Key: probe, AlreadyResolved: true, Adif: found.Adif}
				}
			}
		} else {
			// More than one character after the slash.
			if r.rules.IsIgnoredSuffix(after) {
				result = before
			} else if len(after) >= len(before) {
				// Whichever side is not a recognisable prefix is the
				// operator's own call; the other one says where they are.
				found := r.Lookup(before, date, MatchExactNoEquals)
				if !found.Found {
					return EffectiveKey{Key: after, AlreadyResolved: true, Adif: adif}
				}
				return EffectiveKey{Key: before, AlreadyResolved: alreadyResolved, Adif: found.Adif}
			} else {
				found := r.Lookup(after, date, MatchExactNoEquals)
				if !found.Found {
					return EffectiveKey{Key: before, AlreadyResolved: true, Adif: adif}
				}
				return EffectiveKey{Key: after, AlreadyResolved: true, Adif: found.Adif}
			}
		}

	case 2:
		before, between, after := parts[0], parts[1], parts[2]

		if len(after) == 0 {
			return EffectiveKey{Key: before, AlreadyResolved: alreadyResolved, Adif: adif}
		}
		if (charAt(after, 1) == 'M' && charAt(after, 2) == 'M') || after == "AM" {
			return EffectiveKey{Key: "?", AlreadyResolved: alreadyResolved, Adif: adif}
		}

		if len(between) > 0 && isDigit(between[0]) {
			if isUSCall(before, false) {
				// No exit here: the original fell through to the suffix
				// checks below, which can overwrite this again.
				result = "W" + between
			} else {
				rewritten := before
				// RA1AAA/2/M renumbers position 2 when it already holds a
				// digit, otherwise position 3.
				if isDigit(charAt(before, 2)) {
					if len(rewritten) >= 2 {
						rewritten = rewritten[:1] + between[:1] + rewritten[2:]
					}
				} else if len(rewritten) >= 3 {
					rewritten = rewritten[:2] + between[:1] + rewritten[3:]
				}
				return EffectiveKey{Key: rewritten, AlreadyResolved: alreadyResolved, Adif: adif}
			}
		}

		switch {
		case len(after) == 1 && isUpper(after[0]):
			probe := before + "/" + after
			if found := r.Lookup(probe, date, MatchPrefix); found.Found {
				return EffectiveKey{Key: probe, AlreadyResolved: true, Adif: found.Adif}
			}
			result = before
		case len(after) == 1 && isDigit(after[0]):
			rewritten := before
			if len(rewritten) > 2 {
				rewritten = rewritten[:2]
			}
			rewritten += after
			if found := r.Lookup(rewritten, date, MatchPrefix); found.Found {
				return EffectiveKey{Key: rewritten, AlreadyResolved: true, Adif: found.Adif}
			}
			result = before
		default:
			result = before
		}
	}

	// Three or more slashes: the callsign passes through unchanged.
	return EffectiveKey{Key: result, AlreadyResolved: alreadyResolved, Adif: adif}
}
