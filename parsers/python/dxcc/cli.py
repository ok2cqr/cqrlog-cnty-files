"""Resolves callsigns to DXCC entities from the command line.

A transcription of parsers/pascal/tools/dxcclookup.lpr, output-compatible
character for character: the sanctioned way to verify this port is to run the
same input through both CLIs and diff the results, so every label, column
width, quoting rule and exit code below matches the Pascal tool.

It follows the same path CQRLOG's id_country does: split the callsign into
the key a table can be probed with, look that key up in the deleted table
first and then the valid one, and read the fields off the entry that won.

Usage:
    dxcclookup --call OK1AYY [--date YYYY-MM-DD] [--explain]
    dxcclookup --csv <file>            columns: date,callsign (header ignored)
    dxcclookup --dump-tables <dir>     write the merged tables and stop

    --data <dir>       where the OK1RR files live (default: ../../data/dxcc)
    --variant plain    use the unexpanded country.tab (default: expanded)

--dump-tables exists so the in-memory merge can be checked against
tools/build-tables.sh and the Pascal dxcclookup: all three must agree byte
for byte.

One known deviation: when data/dxcc is found but incomplete, the Pascal tool
dies with an unhandled EInOutError (exit 217); this one prints the same
missing-file complaint through fail() and exits 2.
"""

import os
import sys
import time
from dataclasses import dataclass, field
from typing import List, Optional

from .entry import DxccEntry
from .resolver import DxccResolver
from .rtl import ascii_upper, pascal_trim, split_pascal_lines
from .source import (AMBIGUOUS_FILE_NAME, EXCEPTIONS_FILE_NAME,
                     build_country_table, build_deleted_table, source_path)
from .suffix_rules import DxccSuffixRules
from .table import DxccTable, MatchMode


def _out(s: str) -> None:
    sys.stdout.buffer.write((s + '\n').encode('latin-1'))


def _err(s: str) -> None:
    sys.stderr.buffer.write((s + '\n').encode('latin-1'))


class _Exit(Exception):
    def __init__(self, code: int):
        self.code = code


def _fail(msg: str) -> None:
    _err('dxcclookup: ' + msg)
    raise _Exit(2)


def _usage() -> None:
    _out('usage:')
    _out('  dxcclookup --call SIGN [--date YYYY-MM-DD] [--explain]')
    _out('  dxcclookup --csv FILE')
    _out('  dxcclookup --dump-tables DIR')
    _out('options:')
    _out('  --data DIR        directory holding the OK1RR files')
    _out('  --variant plain|expanded   which country.tab to build')
    raise _Exit(0)


def _csv_quote(s: str) -> str:
    """RFC 4180 quoting -- country names contain commas ("Czech Republic,
    Bohemia"), so unquoted output would not be readable as CSV."""
    if ',' in s or '"' in s:
        return '"' + s.replace('"', '""') + '"'
    return s


def _normalise_date(s: str) -> str:
    """CQRLOG stores dates as YYYY/MM/DD; accept the ISO form people actually
    type and convert."""
    result = s.replace('-', '/')
    if len(result) != 10 or result[4] != '/' or result[7] != '/':
        _fail('date must be YYYY-MM-DD, got: ' + s)
    return result


def _find_data_dir() -> str:
    """The data directory is found relative to the script so the tool works
    from a checkout without arguments."""
    rel = os.path.join('data', 'dxcc') + os.sep
    directory = os.path.dirname(os.path.abspath(sys.argv[0])) + os.sep
    for _ in range(6):
        if os.path.isfile(directory + rel + 'Country.tab'):
            return directory + rel
        directory = os.path.abspath(os.path.join(directory, '..')) + os.sep
    _fail('cannot find data/dxcc -- pass --data <dir>')
    return ''  # unreachable


@dataclass
class _Options:
    data_dir: str = ''
    call: str = ''
    date: str = ''
    csv: str = ''
    dump_dir: str = ''
    explain: bool = False
    expanded: bool = True


def _parse_args(argv: List[str]) -> _Options:
    opts = _Options()

    def arg_at(index: int) -> str:
        # ParamStr past the end is the empty string.
        return argv[index] if index < len(argv) else ''

    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--call':
            i += 1
            opts.call = arg_at(i)
        elif arg == '--date':
            i += 1
            opts.date = _normalise_date(arg_at(i))
        elif arg == '--csv':
            i += 1
            opts.csv = arg_at(i)
        elif arg == '--data':
            i += 1
            opts.data_dir = arg_at(i)
        elif arg == '--dump-tables':
            i += 1
            opts.dump_dir = arg_at(i)
        elif arg == '--explain':
            opts.explain = True
        elif arg == '--variant':
            i += 1
            variant = arg_at(i)
            if variant == 'plain':
                opts.expanded = False
            elif variant == 'expanded':
                opts.expanded = True
            else:
                _fail('--variant must be plain or expanded')
        elif arg in ('--help', '-h'):
            _usage()
        else:
            _fail('unknown argument: ' + arg)
        i += 1

    if opts.call == '' and opts.csv == '' and opts.dump_dir == '':
        _usage()
    if opts.call != '' and opts.csv != '':
        _fail('--call and --csv are mutually exclusive')
    if opts.date == '':
        opts.date = time.strftime('%Y/%m/%d')
    if opts.data_dir == '':
        opts.data_dir = _find_data_dir()
    elif not opts.data_dir.endswith(os.sep):
        opts.data_dir += os.sep
    return opts


def _dump_tables(opts: _Options) -> None:
    target = opts.dump_dir
    if not target.endswith(os.sep):
        target += os.sep
    os.makedirs(target, exist_ok=True)

    def put(name: str, text: str) -> None:
        # Raw bytes, not a text-mode round-trip: the point of this dump is
        # that it is comparable byte for byte.
        with open(target + name, 'wb') as stream:
            stream.write(text.encode('latin-1'))
        _out('%-24s %10d bytes' % (name, len(text)))

    put('country-plain.tab', build_country_table(opts.data_dir, expand=False))
    put('country-expanded.tab', build_country_table(opts.data_dir, expand=True))
    put('country_del.tab', build_deleted_table(opts.data_dir))


class _Engine:
    def __init__(self, opts: _Options):
        self.valid = DxccTable()
        self.valid.load_from_string(build_country_table(opts.data_dir,
                                                        expand=opts.expanded))
        self.deleted = DxccTable()
        self.deleted.load_from_string(build_deleted_table(opts.data_dir))

        self.rules = DxccSuffixRules()
        self.rules.load_exceptions(source_path(opts.data_dir, EXCEPTIONS_FILE_NAME))
        self.rules.load_ambiguous(source_path(opts.data_dir, AMBIGUOUS_FILE_NAME))
        self.resolver = DxccResolver(self.valid, self.deleted, self.rules)


@dataclass
class _Answer:
    key: str = ''
    found: bool = False
    deleted: bool = False
    pattern: str = ''
    entry: DxccEntry = field(default_factory=DxccEntry)


def _resolve(engine: _Engine, callsign: str, date: str) -> _Answer:
    answer = _Answer()
    answer.key = engine.resolver.effective_callsign(callsign, date).key

    # Deleted entities are consulted first: that is what makes OK1AYY in 1992
    # Czechoslovakia rather than the Czech Republic.
    index = engine.deleted.find(answer.key, date, MatchMode.PREFIX)
    if index != -1:
        answer.found = True
        answer.deleted = True
        answer.pattern = engine.deleted.pattern(index)
        answer.entry = engine.deleted.entry(index)
        return answer

    index = engine.valid.find(answer.key, date, MatchMode.PREFIX)
    if index != -1:
        answer.found = True
        answer.pattern = engine.valid.pattern(index)
        answer.entry = engine.valid.entry(index)
    return answer


def _report_one(engine: _Engine, callsign: str, date: str, explain: bool) -> None:
    answer = _resolve(engine, callsign, date)
    _out('callsign : ' + callsign)
    _out('date     : ' + date)
    if not answer.found:
        _out('country  : <no match>   (lookup key ' + answer.key + ')')
        return
    _out('country  : ' + answer.entry.country)
    _out('adif     : ' + answer.entry.adif)
    if answer.deleted:
        _out('status   : deleted entity')
    if explain:
        _out('key      : ' + answer.key)
        _out('pattern  : ' + answer.pattern)
        _out('continent: ' + answer.entry.continent)
        _out('cq/itu   : ' + answer.entry.waz + ' / ' + answer.entry.itu)
        _out('lat/lon  : ' + answer.entry.latitude + ' ' + answer.entry.longitude)
        _out('valid    : ' + answer.entry.valid_from + ' - ' + answer.entry.valid_to)
        _out('table    : ' + ('country_del.tab' if answer.deleted else 'country.tab'))
        _out('ambiguous: ' + ('yes' if engine.rules.is_ambiguous(callsign) else 'no'))


def _report_csv(engine: _Engine, file_name: str) -> None:
    """Reads date,callsign rows.  Quotes are stripped; a row that does not
    have two usable columns is counted rather than quietly skipped."""
    if not os.path.isfile(file_name):
        _fail('no such file: ' + file_name)
    with open(file_name, 'rb') as stream:
        rows = split_pascal_lines(stream.read().decode('latin-1'))

    bad = 0
    total = 0
    no_country = 0
    _out('date,callsign,key,adif,country')
    for i, raw in enumerate(rows):
        line = pascal_trim(raw)
        if line == '':
            continue
        comma = line.find(',')
        if comma < 0:
            bad += 1
            continue
        date = pascal_trim(line[:comma]).replace('"', '')
        callsign = pascal_trim(line[comma + 1:]).replace('"', '')
        if date == '' or callsign == '':
            bad += 1
            continue
        # Skip a header row rather than reporting it as unparseable.
        if i == 0 and '-' not in date and '/' not in date:
            continue
        date = date.replace('-', '/')
        answer = _resolve(engine, ascii_upper(callsign), date)
        total += 1
        if not answer.found:
            no_country += 1
        _out('%s,%s,%s,%s,%s' % (date, _csv_quote(callsign), _csv_quote(answer.key),
                                 _csv_quote(answer.entry.adif),
                                 _csv_quote(answer.entry.country)))
    _err('SUMMARY rows=%d nocountry=%d unparseable=%d' % (total, no_country, bad))


def main(argv: Optional[List[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        opts = _parse_args(argv)

        if opts.dump_dir != '':
            _dump_tables(opts)
            return 0

        engine = _Engine(opts)
        if opts.call != '':
            _report_one(engine, ascii_upper(opts.call), opts.date, opts.explain)
        else:
            _report_csv(engine, opts.csv)
        return 0
    except _Exit as stop:
        return stop.code
    except FileNotFoundError as error:
        _err('dxcclookup: ' + str(error))
        return 2
