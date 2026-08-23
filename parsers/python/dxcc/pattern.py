"""Matching a callsign against a DXCC table pattern.

Spec: spec/ALGORITHM.md sections 3 "Matching a mark against a callsign" and
4 "Choosing the winner".  Pattern syntax, as the country files use it:

    literal   matches itself
    #         one digit
    %  ?      any one character
    [ABC]     one of the listed characters
    [A-C]     one character in the range; ranges and literals may be mixed,
              e.g. [A-LRSTYZ], and a '-' with nothing usable before it is
              simply a literal '-'
    =...      the rest must equal the whole callsign, not merely prefix it

A pattern shorter than the callsign still matches -- that is what makes
prefix resolution work.  A pattern longer than the callsign never does.

Everything here is a pure function over its arguments.
"""

EXACT_MARKER = '='
METACHARACTERS = frozenset('[]#%?')


def matches_char_class(pattern: str, class_start: int, c: str) -> bool:
    """Does c satisfy the character class starting at pattern[class_start]
    (which must be the '[')?"""
    result = False
    length = len(pattern)
    # Start just past the '['; the bracket itself is not part of the set.
    i = class_start + 1
    # Nothing has been seen yet, so a leading '-' has no lower bound to pair
    # with.  '\xff' makes that comparison fail rather than match everything.
    previous = '\xff'
    while (not result) and i < length and pattern[i] != ']':
        if pattern[i] == '-':
            # A range: the character before the '-' is the lower bound, the
            # one after it the upper.
            i += 1
            if i >= length:
                break
            if previous <= c <= pattern[i]:
                result = True
        elif c == pattern[i]:
            result = True
        previous = pattern[i]
        i += 1
    return result


def pattern_matches(pattern: str, callsign: str) -> bool:
    """Does Callsign satisfy Pattern?"""
    pat_len = len(pattern)
    call_len = len(callsign)

    # '=' means equality, not prefix.
    if pat_len > 0 and pattern[0] == EXACT_MARKER:
        return pattern[1:] == callsign

    p = 0
    c = 0
    while p < pat_len:
        # The pattern still has characters to place but the callsign has run
        # out.
        if c >= call_len:
            return False

        ch = pattern[p]
        if ch == '#':
            if not '0' <= callsign[c] <= '9':
                return False
        elif ch == '%' or ch == '?':
            pass  # any single character
        elif ch == '[':
            if not matches_char_class(pattern, p, callsign[c]):
                return False
            # Skip to the closing bracket.  Note the bound: this loop stops
            # one short of the last character (Pascal 'P < PatLen'), while
            # the equivalent skip in pattern_length runs one further -- the
            # two shapes are not the same and both are kept.
            while p < pat_len - 1 and pattern[p] != ']':
                p += 1
        else:
            if ch != callsign[c]:
                return False

        p += 1
        c += 1

    # The pattern is exhausted; whatever is left of the callsign is free.
    return True


def pattern_length(pattern: str) -> int:
    """How many callsign characters the pattern consumes: a whole [...] class
    counts as one, and a leading '=' as none.  This is the length two
    candidate patterns are ranked by."""
    result = 0
    length = len(pattern)
    p = 0
    if length > 0 and pattern[0] == EXACT_MARKER:
        p = 1
    while p < length:
        if pattern[p] == '[':
            while p < length and pattern[p] != ']':
                p += 1
        p += 1
        result += 1
    return result


def _compare_specificity(a: str, b: str) -> int:
    """Compares one position of two patterns: a literal is more specific than
    a metacharacter, and two metacharacters are not ranked against each
    other.  Returns +1 if the first is the more specific, -1 if the second
    is, 0 if neither."""
    a_meta = a in METACHARACTERS
    b_meta = b in METACHARACTERS
    if a_meta and not b_meta:
        return -1
    if (not a_meta) and b_meta:
        return 1
    return 0


def _legacy_char_at(s: str, index: int) -> str:
    """Reads a pattern the way the legacy code indexed a shortstring, where
    position 0 is the length byte rather than a character.  is_more_specific
    starts its walk at 0, so the first thing it compares is the two patterns'
    lengths reinterpreted as characters.  index >= 1 is the Pascal S[index],
    i.e. Python s[index - 1]."""
    if index == 0:
        return chr(len(s))
    return s[index - 1]


def is_more_specific(new_pattern: str, old_pattern: str) -> bool:
    """Is new_pattern a more specific description than old_pattern?  Only
    used to break a tie between two patterns of equal pattern_length."""
    if new_pattern[:1] == EXACT_MARKER and old_pattern[:1] != EXACT_MARKER:
        return True

    verdict = 0
    new_len = len(new_pattern)
    old_len = len(old_pattern)

    # Two deliberate oddities, both inherited from znacmech.pas:853-866 and
    # both preserved because they can change which country a callsign
    # resolves to:
    #
    #   - the walk starts at index 0, so the first comparison is between the
    #     two length bytes reinterpreted as characters.  A pattern of length
    #     35 therefore looks like '#' and one of length 37 like '%'.  Both
    #     are metacharacters, so the effect is limited to length pairs where
    #     exactly one side lands on 35, 37, 63, 91 or 93 -- but it is not
    #     nothing.
    #
    #   - the loop stops at Length-1, so the final character of either
    #     pattern is never examined.
    #
    # Fixing either would be a behaviour change; see spec/ALGORITHM.md
    # section 4 "The specificity walk is off by one at both ends".
    n = 0
    o = 0
    while verdict == 0 and n < new_len and o < old_len:
        verdict = _compare_specificity(_legacy_char_at(new_pattern, n),
                                       _legacy_char_at(old_pattern, o))
        if _legacy_char_at(new_pattern, n) == '[':
            while n < new_len and _legacy_char_at(new_pattern, n) != ']':
                n += 1
        if _legacy_char_at(old_pattern, o) == '[':
            while o < old_len and _legacy_char_at(old_pattern, o) != ']':
                o += 1
        n += 1
        o += 1

    return verdict == 1
