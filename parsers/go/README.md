# Go parser

Go implementation of the DXCC resolution engine specified in
[`../../spec/`](../../spec/), written from the spec with the Python port as a
map. The Pascal implementation in [`../pascal/`](../pascal/) remains the
reference; this port is behaviourally equivalent to it — same quirks, same
answers — and the [differential harness](#checking-it-against-the-pascal-reference)
below is how that claim is kept honest.

Needs **Go 1.21+ only** — standard library, no modules to download, and no
data preparation. Everything runs in place from a checkout, reading
`data/dxcc/` directly.

```sh
make test       # go vet + the suite -- 135 tests, under a second
make race       # the suite under the race detector
make compare    # differential verification against the Pascal reference
make lookup     # build bin/dxcclookup

bin/dxcclookup --call OK1AYY --date 1992-12-12 --explain
```

(On a shell where `go` is aliased to something else, `make` is unaffected —
it does not see shell aliases — and `make GO=/path/to/go` overrides the
toolchain.)

## Layout

Module `github.com/ok2cqr/cqrlog-cnty-files/parsers/go`, one package:

| Path | | Pascal unit |
|---|---|---|
| `dxcc/collation.go` | the custom sort order the index is built on | `uDxccCollation` |
| `dxcc/pattern.go` | pattern matching, pattern length, specificity | `uDxccPattern` |
| `dxcc/entry.go` | the 12 description fields, and date validity | `uDxccEntry` |
| `dxcc/table.go` | a loaded table: `ParseTable`, `Find`, `Entry` | `uDxccTable` |
| `dxcc/suffixrules.go` | `Exceptions.tab` / `Ambiguous.tbl` | `uDxccSuffixRules` |
| `dxcc/resolver.go` | callsign → lookup key, and lookup | `uDxccResolver` |
| `dxcc/source.go` | assembles the tables out of `data/dxcc` | `uDxccSource` |
| `dxcc/limits.go` | the two length limits, with measured maxima | `uDxccLimits` |
| `dxcc/rtl.go` | FPC RTL semantics the engine observably depends on | — |
| `dxcc/engine.go` | `Engine`: everything loaded once, `Resolve` | — |
| `cmd/dxcclookup` | the resolver CLI, output-identical to the Pascal one | `dxcclookup.lpr` |
| `dxcc/*_test.go` | the suite |
| `tools/compare-with-pascal.sh` | the whole differential verification |

## Using it as a library

For a service that just wants answers, `Engine` loads everything once and
`Resolve` performs the composition CQRLOG's `id_country` performs — the same
one `dxcclookup` uses:

```go
import "github.com/ok2cqr/cqrlog-cnty-files/parsers/go/dxcc"

engine, err := dxcc.LoadEngine(os.DirFS("data/dxcc"), true, nil) // true = expanded, the reference
if err != nil { ... }

answer := engine.Resolve(dxcc.UpperCase("ok1ayy"), "1992/12/12")
// answer.Found, answer.Deleted, answer.Key, answer.Pattern,
// answer.Entry.Country ("Czechoslovakia"), answer.Entry.Adif ("218"), ...
```

Things a caller has to get right:

- **Upper-case the callsign first.** The tables are upper case and lower case
  sorts above them, so `ok1ayy` as given finds nothing. `dxcc.UpperCase` is
  ASCII-only, as the CLI's is.
- **Dates are `YYYY/MM/DD` strings**, compared lexicographically;
  `dxcc.FormatDate(time.Time)` produces one. `*` means "ignore dates".
- **The date matters.** The same callsign resolves differently over time
  (`OK1AYY` is Czechoslovakia in 1992, the Czech Republic after), so pass the
  QSO date, not today, whenever there is one.
- `Entry` is never nil; when nothing was found its fields are empty. Entries
  are shared between lookups — treat them as read-only.

`LoadEngine` takes an `fs.FS` rooted at the data directory, so the data can
also be compiled into the binary. `go:embed` cannot reach `../`, so copy
`data/dxcc` next to the embedding package as a build step and:

```go
//go:embed dxcc
var files embed.FS

sub, _ := fs.Sub(files, "dxcc")
engine, err := dxcc.LoadEngine(sub, true, nil)
```

### Concurrency and reloading

A `Table`, and therefore an `Engine`, is immutable once built: any number of
goroutines may call `Resolve` / `Find` on one instance, and `make race` holds
the suite to that. There is no reload in place — to pick up new country
files, load a new `Engine` and swap it in, for example with
`atomic.Pointer[dxcc.Engine]`. Loading takes about 20 ms; one `Resolve`
about 12 µs (`go test -bench . ./dxcc`).

### The two stages, if you need them

Underneath `Resolve` the stages stay separate, as in every other
implementation, because `id_country` discards part of what the first
returns:

```go
key := engine.Resolver.EffectiveCallsign(call, date).Key
index := engine.Deleted.Find(key, date, dxcc.MatchPrefix) // deleted table FIRST
if index == -1 {
	index = engine.Valid.Find(key, date, dxcc.MatchPrefix)
}
```

Deleted-first is what makes a 1992 `OK1AYY` resolve to Czechoslovakia rather
than the Czech Republic.

## Bytes and encoding

The decision the Python port has to work at (see its README) is free in Go:
**a Go `string` is a byte string.** `s[i]` is byte *i*, `len(s)` the byte
count, comparison bytewise — exactly the Pascal shortstring semantics the
engine's observable behaviour depends on (the 256-entry collation, the 40/250
truncations, the specificity walk's length byte). Files are read into strings
verbatim and written out verbatim; nothing is ever decoded.

The one way to get this wrong is to reach for runes: `for _, r := range s`,
`utf8.RuneCountInString`, `strings.ToUpper`, `unicode.IsSpace`. Country names
such as `Rēkohu` are UTF-8 in the data, and counting them as characters
shifts every length and index after them. `dxcc/rtl.go` holds the FPC
semantics (`Trim`, `UpperCase`, `TryStrToInt`, line splitting) so nobody
reaches for the almost-but-not-quite standard-library versions.

## The CLI

`bin/dxcclookup` is a transcription of the Pascal `dxcclookup`: every flag,
label, column width, quoting rule and exit code matches, so the two outputs
can be diffed directly. See the [Python README](../python/README.md#using-the-cli)
for examples — the output is the same. It finds `data/dxcc` by walking up from
the executable and then from the working directory, or takes `--data DIR`.

The one known deviation, shared with the Python port: on an incomplete data
directory the Pascal tool dies with an unhandled `EInOutError` (exit 217);
this one prints the same missing-file complaint and exits 2.

## Checking it against the Pascal reference

```sh
tools/compare-with-pascal.sh          # or: make compare
```

runs the three checks of the Python port's harness against this CLI:

1. **Merge fidelity** — `--dump-tables` from both CLIs plus the independent
   `tools/build-tables.sh` must agree **byte for byte** on all three merged
   tables.
2. **Resolution fidelity** — the corpus from
   [`../python/tools/gen_corpus.py`](../python/tools/gen_corpus.py) (so every
   port is held to the same rows; this is the one place `python3` is needed)
   goes through both CLIs, and the outputs must diff empty, stdout *and*
   stderr.
3. The same again with `--variant plain`.

The full corpus is around 930 000 rows and the run takes about three minutes,
nearly all of it the Pascal side; `CORPUS_ARGS='--stride 20 --dates 3'` gives
a quick pass.

## About the tests

135 tests: the Python suite's 129 (the Pascal 125 plus its four additions),
ported one to one, plus six for the Go-only `Engine` layer — including a
concurrency test that is only meaningful under `make race`. The Python
suite's compiled-regex agreement sweep becomes a sweep asserting that
`Find`'s literal/exact fast paths agree with `PatternMatches` over every mark
of the real table.

| File | Tests | |
|---|---:|---|
| `smoke_test.go` | 8 | data present, tables load, merge order, pinned counts |
| `pattern_test.go` | 34 | matching, modes, winner selection |
| `dates_test.go` | 18 | validity windows |
| `fields_test.go` | 13 | all twelve fields, against an independent parser |
| `loading_test.go` | 11 | loading, truncation, CRLF, the two variants |
| `robustness_test.go` | 8 | hostile input, prefix sweeps |
| `collation_test.go` | 12 | the 256-byte mapping, byte for byte |
| `argentina_test.go` | 11 | provinces in character 4 |
| `splitting_test.go` | 14 | callsign → key |
| `engine_test.go` | 6 | `Engine`, concurrency (+ two benchmarks) |

The suite has the same shape as the Pascal and Python ones: values measured
from the original engine live on as literals, the tests drive tables through
a numeric-field adapter (`tableAdapter` / `newTable` in `support_test.go`,
the counterpart of `IDxccTable`), and `support_test.go` also carries a
second, *independent* parser of the file format that `fields_test.go`
compares the engine against over every real entry. `dxcc/testdata/mini.tab`
is a verbatim copy of the Pascal suite's fixture; change it in all three
places or not at all.

## Not done

- The **US-state override** is not ported; `us_states.tab` is unread (as in
  the reference).
- `Ambiguous.tbl` is loaded into `SuffixRules` but the resolver does not
  consume it — same as the reference.
- There is no HTTP server here. `Engine` is the piece one would be built on.
