# Python parser

Python implementation of the DXCC resolution engine specified in
[`../../spec/`](../../spec/), written from the spec. The Pascal
implementation in [`../pascal/`](../pascal/) remains the reference; this port
is behaviourally equivalent to it — same quirks, same answers — and the
[differential harness](#checking-it-against-the-pascal-reference) below is
how that claim is kept honest.

Needs **Python 3.9+ only** — no packages, no virtualenv, no install step, and
no data preparation. Everything runs in place from a checkout, reading
`data/dxcc/` directly.

```sh
make test       # run the suite -- 129 tests, a few seconds
make compare    # differential verification against the Pascal reference
make clean

# or without make:
python3 -m unittest discover -s tests -t .
tools/dxcclookup --call OK1AYY --date 1992-12-12 --explain
```

## Layout

| Path | | Pascal unit |
|---|---|---|
| `dxcc/collation.py` | the custom sort order the index is built on | `uDxccCollation` |
| `dxcc/pattern.py` | pattern matching, pattern length, specificity | `uDxccPattern` |
| `dxcc/entry.py` | the 12 description fields, and date validity | `uDxccEntry` |
| `dxcc/table.py` | a loaded table: `load_from_string`, `find`, `entry` | `uDxccTable` |
| `dxcc/suffix_rules.py` | `Exceptions.tab` / `Ambiguous.tbl` | `uDxccSuffixRules` |
| `dxcc/resolver.py` | callsign → lookup key, and lookup | `uDxccResolver` |
| `dxcc/source.py` | assembles the tables out of `data/dxcc` | `uDxccSource` |
| `dxcc/limits.py` | the two length limits, with measured maxima | `uDxccLimits` |
| `dxcc/rtl.py` | FPC RTL semantics the engine observably depends on | — |
| `dxcc/cli.py` | the resolver CLI, output-identical to the Pascal one | `dxcclookup.lpr` |
| `tests/` | the suite |
| `tools/dxcclookup` | command-line resolver (shim around `dxcc/cli.py`) |
| `tools/gen_corpus.py` | generates the differential corpus |
| `tools/compare-with-pascal.sh` | the whole differential verification |

The modules have no dependencies outside the standard library, and none on
each other beyond what the table above implies. Each module's docstring
names the `spec/ALGORITHM.md` section it answers to.

## Where to start reading

`dxcc/resolver.py` is the entry point for "callsign → entity", but note there
is no single call that does the whole job — that is intentional, because
CQRLOG's own `id_country` does it in two steps and discards some of what the
first step returns. The composition is:

```python
from dxcc import (AMBIGUOUS_FILE_NAME, EXCEPTIONS_FILE_NAME, DxccResolver,
                  DxccSuffixRules, DxccTable, MatchMode, build_country_table,
                  build_deleted_table, source_path)

data = 'data/dxcc'                       # OK1RR's files, straight from the repo
valid = DxccTable()
valid.load_from_string(build_country_table(data))
deleted = DxccTable()
deleted.load_from_string(build_deleted_table(data))
rules = DxccSuffixRules()
rules.load_exceptions(source_path(data, EXCEPTIONS_FILE_NAME))
rules.load_ambiguous(source_path(data, AMBIGUOUS_FILE_NAME))
resolver = DxccResolver(valid, deleted, rules)

date = '1992/12/12'
key = resolver.effective_callsign('OK1AYY/P', date).key
table = deleted                          # deleted table FIRST
index = deleted.find(key, date, MatchMode.PREFIX)
if index == -1:
    table = valid
    index = valid.find(key, date, MatchMode.PREFIX)
if index != -1:
    entry = table.entry(index)
    print(entry.country, entry.adif)     # -> Czechoslovakia 218
```

Deleted-first is what makes a 1992 `OK1AYY` resolve to Czechoslovakia rather
than the Czech Republic. `dxcc/cli.py` is a working example of exactly this,
and the top-level [README](../../README.md) has a shorter one.

## Bytes and encoding

The one decision a port has to get right before anything else: **every data
file is read as bytes and decoded Latin-1, and every engine-internal string
is a Latin-1 `str`.**

The engine's observable behaviour is per-*byte*. The collation is a 256-entry
table over byte values (bytes 254 and 255 share a rank — see
`spec/ALGORITHM.md` §2); the 40- and 250-character truncations are byte
counts; the specificity walk compares a shortstring *length byte* as if it
were a character. Latin-1 is the unique encoding under which a Python `str`
behaves exactly like the Pascal byte string: `s[i]` is byte *i*, `len(s)` is
the byte count, comparison is byte comparison, and `.encode('latin-1')`
round-trips the original bytes (which is what makes `--dump-tables`
byte-comparable).

Decoding UTF-8 instead is wrong even though it looks more natural: country
names such as `Rēkohu` are live in the data, a multibyte sequence would
become one code point, and every length, truncation position and specificity
index after it would silently shift. Decoding with `errors="replace"` is
worse — it corrupts the bytes irreversibly.

Two consequences that bite anyone touching this code:

- Never `print()` an engine string; write `s.encode('latin-1')` through
  `sys.stdout.buffer` (the CLI's `_out` helper). The terminal then receives
  the file's original UTF-8 bytes, exactly as the Pascal `Writeln` does.
- Never call `str.splitlines()` on engine text: Python splits `str` on
  `\x85`, which in Latin-1-decoded data is a perfectly good byte in the
  middle of a UTF-8 country name. Use `split('\n')` or
  `dxcc.rtl.split_pascal_lines`.

`dxcc/rtl.py` collects the other Free Pascal semantics the engine observably
depends on — `Trim` strips everything ≤ `' '`, `UpperCase` is ASCII-only,
`TryStrToInt` accepts `$`/`0x`/`&`/`%` prefixes — so that nobody reaches for
the almost-but-not-quite Python builtins.

## Using the CLI

One callsign, with the full explanation:

```
$ tools/dxcclookup --call OK1AYY --date 1992-12-12 --explain
callsign : OK1AYY
date     : 1992/12/12
country  : Czechoslovakia
adif     : 218
status   : deleted entity
key      : OK1AYY
pattern  : OK
continent: EU
cq/itu   : 15 / 28
lat/lon  : 49N 20E
valid    : 1945/01/01 - 1992/12/31
table    : country_del.tab
```

A whole log at once — `date,callsign` rows in, resolutions out, summary on
stderr so stdout stays pipeable:

```
$ tools/dxcclookup --csv qsos.csv
date,callsign,key,adif,country
1992/12/12,OK1AYY,OK1AYY,218,Czechoslovakia
2020/01/15,ok1abc,OK1ABC,503,"Czech Republic, Full License"
2020/06/01,LU1AAA/Z,LU1ZAA,13,Antarctica
2021/03/01,OK1ABC/MM,?,,
SUMMARY rows=4 nocountry=1 unparseable=0
```

Writing the merged tables out, to compare against another implementation:

```
$ tools/dxcclookup --dump-tables build/tables
country-plain.tab           1146025 bytes
country-expanded.tab        1707365 bytes
country_del.tab                4192 bytes
```

`--data DIR` points at a different copy of the OK1RR files; `--variant plain`
uses the unexpanded `country.tab` (the default is expanded — see
`spec/ALGORITHM.md` §1 for why the expanded form is the reference).

Every flag, label, column width, quoting rule and exit code matches the
Pascal `dxcclookup`, so the two outputs can be diffed directly. (The one
known deviation: on an incomplete data directory the Pascal tool dies with an
unhandled `EInOutError`, exit 217; this one prints the same missing-file
complaint and exits 2.)

## Checking it against the Pascal reference

```sh
tools/compare-with-pascal.sh          # or: make compare
```

runs the whole verification story in one go:

1. **Merge fidelity** — `--dump-tables` from both CLIs plus the independent
   `tools/build-tables.sh` must agree **byte for byte** on all three merged
   tables.
2. **Resolution fidelity** — `tools/gen_corpus.py` derives a corpus from the
   tables themselves (one synthetic callsign per mark, ±1-character variants,
   a slash-suffix matrix, the known edge cases — the recipe of
   [`docs/EQUIVALENCE.md`](../../docs/EQUIVALENCE.md)), crossed with a
   boundary-heavy date set; both CLIs resolve all of it and the outputs must
   diff empty, stdout *and* stderr.
3. The same again with `--variant plain`.

The full corpus is around 930 000 rows and takes minutes; for a quick pass,
`CORPUS_ARGS='--stride 20 --dates 3' tools/compare-with-pascal.sh`. Running a
real log export through both CLIs is the same check with realer data:

```sh
parsers/pascal/tools/dxcclookup --csv mylog.csv > a.csv 2> a.sum
parsers/python/tools/dxcclookup --csv mylog.csv > b.csv 2> b.sum
diff a.csv b.csv && diff a.sum b.sum
```

## Threading

`DxccTable` is immutable once a load method returns, so any number of threads
may call `find` on one instance concurrently. Reloading is *not*
concurrency-safe: build a new instance and swap the reference rather than
reloading in place.

## About the tests

129 tests, a 1:1 port of the Pascal suite's 125 plus four marked additions
(the distinct-description count, the post-checked scan-loop displacement, the
specificity off-by-ones probed directly, and the compiled-matcher agreement
sweep). The suite inherits the Pascal suite's shape:

- Values captured from the original CQRLOG engine live on as literals; where
  a comment says "the original produced X", X was measured before that
  engine was retired. The evidence behind the frozen equivalence verdict is
  in [`../../docs/EQUIVALENCE.md`](../../docs/EQUIVALENCE.md).
- The tests drive the engine through `tests/support/adapter.py`, the same
  numeric-field seam as the Pascal `IDxccTable`. Pointing the suite at yet
  another implementation means wrapping it behind that adapter and overriding
  `DxccTableTestCase.new_table`.
- `tests/support/refparser.py` is a second, *independent* parser of the file
  format, written from `spec/FORMAT.md` rather than from the engine code.
  `test_fields` compares the engine against it over every entry of every real
  table, which is what catches a field-parsing change that a hand-written
  fixture would not.

| Suite | Tests | |
|---|---:|---|
| `test_smoke` | 8 | data present, tables load, merge order, pinned counts |
| `test_pattern` | 34 | matching, modes, winner selection |
| `test_dates` | 18 | validity windows |
| `test_fields` | 13 | all twelve fields, against an independent parser |
| `test_loading` | 11 | loading, truncation, CRLF, the two variants |
| `test_robustness` | 8 | hostile input, prefix sweeps |
| `test_collation` | 12 | the 256-byte mapping, byte for byte |
| `test_argentina` | 11 | provinces in character 4 |
| `test_splitting` | 14 | callsign → key |

`tests/data/mini.tab` is a verbatim copy of the Pascal suite's fixture;
change it in both places or not at all.

## Not done

- The **US-state override** is not ported. `us_states.tab` ships in
  `data/dxcc/` but nothing reads it. (Not ported in the Pascal reference
  either.)
- `Ambiguous.tbl` is loaded into `DxccSuffixRules` but the resolver does not
  consume it yet — same as the reference.
- Nothing here is wired into CQRLOG. That is a separate piece of work.
