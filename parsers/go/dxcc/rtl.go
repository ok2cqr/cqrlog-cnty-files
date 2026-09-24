package dxcc

// Free Pascal RTL semantics the engine observably depends on.
//
// The Pascal reference leans on four RTL routines whose Go "equivalents"
// quietly differ.  Each helper here reproduces the FPC behaviour exactly,
// and each difference is observable through the engine's public surface:
//
//	pascalTrim        Trim strips every byte <= ' ' (0x00-0x20), not just
//	                  Unicode whitespace as strings.TrimSpace does.
//	asciiUpper        FPC UpperCase maps 'a'..'z' only; strings.ToUpper also
//	                  maps non-ASCII letters and re-encodes invalid UTF-8.
//	tryPascalInt32    FPC Val/TryStrToInt accepts '$', '0x'/'0X', 'x'/'X' hex,
//	                  '&' octal and '%' binary prefixes, no whitespace, and
//	                  fails on 32-bit overflow.  strconv.Atoi does none of it.
//	splitPascalLines  TStrings line splitting: CR, LF and CRLF all break, a
//	                  final fragment without a terminator is kept, and a
//	                  trailing terminator does not create an empty last line.

import "math"

func pascalTrim(s string) string {
	start, end := 0, len(s)
	for start < end && s[start] <= ' ' {
		start++
	}
	for end > start && s[end-1] <= ' ' {
		end--
	}
	return s[start:end]
}

func asciiUpper(s string) string {
	for i := 0; i < len(s); i++ {
		if s[i] >= 'a' && s[i] <= 'z' {
			b := []byte(s)
			for j := i; j < len(b); j++ {
				if b[j] >= 'a' && b[j] <= 'z' {
					b[j] -= 0x20
				}
			}
			return string(b)
		}
	}
	return s
}

func digitValue(c byte, base int) (int, bool) {
	var v int
	switch {
	case c >= '0' && c <= '9':
		v = int(c - '0')
	case base == 16 && c >= 'a' && c <= 'f':
		v = int(c-'a') + 10
	case base == 16 && c >= 'A' && c <= 'F':
		v = int(c-'A') + 10
	default:
		return 0, false
	}
	if v >= base {
		return 0, false
	}
	return v, true
}

// tryPascalInt32 is FPC TryStrToInt for a 32-bit Integer.
func tryPascalInt32(s string) (int32, bool) {
	if s == "" {
		return 0, false
	}
	i := 0
	negative := false
	if s[0] == '+' || s[0] == '-' {
		negative = s[0] == '-'
		i = 1
	}
	rest := s[i:]
	if rest == "" {
		return 0, false
	}
	base := 10
	digits := rest
	switch {
	case rest[0] == '$':
		base, digits = 16, rest[1:]
	case len(rest) >= 2 && (rest[:2] == "0x" || rest[:2] == "0X"):
		base, digits = 16, rest[2:]
	case rest[0] == 'x' || rest[0] == 'X':
		base, digits = 16, rest[1:]
	case rest[0] == '&':
		base, digits = 8, rest[1:]
	case rest[0] == '%':
		base, digits = 2, rest[1:]
	}
	if digits == "" {
		return 0, false
	}
	var value int64
	for j := 0; j < len(digits); j++ {
		d, ok := digitValue(digits[j], base)
		if !ok {
			return 0, false
		}
		value = value*int64(base) + int64(d)
		// Past the int32 range already; stop before int64 can overflow.
		if value > math.MaxInt32+1 {
			return 0, false
		}
	}
	if negative {
		value = -value
	}
	if value < math.MinInt32 || value > math.MaxInt32 {
		return 0, false
	}
	return int32(value), true
}

func splitPascalLines(text string) []string {
	var lines []string
	start := 0
	n := len(text)
	for i := 0; i < n; i++ {
		c := text[i]
		if c == '\n' || c == '\r' {
			lines = append(lines, text[start:i])
			if c == '\r' && i+1 < n && text[i+1] == '\n' {
				i++
			}
			start = i + 1
		}
	}
	if start < n {
		lines = append(lines, text[start:])
	}
	return lines
}
