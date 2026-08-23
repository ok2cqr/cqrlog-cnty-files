#!/bin/sh
# Differential verification of the Python port against the Pascal reference.
#
# Three checks, in order of cost:
#   1. merge fidelity   -- `--dump-tables` from both CLIs plus
#                          tools/build-tables.sh must agree byte for byte;
#   2. resolution fidelity -- the same generated date,callsign corpus through
#                          both CLIs must diff empty, stdout AND stderr;
#   3. the same again with --variant plain.
#
# Exits non-zero on the first disagreement.  POSIX sh on purpose -- /bin/sh
# on the CI runners is dash.

set -eu

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
pas="$root/parsers/pascal/tools/dxcclookup"
py="$root/parsers/python/tools/dxcclookup"

work=${TMPDIR:-/tmp}/dxcc-compare.$$
mkdir -p "$work"
trap 'rm -rf "$work"' EXIT

echo "== building the Pascal lookup tool"
make -C "$root/parsers/pascal" lookup >/dev/null

echo "== 1. merge fidelity (dump-tables x build-tables.sh)"
"$pas" --dump-tables "$work/pas" >/dev/null
"$py" --dump-tables "$work/py" >/dev/null
"$root/tools/build-tables.sh" "$work/sh" >/dev/null
for f in country-plain.tab country-expanded.tab country_del.tab; do
    cmp "$work/pas/$f" "$work/py/$f"
    cmp "$work/py/$f" "$work/sh/$f"
    echo "   identical: $f"
done

echo "== generating the corpus"
python3 "$here/gen_corpus.py" ${CORPUS_ARGS:-} > "$work/corpus.csv"
echo "   $(wc -l < "$work/corpus.csv" | tr -d ' ') rows"

for variant in expanded plain; do
    echo "== 2. resolution fidelity (--variant $variant)"
    "$pas" --csv "$work/corpus.csv" --variant "$variant" \
        > "$work/pas.out" 2> "$work/pas.err"
    "$py" --csv "$work/corpus.csv" --variant "$variant" \
        > "$work/py.out" 2> "$work/py.err"
    diff "$work/pas.out" "$work/py.out"
    diff "$work/pas.err" "$work/py.err"
    echo "   identical: $(sed -n 's/^SUMMARY //p' "$work/pas.err")"
done

echo "== all checks passed"
