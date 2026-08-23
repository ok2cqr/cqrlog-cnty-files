"""The interface the characterisation tests are written against.

The Pascal suite drives its engine through IDxccTable, an indirection kept
from the era when every assertion ran against two engines at once and the
answers were compared.  This adapter is the Python half of the same seam: it
wraps a DxccTable behind the identical surface -- count / find / pattern /
numeric field access / is_valid_on -- so the whole suite could be pointed at
yet another implementation by swapping what the adapter wraps.

The field accessor is by NUMBER, not name, for exactly that reason.
"""

from dxcc.entry import DEFAULT_VALID_FROM, DEFAULT_VALID_TO  # noqa: F401  (re-exported for tests)
from dxcc.limits import MAX_MARK_LENGTH
from dxcc.table import DxccTable, MatchMode  # noqa: F401  (MatchMode re-exported)

# Field numbers accepted by TableAdapter.field.  These are the legacy
# c_pop_* constants; the names here say what the data actually is.
FLD_COUNTRY = 0
FLD_CONTINENT = 1
FLD_UTC_OFFSET = 2
FLD_LATITUDE = 3
FLD_LONGITUDE = 4
FLD_ITU = 5
FLD_WAZ = 6
FLD_ADIF_COL = 7   # ADIF from the 9th column of the source line
FLD_FLAG = 8       # 'R', 'D' or empty
FLD_VALID_FROM = 9
FLD_VALID_TO = 10
FLD_ADIF = 11      # ADIF after '=' -- this is the one CQRLOG reads

FLD_FIRST = 0
FLD_LAST = 11

# Returned by the legacy engine for an out-of-range index.
OUT_OF_RANGE_MARKER = 'XXXXXXXX'

_FIELD_GETTERS = {
    FLD_COUNTRY: lambda e: e.country,
    FLD_CONTINENT: lambda e: e.continent,
    FLD_UTC_OFFSET: lambda e: e.utc_offset,
    FLD_LATITUDE: lambda e: e.latitude,
    FLD_LONGITUDE: lambda e: e.longitude,
    FLD_ITU: lambda e: e.itu,
    FLD_WAZ: lambda e: e.waz,
    FLD_ADIF_COL: lambda e: e.adif_column,
    FLD_FLAG: lambda e: e.flag,
    FLD_VALID_FROM: lambda e: e.valid_from,
    FLD_VALID_TO: lambda e: e.valid_to,
    FLD_ADIF: lambda e: e.adif,
}


class TableAdapter:
    def __init__(self, table: DxccTable):
        self.table = table

    @classmethod
    def from_text(cls, text: str) -> 'TableAdapter':
        table = DxccTable()
        table.load_from_string(text)
        return cls(table)

    @classmethod
    def from_file(cls, file_name) -> 'TableAdapter':
        table = DxccTable()
        table.load_from_file(file_name)
        return cls(table)

    def count(self) -> int:
        return self.table.count

    def find(self, callsign: str, date: str, mode: MatchMode) -> int:
        # The legacy entry point took a string[40] by reference, so an
        # over-long callsign was cut before the search ever saw it.  Same
        # here, explicitly -- and only here: the library's DxccTable.find
        # does not truncate, exactly as the Pascal TDxccTable.Find does not.
        return self.table.find(callsign[:MAX_MARK_LENGTH], date, mode)

    def pattern(self, index: int) -> str:
        return self.table.pattern(index)

    def field(self, index: int, field_no: int) -> str:
        if index < 0 or index >= self.table.count:
            return OUT_OF_RANGE_MARKER
        getter = _FIELD_GETTERS.get(field_no)
        if getter is None:
            return OUT_OF_RANGE_MARKER
        return getter(self.table.entry(index))

    def is_valid_on(self, index: int, date: str) -> bool:
        return self.table.is_valid_on(index, date)
