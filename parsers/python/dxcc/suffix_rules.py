"""The two auxiliary lists the callsign splitter consults.  Neither ever
reaches the table parser.

    Exceptions.tab   suffixes that carry no country information and should be
                     thrown away.  DL1ABC/LH is still Germany, not Norway --
                     'LH' here means lighthouse, not the LH prefix.

    Ambiguous.tbl    prefixes that cannot be resolved from the prefix alone,
                     so the caller has to ask the operator.  Loaded for
                     parity with the reference implementation, but -- like
                     there -- not yet consumed by the resolver.

Both are plain one-token-per-line files.  The legacy loaders read them with
ReadLn and store the lines verbatim, without trimming, so that is what
happens here too.
"""

import os
from typing import List

from .rtl import split_pascal_lines


def _has_no_digit(s: str) -> bool:
    for ch in s:
        if '0' <= ch <= '9':
            return False
    return True


class DxccSuffixRules:
    def __init__(self):
        self.exceptions: List[str] = []
        self.ambiguous: List[str] = []

    @staticmethod
    def _load(file_name) -> List[str]:
        if not os.path.isfile(file_name):
            return []
        with open(file_name, 'rb') as stream:
            return split_pascal_lines(stream.read().decode('latin-1'))

    def load_exceptions(self, file_name) -> None:
        self.exceptions = self._load(file_name)

    def load_ambiguous(self, file_name) -> None:
        self.ambiguous = self._load(file_name)

    def is_ignored_suffix(self, suffix: str) -> bool:
        """Should this suffix be discarded rather than treated as a location?

        Three rules, all from the legacy IsException:
          - it is listed in Exceptions.tab, or
          - it is one of the hard-coded power markers QRP, QRPP, P, or
          - it is longer than three characters and contains no digit, which
            is how free-text suffixes like /LIGHTHOUSE are caught.
        """
        if suffix in self.exceptions:
            return True
        if suffix in ('QRP', 'QRPP', 'P'):
            return True
        return _has_no_digit(suffix) and len(suffix) > 3

    def is_ambiguous_prefix(self, prefix: str) -> bool:
        """Is this prefix listed as unresolvable on its own?"""
        return prefix in self.ambiguous
