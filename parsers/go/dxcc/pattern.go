package dxcc

// Matching a callsign against a DXCC table pattern.
//
// Spec: spec/ALGORITHM.md sections 3 "Matching a mark against a callsign"
// and 4 "Choosing the winner".  Pattern syntax, as the country files use it:
//
//	literal   matches itself
//	#         one digit
//	%  ?      any one character
//	[ABC]     one of the listed characters
//	[A-C]     one character in the range; ranges and literals may be mixed,
//	          e.g. [A-LRSTYZ], and a '-' with nothing usable before it is
//	          simply a literal '-'
//	=...      the rest must equal the whole callsign, not merely prefix it
//
// A pattern shorter than the callsign still matches -- that is what makes
// prefix resolution work.  A pattern longer than the callsign never does.

// ExactMarker is the leading byte of an exact-match mark.
const ExactMarker = '='

func isMetacharacter(c byte) bool {
	return c == '[' || c == ']' || c == '#' || c == '%' || c == '?'
}

func hasMetacharacter(s string) bool {
	for i := 0; i < len(s); i++ {
		if isMetacharacter(s[i]) {
			return true
		}
	}
	return false
}

// MatchesCharClass reports whether c satisfies the character class starting
// at pattern[classStart], which must be the '['.
func MatchesCharClass(pattern string, classStart int, c byte) bool {
	result := false
	length := len(pattern)
	// Start just past the '['; the bracket itself is not part of the set.
	i := classStart + 1
	// Nothing has been seen yet, so a leading '-' has no lower bound to pair
	// with.  0xFF makes that comparison fail rather than match everything.
	var previous byte = 0xFF
	for !result && i < length && pattern[i] != ']' {
		if pattern[i] == '-' {
			// A range: the byte before the '-' is the lower bound, the one
			// after it the upper.
			i++
			if i >= length {
				break
			}
			if previous <= c && c <= pattern[i] {
				result = true
			}
		} else if c == pattern[i] {
			result = true
		}
		previous = pattern[i]
		i++
	}
	return result
}

// PatternMatches reports whether callsign satisfies pattern, in prefix
// semantics (an '=' pattern demands equality).
func PatternMatches(pattern, callsign string) bool {
	patLen := len(pattern)
	callLen := len(callsign)

	if patLen > 0 && pattern[0] == ExactMarker {
		return pattern[1:] == callsign
	}

	c := 0
	for p := 0; p < patLen; p++ {
		// The pattern still has characters to place but the callsign has
		// run out.
		if c >= callLen {
			return false
		}
		switch ch := pattern[p]; ch {
		case '#':
			if callsign[c] < '0' || callsign[c] > '9' {
				return false
			}
		case '%', '?':
			// any single character
		case '[':
			if !MatchesCharClass(pattern, p, callsign[c]) {
				return false
			}
			// Skip to the closing bracket.  Note the bound: this loop stops
			// one short of the last character (Pascal 'P < PatLen'), while
			// the equivalent skip in PatternLength runs one further -- the
			// two shapes are not the same and both are kept.
			for p < patLen-1 && pattern[p] != ']' {
				p++
			}
		default:
			if ch != callsign[c] {
				return false
			}
		}
		c++
	}
	// The pattern is exhausted; whatever is left of the callsign is free.
	return true
}

// PatternLength is how many callsign characters the pattern consumes: a
// whole [...] class counts as one, and a leading '=' as none.  This is the
// length two candidate patterns are ranked by.
func PatternLength(pattern string) int {
	result := 0
	length := len(pattern)
	p := 0
	if length > 0 && pattern[0] == ExactMarker {
		p = 1
	}
	for p < length {
		if pattern[p] == '[' {
			for p < length && pattern[p] != ']' {
				p++
			}
		}
		p++
		result++
	}
	return result
}

// compareSpecificity compares one position of two patterns: a literal is
// more specific than a metacharacter, and two metacharacters are not ranked
// against each other.  +1 if a is the more specific, -1 if b is, 0 if
// neither.
func compareSpecificity(a, b byte) int {
	aMeta := isMetacharacter(a)
	bMeta := isMetacharacter(b)
	if aMeta && !bMeta {
		return -1
	}
	if !aMeta && bMeta {
		return 1
	}
	return 0
}

// legacyCharAt reads a pattern the way the legacy code indexed a
// shortstring, where position 0 is the length byte rather than a character.
// IsMoreSpecific starts its walk at 0, so the first thing it compares is the
// two patterns' lengths reinterpreted as characters.  index >= 1 is the
// Pascal S[index], i.e. s[index-1].
func legacyCharAt(s string, index int) byte {
	if index == 0 {
		// A shortstring cannot be longer than 255; a longer Go string (only
		// reachable by calling this directly -- stored marks are cut to 40)
		// gets a length byte that is no metacharacter.
		if len(s) > 255 {
			return 0
		}
		return byte(len(s))
	}
	return s[index-1]
}

// IsMoreSpecific reports whether newPattern is a more specific description
// than oldPattern.  Only used to break a tie between two patterns of equal
// PatternLength.
func IsMoreSpecific(newPattern, oldPattern string) bool {
	newExact := len(newPattern) > 0 && newPattern[0] == ExactMarker
	oldExact := len(oldPattern) > 0 && oldPattern[0] == ExactMarker
	if newExact && !oldExact {
		return true
	}

	verdict := 0
	newLen := len(newPattern)
	oldLen := len(oldPattern)

	// Two deliberate oddities, both inherited from znacmech.pas:853-866 and
	// both preserved because they can change which country a callsign
	// resolves to:
	//
	//   - the walk starts at index 0, so the first comparison is between the
	//     two length bytes reinterpreted as characters.  A pattern of length
	//     35 therefore looks like '#' and one of length 37 like '%'.
	//
	//   - the loop stops at Length-1, so the final character of either
	//     pattern is never examined.
	//
	// See spec/ALGORITHM.md section 4 "The specificity walk is off by one at
	// both ends".
	n, o := 0, 0
	for verdict == 0 && n < newLen && o < oldLen {
		verdict = compareSpecificity(legacyCharAt(newPattern, n), legacyCharAt(oldPattern, o))
		if legacyCharAt(newPattern, n) == '[' {
			for n < newLen && legacyCharAt(newPattern, n) != ']' {
				n++
			}
		}
		if legacyCharAt(oldPattern, o) == '[' {
			for o < oldLen && legacyCharAt(oldPattern, o) != ']' {
				o++
			}
		}
		n++
		o++
	}
	return verdict == 1
}
