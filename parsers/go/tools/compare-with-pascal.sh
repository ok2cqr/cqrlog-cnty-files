#!/bin/sh
# Differential verification of the Go port against the Pascal reference.
#
# Three checks, in order of cost:
#   1. merge fidelity   -- `--dump-tables` from both CLIs plus
#                          tools/build-tables.sh must agree byte for byte;
#   2. resolution fidelity -- the same generated date,callsign corpus through
#                          both CLIs must diff empty, stdout AND stderr;
#   3. the same again with --variant plain.
#
# The corpus comes from the Python port's tools/gen_corpus.py, so every port
# is checked against the same rows; that needs python3 and nothing else.
#
# Exits non-zero on the first disagreement.  POSIX sh on purpose -- /bin/sh
# on the CI runners is dash.

set -eu

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
pas="$root/parsers/pascal/tools/dxcclookup"
gobin="$root/parsers/go/bin/dxcclookup"
GO=${GO:-go}

work=${TMPDIR:-/tmp}/dxcc-compare-go.$$
mkdir -p "$work"
trap 'rm -rf "$work"' EXIT

echo "== building the Pascal lookup tool"
make -C "$root/parsers/pascal" lookup >/dev/null
echo "== building the Go lookup tool"
(cd "$root/parsers/go" && "$GO" build -o bin/dxcclookup ./cmd/dxcclookup)

echo "== 1. merge fidelity (dump-tables x build-tables.sh)"
"$pas" --dump-tables "$work/pas" >/dev/null
"$gobin" --dump-tables "$work/go" >/dev/null
"$root/tools/build-tables.sh" "$work/sh" >/dev/null
for f in country-plain.tab country-expanded.tab country_del.tab; do
    cmp "$work/pas/$f" "$work/go/$f"
    cmp "$work/go/$f" "$work/sh/$f"
    echo "   identical: $f"
done

echo "== generating the corpus"
python3 "$root/parsers/python/tools/gen_corpus.py" ${CORPUS_ARGS:-} > "$work/corpus.csv"
echo "   $(wc -l < "$work/corpus.csv" | tr -d ' ') rows"

for variant in expanded plain; do
    echo "== 2. resolution fidelity (--variant $variant)"
    "$pas" --csv "$work/corpus.csv" --variant "$variant" \
        > "$work/pas.out" 2> "$work/pas.err"
    "$gobin" --csv "$work/corpus.csv" --variant "$variant" \
        > "$work/go.out" 2> "$work/go.err"
    diff "$work/pas.out" "$work/go.out"
    diff "$work/pas.err" "$work/go.err"
    echo "   identical: $(sed -n 's/^SUMMARY //p' "$work/pas.err")"
done

echo "== all checks passed"
