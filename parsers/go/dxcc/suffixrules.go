package dxcc

// The two auxiliary lists the callsign splitter consults.  Neither ever
// reaches the table parser.
//
//	Exceptions.tab   suffixes that carry no country information and should
//	                 be thrown away.  DL1ABC/LH is still Germany, not Norway
//	                 -- 'LH' here means lighthouse, not the LH prefix.
//
//	Ambiguous.tbl    prefixes that cannot be resolved from the prefix alone.
//	                 Loaded for parity with the reference implementation,
//	                 but -- like there -- not yet consumed by the resolver.
//
// Both are plain one-token-per-line files.  The legacy loaders read them
// with ReadLn and store the lines verbatim, without trimming, so that is
// what happens here too.

import (
	"io/fs"
	"os"
)

// SuffixRules holds Exceptions.tab and Ambiguous.tbl.  Immutable once
// loaded.
type SuffixRules struct {
	Exceptions []string
	Ambiguous  []string
}

// NewSuffixRules builds the rules from the two files' contents.
func NewSuffixRules(exceptions, ambiguous string) *SuffixRules {
	return &SuffixRules{
		Exceptions: splitPascalLines(exceptions),
		Ambiguous:  splitPascalLines(ambiguous),
	}
}

// readOptional returns a file's content, or "" when it cannot be read -- a
// missing rules file means an empty list, as in the legacy loader.
func readOptional(fsys fs.FS, name string) string {
	data, err := fs.ReadFile(fsys, name)
	if err != nil {
		return ""
	}
	return string(data)
}

// LoadSuffixRules reads Exceptions.tab and Ambiguous.tbl from fsys (rooted
// at the data/dxcc directory).  Missing files yield empty lists.
func LoadSuffixRules(fsys fs.FS) *SuffixRules {
	return NewSuffixRules(readOptional(fsys, ExceptionsFileName), readOptional(fsys, AmbiguousFileName))
}

// LoadSuffixRulesFiles reads the two lists from explicit paths.
func LoadSuffixRulesFiles(exceptionsFile, ambiguousFile string) *SuffixRules {
	read := func(name string) string {
		data, err := os.ReadFile(name)
		if err != nil {
			return ""
		}
		return string(data)
	}
	return NewSuffixRules(read(exceptionsFile), read(ambiguousFile))
}

func contains(list []string, s string) bool {
	for _, item := range list {
		if item == s {
			return true
		}
	}
	return false
}

func hasNoDigit(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] >= '0' && s[i] <= '9' {
			return false
		}
	}
	return true
}

// IsIgnoredSuffix reports whether this suffix should be discarded rather
// than treated as a location.  Three rules, all from the legacy IsException:
// it is listed in Exceptions.tab; or it is one of the hard-coded power
// markers QRP, QRPP, P; or it is longer than three characters and contains
// no digit, which is how free-text suffixes like /LIGHTHOUSE are caught.
func (r *SuffixRules) IsIgnoredSuffix(suffix string) bool {
	if contains(r.Exceptions, suffix) {
		return true
	}
	switch suffix {
	case "QRP", "QRPP", "P":
		return true
	}
	return hasNoDigit(suffix) && len(suffix) > 3
}

// IsAmbiguousPrefix reports whether this prefix is listed as unresolvable
// on its own.
func (r *SuffixRules) IsAmbiguousPrefix(prefix string) bool {
	return contains(r.Ambiguous, prefix)
}
