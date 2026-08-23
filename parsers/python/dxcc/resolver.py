"""Reducing a callsign to something the table can be looked up with.

Spec: spec/ALGORITHM.md sections 6 "Resolving a callsign" and 7 "Argentina".

A callsign that went on the air rarely matches the tables directly:
DL1ABC/P, OK1ABC/OK2, KL7AA/1, LU1AAA/Z all have to be reduced to a key
first, and the rules for doing so are a pile of special cases accumulated
over decades.  The port keeps them, with one deliberate exception documented
under "Argentina" below.

Lookup order matches the original: deleted entities first, then valid ones.
"""

from dataclasses import dataclass, field
from typing import Optional, Tuple

from .entry import DxccEntry
from .rtl import ascii_upper, try_pascal_int32
from .suffix_rules import DxccSuffixRules
from .table import DxccTable, MatchMode

# Argentina and its companion prefixes.  All of them carry the province in
# the fourth character of the callsign.
ARGENTINE_PREFIXES = ('LU', 'LW', 'AY', 'AZ', 'LO', 'LP', 'LQ', 'LR', 'LS', 'LT', 'LV')

# Suffix letters the original treats as "operating from that place" rather
# than as a region marker.  F, G, I, K and W are absent from the original set
# because they are major DXCC prefixes in their own right -- F=France,
# G=England, I=Italy, W/K=United States -- so DL1ABC/F really does mean
# France.  See the Argentina note in effective_callsign.
LOCATION_SUFFIX_LETTERS = frozenset('ABCDE' 'H' 'J' 'LMNOPQRSTUV' 'XYZ')


@dataclass
class LookupResult:
    found: bool = False
    deleted: bool = False
    adif: int = 0
    entry: DxccEntry = field(default_factory=DxccEntry)


@dataclass
class EffectiveKey:
    """The result of effective_callsign.

    already_resolved reports the original's UzNasel: the reduction itself
    established the answer and the caller should not keep searching.  adif
    carries the side-effect ADIF the original produced along the way.  A key
    of '?' means maritime or aeronautical mobile -- no country.
    """
    key: str
    already_resolved: bool = False
    adif: int = 0


def _callsign_to_int(s: str) -> Optional[int]:
    """try_pascal_int32, except that a leading 'X' is not read as hexadecimal
    -- XE1 is a Mexican prefix, not a number."""
    upper = ascii_upper(s)
    if upper[:1] == 'X':
        return None
    return try_pascal_int32(upper)


def _char_at(s: str, index: int) -> str:
    """Pascal S[index] with a NUL for anything out of range; index is
    1-based, as in the original."""
    if 1 <= index <= len(s):
        return s[index - 1]
    return '\x00'


def _apply_argentine_region(prefix: str, region: str) -> Tuple[bool, str]:
    """Places the Argentine province letter in slot 4.  The original wrote
    Prefix[4] unconditionally, which corrupts memory for anything shorter
    than four characters; here a three-character prefix simply grows into the
    slot and anything shorter is left alone."""
    if len(prefix) >= 4:
        return True, prefix[:3] + region + prefix[4:]
    if len(prefix) == 3:
        return True, prefix + region
    return False, prefix


class DxccResolver:
    def __init__(self, valid: Optional[DxccTable], deleted: Optional[DxccTable],
                 rules: DxccSuffixRules):
        # The resolver does not own any of these.
        self._valid = valid
        self._deleted = deleted
        self._rules = rules

    @staticmethod
    def is_argentine_prefix(prefix: str) -> bool:
        """True for the prefixes that encode a province in character 4."""
        for candidate in ARGENTINE_PREFIXES:
            if prefix[:len(candidate)] == candidate:
                return True
        return False

    def lookup(self, callsign: str, date: str,
               mode: MatchMode = MatchMode.PREFIX) -> LookupResult:
        """The deleted-then-valid search the whole layer is built on."""
        result = LookupResult()

        # Deleted entities are consulted first, exactly as in the original.
        if self._deleted is not None:
            index = self._deleted.find(callsign, date, mode)
            if index >= 0:
                result.found = True
                result.deleted = True
                result.entry = self._deleted.entry(index)
                result.adif = try_pascal_int32(result.entry.adif) or 0
                return result

        if self._valid is not None:
            index = self._valid.find(callsign, date, mode)
            if index >= 0:
                result.found = True
                result.entry = self._valid.entry(index)
                result.adif = try_pascal_int32(result.entry.adif) or 0

        return result

    def effective_callsign(self, callsign: str, date: str) -> EffectiveKey:
        """Reduces the callsign to the key the tables should be searched
        with.  Every table probe below passes the date, so this stage is
        date-sensitive throughout."""
        already_resolved = False
        adif = 0
        result = callsign

        if '/' not in callsign:
            return EffectiveKey(result, already_resolved, adif)

        # A callsign listed verbatim, slash and all, needs no reduction.
        # Plenty of Antarctic and expedition calls are stored that way
        # (=LU2ERA/Z).
        found = self.lookup(callsign, date, MatchMode.EXACT)
        if found.found:
            return EffectiveKey(callsign, True, found.adif)

        parts = callsign.split('/')
        slash_count = len(parts) - 1

        if slash_count == 1:
            before, after = parts[0], parts[1]

            # A multi-digit suffix is a serial or year, not a location.
            if _callsign_to_int(after) is not None and len(after) > 1:
                return EffectiveKey(before, already_resolved, adif)

            if len(before) == 0:
                return EffectiveKey(after, already_resolved, adif)
            if len(after) == 0:
                return EffectiveKey(before, already_resolved, adif)

            # Maritime and aeronautical mobile belong to no country.
            if after in ('MM', 'MM1', 'MM2', 'MM3', 'AM'):
                return EffectiveKey('?', already_resolved, adif)

            if len(after) == 1:
                suffix = after[0]

                # --- Argentina -----------------------------------------
                # Argentine provinces live in character 4, so LU1AAA/Z means
                # "the LU1AAA operator, transmitting from region Z" and the
                # key is LU1ZAA.  LU#Z is Antarctica, a different DXCC
                # entity, so getting this wrong moves the QSO to another
                # country.
                #
                # This test comes first and covers the whole alphabet, which
                # is the one deliberate departure from the original engine --
                # there the check sat below the /M and /P shortcut and used
                # the narrower LOCATION_SUFFIX_LETTERS set, so LU1AAA/F, /G,
                # /I and /K lost their province, and the ten companion
                # prefixes lost Mendoza and San Juan.  /W and /X are NOT
                # taken over here: AreaOK1RR.tbl carries explicit
                # L[O-W][1-9]%%%/W and /X[A-O] /X[P-Z] patterns, so the
                # exact-match attempt above answers them before this code
                # runs.  See spec/ALGORITHM.md section 7.
                if self.is_argentine_prefix(before) and 'A' <= suffix <= 'Z':
                    ok, rewritten = _apply_argentine_region(before, suffix)
                    if ok:
                        return EffectiveKey(rewritten, already_resolved, adif)

                # /M mobile and /P portable say nothing about location.
                if suffix == 'M' or suffix == 'P':
                    return EffectiveKey(before, already_resolved, adif)

                if '0' <= suffix <= '9':
                    # A single digit renumbers the call area.  US calls move
                    # to the W district; everyone else keeps their prefix
                    # with the digit swapped in.
                    if (_char_at(before, 1) == 'A' and 'A' <= _char_at(before, 2) <= 'L') \
                            or _char_at(before, 1) in ('K', 'W', 'N'):
                        result = 'W' + after
                    else:
                        if len(before) >= 3:
                            result = before[:2] + suffix + before[3:]
                        else:
                            result = before
                else:
                    if suffix in LOCATION_SUFFIX_LETTERS:
                        # Not Argentine, so leave the callsign as it stands.
                        result = callsign
                    else:
                        already_resolved = True
                        result = after

                    # A prefix/suffix pair may itself be a table entry,
                    # e.g. VP2/E.
                    probe = before[:2] + '/' + after
                    found = self.lookup(probe, date)
                    if found.found:
                        return EffectiveKey(probe, True, found.adif)
            else:
                # More than one character after the slash.
                if self._rules.is_ignored_suffix(after):
                    result = before
                else:
                    # Whichever side is not a recognisable prefix is the
                    # operator's own call; the other one says where they are.
                    if len(after) >= len(before):
                        found = self.lookup(before, date, MatchMode.EXACT_NO_EQUALS)
                        if not found.found:
                            return EffectiveKey(after, True, adif)
                        return EffectiveKey(before, already_resolved, found.adif)
                    else:
                        found = self.lookup(after, date, MatchMode.EXACT_NO_EQUALS)
                        if not found.found:
                            return EffectiveKey(before, True, adif)
                        return EffectiveKey(after, True, found.adif)

        elif slash_count == 2:
            before, between, after = parts[0], parts[1], parts[2]

            if len(after) == 0:
                return EffectiveKey(before, already_resolved, adif)

            if (_char_at(after, 1) == 'M' and _char_at(after, 2) == 'M') or after == 'AM':
                return EffectiveKey('?', already_resolved, adif)

            if len(between) > 0 and '0' <= between[0] <= '9':
                if (_char_at(before, 1) == 'A' and 'A' <= _char_at(before, 2) <= 'L') \
                        or _char_at(before, 1) in ('K', 'W'):
                    # No exit here: the original fell through to the suffix
                    # checks below, which can overwrite this again.
                    result = 'W' + between
                else:
                    rewritten = before
                    # RA1AAA/2/M renumbers position 2 when it already holds a
                    # digit, otherwise position 3.
                    if '0' <= _char_at(before, 2) <= '9':
                        if len(rewritten) >= 2:
                            rewritten = rewritten[:1] + between[0] + rewritten[2:]
                    elif len(rewritten) >= 3:
                        rewritten = rewritten[:2] + between[0] + rewritten[3:]
                    return EffectiveKey(rewritten, already_resolved, adif)

            if len(after) == 1 and 'A' <= after <= 'Z':
                probe = before + '/' + after
                found = self.lookup(probe, date)
                if found.found:
                    return EffectiveKey(probe, True, found.adif)
                result = before
            elif len(after) == 1 and '0' <= after <= '9':
                rewritten = before[:2] + after
                found = self.lookup(rewritten, date)
                if found.found:
                    return EffectiveKey(rewritten, True, found.adif)
                result = before
            else:
                result = before

        # Three or more slashes: the callsign passes through unchanged.
        return EffectiveKey(result, already_resolved, adif)
