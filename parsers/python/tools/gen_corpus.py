#!/usr/bin/env python3
"""Generates a date,callsign corpus for differential verification.

The output is meant to be fed to BOTH dxcclookup CLIs (this port's and the
Pascal reference's) with --csv; diffing the two outputs is the sanctioned way
to verify the port (root README, "Writing a parser in another language").

The corpus is derived from the tables themselves, following the recipe of
docs/EQUIVALENCE.md: one synthetic callsign per mark of the expanded table
(wildcards filled deterministically), plus a +1-character and a -1-character
variant, plus a slash-suffix matrix over a deterministic sample, plus the
literal edge cases the characterisation suites use.  Crossed with a fixed
boundary-heavy date set.  No randomness anywhere: the same tree produces the
same corpus, so a diff is reproducible.

Usage:
    gen_corpus.py [--data DIR] [--dates N] [--stride N]

    --data DIR    where the OK1RR files live (default: found by walking up)
    --dates N     use only the first N dates of the set (default: all 12)
    --stride N    keep every Nth mark-derived callsign (default: 1 = all)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dxcc.limits import MAX_MARK_LENGTH  # noqa: E402
from dxcc.rtl import pascal_trim, split_pascal_lines  # noqa: E402
from dxcc.source import build_country_table  # noqa: E402

# Boundary-heavy: both sides of the 1975 and 2005 deleted-entity ends, the
# 1993 Czechoslovakia split, the OK licence gap, and a spread of ordinary
# dates.
DATES = (
    '1950/01/01', '1970/06/15', '1975/07/01', '1975/07/02',
    '1989/12/31', '1992/12/12', '1993/06/15', '1998/06/15',
    '2004/06/15', '2005/05/01', '2012/08/01', '2020/01/01',
)

# Suffixes exercising every branch of the splitter: portable/mobile, power
# markers, maritime/aeronautical mobile, digits, ignored suffixes, the
# Argentine letters (including the F G I K W set), and prefix-like suffixes.
SLASH_SUFFIXES = (
    'P', 'M', 'QRP', 'QRPP', 'MM', 'AM', 'MM1', '1', '2', '9', '12',
    'LH', 'Z', 'F', 'G', 'I', 'K', 'W', 'XA', 'XZ', 'OK2', 'PORTABLE',
)

# Literal cases from the characterisation suites and known odd shapes.
LITERALS = (
    'OK1AYY', 'OK1ABC/MM', 'OK1ABC/AM', 'OK1ABC/1/MM', 'RA1AAA/2/M',
    'VP2E/G4XYZ', 'G4XYZ/VP2E', 'F/OK1ABC', 'KL7AA/1', 'W1AW/4', 'SP2AD/1',
    'ZL1AMO/C', 'DL1ABC/LH', 'DL1ABC/F', 'DL1ABC/A', 'LU1AAA/Z', 'LU1AAA/W',
    'LU1AAA/XA', 'LU1AAA/XZ', 'LU2ERA/Z', 'LU8DBS/Z', 'LU1ZBM', 'LU1ZAB',
    'OK1A/BA0AX', 'LU/Z', 'LU1/Z', 'L/Z', '/Z', 'LU/', 'A/1', 'LU/1', 'X/',
    '//', 'K1ABC/2/M', 'W1AW/2/P', 'OK1ABC/OK2/P',
)


def find_data_dir() -> str:
    rel = os.path.join('data', 'dxcc')
    directory = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        candidate = os.path.join(directory, rel)
        if os.path.isfile(os.path.join(candidate, 'Country.tab')):
            return candidate
        directory = os.path.abspath(os.path.join(directory, '..'))
    sys.exit('gen_corpus: cannot find data/dxcc -- pass --data DIR')


def marks_of(table_text: str):
    """Every mark of the table, in file order, as the loader would store it."""
    for line in split_pascal_lines(table_text):
        bar = line.find('|')
        if bar < 1:
            continue
        for token in line[:bar][:255].split(' '):
            token = pascal_trim(token)
            if token:
                yield token[:MAX_MARK_LENGTH]


def fill_pattern(mark: str) -> str:
    """A callsign the mark should match: wildcards filled deterministically."""
    if mark.startswith('='):
        return mark[1:]
    out = []
    i = 0
    while i < len(mark):
        ch = mark[i]
        if ch == '#':
            out.append('1')
        elif ch in '%?':
            out.append('A')
        elif ch == '[':
            body_first = mark[i + 1] if i + 1 < len(mark) else ''
            out.append(body_first if body_first and body_first != ']' else 'A')
            while i < len(mark) and mark[i] != ']':
                i += 1
        else:
            out.append(ch)
        i += 1
    return ''.join(out)


def main(argv) -> int:
    data_dir = ''
    max_dates = len(DATES)
    stride = 1
    i = 0
    while i < len(argv):
        if argv[i] == '--data':
            i += 1
            data_dir = argv[i]
        elif argv[i] == '--dates':
            i += 1
            max_dates = int(argv[i])
        elif argv[i] == '--stride':
            i += 1
            stride = int(argv[i])
        else:
            sys.exit('gen_corpus: unknown argument: ' + argv[i])
        i += 1
    if not data_dir:
        data_dir = find_data_dir()

    table = build_country_table(data_dir, expand=True)

    callsigns = set(LITERALS)
    for index, mark in enumerate(marks_of(table)):
        if mark.startswith('%'):
            continue  # unreachable originals; their expansions are covered
        if stride > 1 and index % stride != 0:
            continue
        base = fill_pattern(mark)
        if not base:
            continue
        callsigns.add(base)
        callsigns.add(base + 'A')
        if len(base) > 1:
            callsigns.add(base[:-1])
        # The slash matrix over a deterministic sample: every 20th mark.
        if index % 20 == 0 and '/' not in base:
            for suffix in SLASH_SUFFIXES:
                callsigns.add(base + '/' + suffix)

    dates = DATES[:max_dates]
    out = sys.stdout
    for callsign in sorted(callsigns):
        # A comma inside a callsign would split the CSV row; none occur.
        for date in dates:
            out.write('%s,%s\n' % (date, callsign))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
