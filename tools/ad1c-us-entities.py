#!/usr/bin/env python3
"""US-family DXCC entity corrections for exact callsigns, AD1C + FCC ULS.

AD1C's cty.dat lists, as exact calls, US licensees who are not where their
prefix suggests: a KL7 call living in Texas, a W2 call living in Hawaii. This
tool finds every exact call that AD1C puts in a US-family entity (USA,
Alaska, Hawaii, Puerto Rico, US Virgin Islands, Guam, Mariana Islands,
American Samoa) and our tables put in a different entity, and writes a
CallResolution.tbl line for it ONLY when the licensee address in the FCC ULS
confirms AD1C's entity. Everything else goes to the review report.

Lines get AD1C's zones. USA lines name the FCC state ("USA - TX") with the
state group's coordinates; other entities take our own string for the entity.
Validity starts at --since, or later when ULS shows the call was issued to its
current holder after it. Calls listed in --release-calls (from the release's
HISTORY.TXT "Added/changed" section) start at --release-date instead: AD1C
changed them in that release.

    tools/ad1c-us-entities.py CTY_DIR FCC_DIR --since 2026/01/01 \
        --release-date 2026/11/30 --release-calls N1GU,WK1K \
        --lines new.tbl --report review.txt

Shares its parsing with tools/ad1c-zones.py; see that file for CTY_DIR and
FCC_DIR. Idempotent: calls that already agree are skipped.
"""
import argparse
import collections
import csv
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    'ad1c_zones', os.path.join(HERE, 'ad1c-zones.py'))
az = importlib.util.module_from_spec(spec)
spec.loader.exec_module(az)
_Engine, _Options, _resolve = az._Engine, az._Options, az._resolve

STATE_ENTITY = {'AK': 6, 'HI': 110, 'PR': 202, 'VI': 285, 'GU': 103,
                'MP': 166, 'AS': 9}
# A plain call our tables resolve to each entity, for its country string.
SAMPLE_CALL = {6: 'KL7AA', 110: 'KH6AA', 202: 'KP4AA', 285: 'KP2AA',
               103: 'KH2AA', 166: 'KH0AA', 9: 'KH8AA'}
US_FAMILY = {291} | set(STATE_ENTITY.values())


def exact_calls(cty_dir):
    """Yield (call, entity name, adif, cq, itu) for every =CALL token."""
    adif = {}
    with open(os.path.join(cty_dir, 'cty.csv'), encoding='latin-1') as f:
        for row in csv.reader(f):
            adif[row[0].lstrip('*')] = int(row[2])
    with open(os.path.join(cty_dir, 'cty.dat'), encoding='latin-1') as f:
        text = f.read().replace('\r', '')
    for m in az.ENTITY.finditer(text):
        if m.group(8).startswith('*'):
            continue                      # WAE-only entity, not DXCC
        name, ecq, eitu = m.group(1), int(m.group(2)), int(m.group(3))
        prim = m.group(8)
        for tok in re.split(r'[,\s]+', m.group(9)):
            if not tok.startswith('='):
                continue
            call = re.sub(r'[(\[<{~].*', '', tok[1:])
            cq = re.search(r'\((\d+)\)', tok)
            itu = re.search(r'\[(\d+)\]', tok)
            yield (call, name, adif[prim],
                   int(cq.group(1)) if cq else ecq,
                   int(itu.group(1)) if itu else eitu)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cty_dir')
    ap.add_argument('fcc_dir')
    ap.add_argument('--since', required=True)
    ap.add_argument('--release-date', default='')
    ap.add_argument('--release-calls', default='')
    ap.add_argument('--lines', required=True)
    ap.add_argument('--report', required=True)
    args = ap.parse_args()
    release_calls = {c for c in args.release_calls.split(',') if c}

    opts = _Options()
    opts.data_dir = os.path.join(az.REPO, 'data', 'dxcc')
    opts.expanded = False
    engine = _Engine(opts)
    states, issued = az.fcc_states(args.fcc_dir)

    lines, report = [], collections.defaultdict(list)
    for call, name, adif, cq, itu in exact_calls(args.cty_dir):
        if adif not in US_FAMILY:
            continue
        # Compare on the date the new entry would start, so that a rerun
        # sees the entry it wrote last time.
        if call in release_calls:
            since = args.release_date
        else:
            since = max(args.since, issued.get(call, ''))
        a = _resolve(engine, call, since)
        ours = int(a.entry.adif) if a.found and a.entry.adif else 0
        if ours == adif:
            continue
        st = states.get(call)
        if st is None:
            report['not active in FCC ULS'].append(f'{call} (AD1C {name})')
            continue
        fcc_adif = STATE_ENTITY.get(st, 291 if st in az.STATE_GROUP else None)
        if fcc_adif != adif:
            report['FCC address disagrees with AD1C'].append(
                f'{call}: AD1C {name}, FCC state {st}')
            continue
        if a.pattern.startswith('='):
            report['already has an exact entry'].append(
                f'{call} ({a.pattern}: {a.entry.country})')
            continue
        if adif == 291:
            if az.STATE_CQ[st] != cq:
                report['AD1C CQ zone disagrees with FCC state'].append(
                    f'{call} {st}')
                continue
            tz, lat, lon = az.GROUPS[az.STATE_GROUP[st]]
            desc = f'USA - {st}|NA|{tz}|{lat}|{lon}'
        else:
            e = _resolve(engine, SAMPLE_CALL[adif], args.since).entry
            if int(e.adif) != adif:
                sys.exit(f'{SAMPLE_CALL[adif]} no longer resolves to {adif}')
            desc = (f'{e.country}|{e.continent}|{e.utc_offset}|'
                    f'{e.latitude}|{e.longitude}')
        lines.append(f'={call}|{desc}|{itu:02d}|{cq:02d}||R|{since}-={adif}')
        report[f'written: {name}'].append(call)

    lines.sort()
    with open(args.lines, 'w', encoding='latin-1', newline='\n') as f:
        f.write(''.join(line + '\n' for line in lines))
    with open(args.report, 'w', encoding='utf-8') as f:
        for key in sorted(report):
            f.write(f'## {key}: {len(report[key])}\n')
            if not key.startswith('written'):
                f.write(''.join(f'  {c}\n' for c in report[key]))
    for key in sorted(report):
        print(f'{key}: {len(report[key])}', file=sys.stderr)


if __name__ == '__main__':
    main()
