#!/usr/bin/env python3
"""CQ/ITU zone corrections for exact callsigns, taken from AD1C's cty.dat.

AD1C (country-files.com, MIT licence) lists callsigns whose CQ or ITU zone
differs from what their prefix suggests, as =CALL(cq)[itu]. This tool finds
every such callsign that our tables resolve to the SAME DXCC entity but to a
DIFFERENT zone, and prints a CallResolution.tbl line for it. Entity
disagreements are not touched; they need a human decision.

For United States calls the state comes from the FCC ULS amateur database
(the source AD1C itself uses), so the line reads "USA - <state>" with the
state group's coordinates and AD1C's zones. If ULS shows the call was issued
to its current holder (LIISS, VANGRT, SYSGRT in HS.dat) after --since, the
entry starts on that date instead: before it the call was someone else's. ULS
keeps no address history, so it cannot date the move itself. A call is held
back for review if
it is not active in ULS, its state is outside the 48 + DC, its AD1C CQ zone
disagrees with its state, or it already has an exact entry in our tables.

Idempotent: calls whose zones already agree are skipped, so a rerun against
updated tables prints only what is new.

    tools/ad1c-zones.py CTY_DIR FCC_DIR --since 2026/01/01 \
        --lines new.tbl --report review.txt

CTY_DIR holds cty.dat and cty.csv from an unpacked AD1C release; FCC_DIR holds
EN.dat, HD.dat and HS.dat from
https://data.fcc.gov/download/pub/uls/complete/l_amat.zip.
Review the output, then append the lines to data/dxcc/CallResolution.tbl.
"""
import argparse
import collections
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'parsers', 'python'))
from dxcc.cli import _Engine, _Options, _resolve  # noqa: E402

# State groups exactly as AreaOK1RR.tbl writes them: (utc offset, lat, lon).
GROUPS = {
    'CA': ('8', '35.47N', '119.33W'),
    'AL,FL,GA,KY,NC,SC,TN,VA': ('5', '33.18N', '82.23W'),
    'MI,OH,WV': ('6', '41.35N', '83.22W'),
    'CT,MA,ME,NH,RI,VT': ('5', '42.38N', '71.67W'),
    'CO,IA,KS,MN,MO,ND,NE,SD': ('7', '41.08N', '96.40W'),
    'AR,LA,MS,NM,OK,TX': ('6', '31.92N', '96.23W'),
    'NJ,NY': ('5', '41.17N', '74.57W'),
    'IL,IN,WI': ('7', '41.53N', '87.98W'),
    'DE,MD,DC,PA': ('5', '39.98N', '76.88W'),
    'AZ,ID,MT,NV,OR,UT,WA,WY': ('8', '41.28N', '116.58W'),
}
STATE_GROUP = {s: g for g in GROUPS for s in g.split(',')}
# CQ (WAZ) zone is fully determined by the state.
STATE_CQ = {}
for zone, states in ((3, 'AZ CA ID NV OR UT WA'),
                     (4, 'AL AR CO IA IL IN KS KY LA MI MN MO MS MT ND NE NM '
                         'OH OK SD TN TX WI WY'),
                     (5, 'CT DC DE FL GA MA MD ME NC NH NJ NY PA RI SC VA VT '
                         'WV')):
    for s in states.split():
        STATE_CQ[s] = zone

ENTITY = re.compile(r'^([^\s].*?):\s*(\d+):\s*(\d+):\s*(\w+):\s*([-\d.]+):'
                    r'\s*([-\d.]+):\s*([-\d.]+):\s*(\S+):\s*\n(.*?);',
                    re.S | re.M)


def ad1c_overrides(cty_dir):
    """Yield (call, entity name, adif, cq, itu) for =CALL tokens with zones."""
    adif = {}
    with open(os.path.join(cty_dir, 'cty.csv'), encoding='latin-1') as f:
        for row in csv.reader(f):
            adif[row[0].lstrip('*')] = int(row[2])
    with open(os.path.join(cty_dir, 'cty.dat'), encoding='latin-1') as f:
        text = f.read().replace('\r', '')
    for m in ENTITY.finditer(text):
        name, ecq, eitu = m.group(1), int(m.group(2)), int(m.group(3))
        prim = m.group(8).lstrip('*')
        for tok in re.split(r'[,\s]+', m.group(9)):
            if not tok.startswith('=') or not re.search(r'[(\[]', tok):
                continue
            call = re.sub(r'[(\[<{~].*', '', tok[1:])
            cq = re.search(r'\((\d+)\)', tok)
            itu = re.search(r'\[(\d+)\]', tok)
            yield (call, name, adif[prim],
                   int(cq.group(1)) if cq else ecq,
                   int(itu.group(1)) if itu else eitu)


def fcc_states(fcc_dir):
    """(callsign -> state, callsign -> YYYY/MM/DD issued to current holder),
    from active licences only."""
    active = {}
    with open(os.path.join(fcc_dir, 'HD.dat'), encoding='latin-1') as f:
        for line in f:
            p = line.split('|')
            if len(p) > 5 and p[5] == 'A':
                active[p[1]] = p[4]
    states = {}
    with open(os.path.join(fcc_dir, 'EN.dat'), encoding='latin-1') as f:
        for line in f:
            p = line.split('|')
            if (len(p) > 17 and p[5] == 'L'
                    and active.get(p[1]) == p[4]):
                states[p[4]] = p[17].strip().upper()
    issued = {}
    with open(os.path.join(fcc_dir, 'HS.dat'), encoding='latin-1') as f:
        for line in f:
            p = line.rstrip('\r\n').split('|')
            if (len(p) > 5 and p[5] in ('LIISS', 'VANGRT', 'SYSGRT')
                    and p[1] in active and p[4]):
                m, d, y = p[4].split('/')
                call = active[p[1]]
                issued[call] = max(issued.get(call, ''), f'{y}/{m}/{d}')
    return states, issued


def zone(value):
    return int(value) if value.strip() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cty_dir')
    ap.add_argument('fcc_dir')
    ap.add_argument('--since', required=True,
                    help='validity start, YYYY/MM/DD; also the lookup date')
    ap.add_argument('--lines', required=True)
    ap.add_argument('--report', required=True)
    args = ap.parse_args()

    opts = _Options()
    opts.data_dir = os.path.join(REPO, 'data', 'dxcc')
    opts.expanded = False
    engine = _Engine(opts)
    states, issued = fcc_states(args.fcc_dir)

    lines, report = [], collections.defaultdict(list)
    for call, name, adif, cq, itu in ad1c_overrides(args.cty_dir):
        # Compare on the date the new entry would start, so that a rerun
        # sees the entry it wrote last time.
        since = args.since
        if name == 'United States':
            since = max(since, issued.get(call, ''))
        a = _resolve(engine, call, since)
        e = a.entry
        if not a.found or not e.adif or int(e.adif) != adif:
            report['entity differs (not handled here)'].append(call)
            continue
        if (zone(e.waz), zone(e.itu)) == (cq, itu):
            continue
        if a.pattern.startswith('='):
            report['already has an exact entry'].append(
                f'{call} ({a.pattern})')
            continue
        if name == 'United States':
            st = states.get(call)
            if st is None:
                report['not active in FCC ULS'].append(call)
                continue
            if st not in STATE_GROUP:
                report['FCC state outside the 48 + DC'].append(f'{call} {st}')
                continue
            if STATE_CQ[st] != cq:
                report['AD1C CQ zone disagrees with FCC state'].append(
                    f'{call} {st}: AD1C CQ {cq}, state CQ {STATE_CQ[st]}')
                continue
            tz, lat, lon = GROUPS[STATE_GROUP[st]]
            desc = f'USA - {st}|NA|{tz}|{lat}|{lon}'
        else:
            desc = (f'{e.country}|{e.continent}|{e.utc_offset}|'
                    f'{e.latitude}|{e.longitude}')
        lines.append(f'={call}|{desc}|{itu:02d}|{cq:02d}||R|'
                     f'{since}-={e.adif}')
        report['written'].append(call)

    lines.sort()
    with open(args.lines, 'w', encoding='latin-1', newline='\n') as f:
        f.write(''.join(line + '\n' for line in lines))
    with open(args.report, 'w', encoding='utf-8') as f:
        for key, calls in report.items():
            f.write(f'## {key}: {len(calls)}\n')
            if key != 'written':
                f.write(''.join(f'  {c}\n' for c in calls))
    for key, calls in report.items():
        print(f'{key}: {len(calls)}', file=sys.stderr)


if __name__ == '__main__':
    main()
