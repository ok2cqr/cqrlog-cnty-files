"""One DXCC table description, parsed into named fields.

Spec: spec/FORMAT.md "The 12 description fields" and "Field 9: validity
window and ADIF"; spec/ALGORITHM.md section 5 "Date validity".

Source line format, uniform across all 11000+ lines of the current files:

    mark[ mark...]|country|cont|utc|lat|long|itu|waz|adif|flag|window[=adif]

The window is 'from-to'.  Either half may be empty and defaults in; the whole
of it may be absent.  When the '=adif' suffix is missing -- 340 real lines --
it is synthesised from the adif column, so adif is never empty.
"""

from dataclasses import dataclass

DEFAULT_VALID_FROM = '1945/01/01'
DEFAULT_VALID_TO = '2050/01/01'

ALWAYS_VALID = '*'
NEVER_VALID = '!'


@dataclass
class DxccEntry:
    country: str = ''
    continent: str = ''
    utc_offset: str = ''
    latitude: str = ''
    longitude: str = ''
    itu: str = ''
    waz: str = ''
    # The adif column, i.e. the 9th field.  Usually agrees with adif, but the
    # '=' suffix wins when the two differ.
    adif_column: str = ''
    # 'R', 'D' or empty.
    flag: str = ''
    valid_from: str = ''
    valid_to: str = ''
    # The number CQRLOG actually uses.
    adif: str = ''
    # The description exactly as it appeared, minus the marks.
    raw: str = ''


def parse_description(description: str) -> DxccEntry:
    """Splits a description -- everything after the first '|' of a source
    line.  Never fails: a malformed line simply yields empty fields."""
    # Only the first ten '|'-separated segments are looked at; an eleventh
    # or later is dropped, exactly as the legacy Split did.
    segments = [''] * 10
    for i, piece in enumerate(description.split('|')):
        if i > 9:
            break
        segments[i] = piece

    entry = DxccEntry()
    entry.raw = description
    entry.country = segments[0]
    entry.continent = segments[1]
    entry.utc_offset = segments[2]
    entry.latitude = segments[3]
    entry.longitude = segments[4]
    entry.itu = segments[5]
    entry.waz = segments[6]
    entry.adif_column = segments[7]
    entry.flag = segments[8]

    window = segments[9]
    # No explicit ADIF: take the one from the column.
    if '=' not in window:
        window = window + '=' + entry.adif_column

    eq = window.find('=')

    # The first '-' before the '=' splits the two dates.  A window of the
    # form '-to' therefore has an empty 'from', which then defaults.
    dash = -1
    for i in range(eq):
        if window[i] == '-':
            dash = i
            break
    if dash == -1:
        dash = eq

    entry.valid_from = window[:dash]
    entry.valid_to = window[dash + 1:eq]
    entry.adif = window[eq + 1:]

    if entry.valid_from == '':
        entry.valid_from = DEFAULT_VALID_FROM
    if entry.valid_to == '':
        entry.valid_to = DEFAULT_VALID_TO
    return entry


def is_valid_on(entry: DxccEntry, date: str) -> bool:
    """Is the entry in force on the date?  The date is 'YYYY/MM/DD', or one
    of two sentinels: '*' always matches and '!' never does.  Comparison is
    lexicographic, which is correct for this date format and is also why a
    bare year sorts below any full date within it."""
    if date == ALWAYS_VALID:
        return True
    if date == NEVER_VALID:
        return False
    return entry.valid_from <= date <= entry.valid_to
