# The data

## Provenance

These files are the CQRLOG country file set, built by **Martin, OK1RR**
(`martin@ok1rr.com`). **OK1RR no longer maintains them**, so since his last
release (`cqrlog-cty260205`) corrections are made **here**, by hand, each one
listed under **Local changes** below. Everything not listed there is still
OK1RR's work, byte for byte.

Upstream distributes the set as a dated tarball, `cqrlog-cty<YYMMDD>.tar.gz` —
the number is both the version and the release date. CQRLOG fetches it from
`https://www.ok2cqr.com/linux/cqrlog/ctyfiles/`, checking `ver.dat` at startup.

The copy here was taken from the CQRLOG working tree in August 2026; the newest
files in it are dated February 2026.

## Licence

There is no licence text in the upstream set — only the maintainer's contact
address. It has been redistributed with CQRLOG (GPL v2) for two decades with
OK1RR's knowledge and credited in CQRLOG's README as "country tables developed
by OK1RR".

**The `LICENSE` file at the root of this repository covers the code, not this
directory.** If you redistribute the data, credit OK1RR.

## Layout

### `dxcc/` — what the parser reads

| File | Contents |
|---|---|
| `Country.tab` | the main DXCC entity list |
| `CallResolution.tbl` | exact-callsign exceptions |
| `AreaOK1RR.tbl` | call areas, provinces, districts |
| `CountryDel.tab` | deleted entities |
| `Exceptions.tab` | two-character suffixes to ignore (`DL1ABC/LH` is still Germany) |
| `Ambiguous.tbl` | prefixes that cannot be resolved from the prefix alone |
| `us_states.tab` | US call area → state |

The first three are concatenated into one table before any lookup happens, in
that order — see [../spec/ALGORITHM.md](../spec/ALGORITHM.md). `us_states.tab`
belongs to DXCC resolution but the reference parser does not read it yet.

Note the upstream README calls `Exceptions.tab` "Exceptions.tbl". The file on
disk has always been `.tab`; the README is wrong, not the file.

### `extra/` — CQRLOG reads these, the parser does not

| File | Contents |
|---|---|
| `iota.tbl` | the IOTA island list (CQRLOG loads it into MySQL) |
| `sat_name.tab` | satellite short name → full name |
| `prop_mode.tab` | ADIF propagation modes |
| `ContestName.tab` | ADIF contest id → human name |

`ContestName.tab` is not mentioned in the upstream README at all, and CQRLOG
only installs it after a manual country-file import.

### Not in this repository

`lotw1.txt` (LoTW users), `eqsl.txt` (eQSL AG users), `MASTER.SCP` (super check
partials) and `qslmgr.csv` (QSL managers) are part of the upstream set but play
no part in resolving a callsign to a country. They are also large and highly
volatile — a single refresh rewrites tens of thousands of lines. They stay with
CQRLOG.

Storing them is not the only way to ship them, though.
`../tools/build-cty-archive.sh` fetches the first three from their live sources
when it assembles a distributable `cqrlog-cty.tar.gz`, so a complete archive can
be produced without any of that churn landing in git history. `qslmgr.csv` has
no such source here and is simply absent.

## Refreshing

*Historical: there will be no further upstream releases. Kept in case OK1RR
(or a successor) publishes one again.* A refresh would overwrite the
**Local changes** below; each would then have to be re-applied, or dropped
if the new release already covers it.

Unpack the upstream tarball and copy the files in. Nothing is generated,
transformed or normalised, so the files here stay byte identical to what was
shipped.

```sh
tar xzf cqrlog-cty260205.tar.gz -C /tmp/cty
cp /tmp/cty/{Country.tab,CallResolution.tbl,AreaOK1RR.tbl,CountryDel.tab,\
Exceptions.tab,Ambiguous.tbl,us_states.tab} data/dxcc/
cp /tmp/cty/{iota.tbl,sat_name.tab,prop_mode.tab,ContestName.tab} data/extra/
chmod 0644 data/dxcc/* data/extra/*
```

Then, in this order:

```sh
cd parsers/pascal && make test
```

`tSmoke` pins the number of marks the tables load to, so a refresh that
silently loses half a file fails there — and so does one that reverted the
local changes, since together they are 2540 marks. Beyond that the suite tests
behaviour, not data, so it will not tell you which callsigns changed meaning.

If it fails on the mark count, re-apply the changes from **Local changes** and
run it again before looking any further.

If you want to know that, diff the resolutions before and after:

```sh
# before replacing the files
tools/dxcclookup --csv calls.csv > /tmp/before.csv
# after
tools/dxcclookup --csv calls.csv > /tmp/after.csv
diff /tmp/before.csv /tmp/after.csv
```

where `calls.csv` is a `date,callsign` export from a log. Worth doing for a big
refresh, and worth skipping for a routine one.

`chmod 0644` is not cosmetic: the upstream tarball unpacks with the executable
bit set on plain data files.

**Replace all files at once.** The upstream README is emphatic about this, and
it is right: the tables cross-reference each other, and mixing versions
desynchronises them.

## Notes carried over from upstream

- Geographic coordinates use **WGS 84 in decimal notation**, not
  minutes/seconds.
- Several operations are deliberately not creditable for DXCC — stations aboard
  ships and museum ships, drifting ice, arctic ski expeditions. These carry
  `=0` as their ADIF.
- Do not hand-author country files. The upstream README warns that malformed
  ones cause crashes and wrong statistics; the parser here is more robust about
  it, but the statistics are still wrong.
- After updating country files in CQRLOG, run "Rebuild DXCC statistics".

## Local changes

Every departure from OK1RR's last release, in the order made. Since nobody
upstream maintains the set any more, new corrections go here: edit the file
directly (keep its LF line endings and Latin-1 bytes; never reformat), add a
section below, write the reasoning up in `docs/proposals/`, and update the
pinned counts in the smoke tests of all three parsers.

### 1. Czech call areas, 1993-01-01 to 2005-04-30

Two lines added to `AreaOK1RR.tbl`, immediately after the
`Czech Republic, Full License` entry:

```
OK1[A-Z]% OK1[A-JL-NPQS-Z]%%|Czech Republic, Bohemia|EU|-1|50.07N|14.42E|28|15||R|1993/01/01-2005/04/30=503
OK2[A-Z]% OK2[A-JL-NPQS-Z]%%|Czech Republic, Morava & Silesia|EU|-1|49.20N|16.61E|28|15||R|1993/01/01-2005/04/30=503
```

Without them a plain OK callsign in that window resolves to "Czech Rep.,
Special & Contest Station" rather than Bohemia or Morava & Silesia, because a
shorter wildcard mark outranks the finer area entries and nothing valid before
2005-05-01 beats it. The ADIF is 503 either way, so DXCC standings were never
affected — only the country string, which is what the log shows.

Reasoning, evidence and the boundary table are in
[../docs/proposals/ctyfiles-ok-license-gap-1993-2005.md](../docs/proposals/ctyfiles-ok-license-gap-1993-2005.md).

### 2. India: new VU2x / VU3x series, and General / Restricted Grade

In `AreaOK1RR.tbl`, two lines added immediately before the
`VU## 8[T-Y]## A[T-W]## V[TVW]##|India, Special Station` entry, and OK1RR's
`VU2 VU3|India|…|=324` line split in two:

```
VU2[1-9]%%|India, General Grade|AS|-5.5|29N|77E|41|22||R|2025/06/25-=324
VU3[1-9]%%|India, Restricted Grade|AS|-5.5|29N|77E|41|22||R|2025/06/25-=324
…
VU2|India, General Grade|AS|-5.5|29N|77E|41|22||R|=324
VU3|India, Restricted Grade|AS|-5.5|29N|77E|41|22||R|=324
```

Since 2025-06-25 WPC issues new licences as VU21–VU29 + two letters (General
Grade, e.g. VU22DX) and VU31–VU39 + two letters (Restricted Grade, e.g.
VU33AC). Upstream had nothing for them, so they fell
to `VU##`, "India, Special Station". The split also changes the string for
every existing VU2 / VU3 call from plain "India" to the grade. ADIF is 324
throughout, so DXCC standings are unaffected. Reasoning and sources in
[../docs/proposals/ctyfiles-india-vu22-vu33-2025.md](../docs/proposals/ctyfiles-india-vu22-vu33-2025.md).

### 3. CQ/ITU zones for 2141 callsigns (AD1C + FCC ULS)

A sorted block of 2141 exact entries appended to the end of
`CallResolution.tbl`, valid from `2026/01/01-` (31 of them from a later date,
when the FCC issued the call to its current holder), e.g.:

```
=K8OM|USA - IA|NA|7|41.08N|96.40W|07|04||R|2026/01/01-=291
```

AD1C's `cty.dat` (CTY-3639) lists stations whose CQ/ITU zone differs from
what their prefix implies. These are the ones our tables put in the same DXCC
entity but in a different zone. For the 2030 US calls the state comes from the
FCC ULS and is named in the country string; the other 111 keep our string.
Only zones (and for the US the state) change; no ADIF moves. Generated by
`tools/ad1c-zones.py`, which can be rerun for later AD1C releases. Details,
the 9 calls held back and the procedure in
[../docs/proposals/ctyfiles-zones-ad1c-2026.md](../docs/proposals/ctyfiles-zones-ad1c-2026.md).

### 4. AD1C review: prefixes, held-back zone calls, US-family entities

- `AreaOK1RR.tbl`, 9 lines appended for prefixes we did not know: P6–P9
  (DPR of Korea), 6C (Syria), S8 (South Africa, from 1994-04-28), ZR8 / ZT8 /
  ZU8 (Marion), HE0 (Liechtenstein), TE9 (Cocos Island), PJ0 (Sint Maarten,
  from 2010-10-10), and U8 / U8[F-G] (Russia, from 1993 / 2011-12-01).
- `AreaOK1RR.tbl`, OK1RR lines changed: the 14 `U8x%|Uzbekistan, …, World
  War II. Veteran` lines now end on `1992/12/31` (they made current Russian
  U8 calls Uzbek), and `U2[DEFHJKMNUVXYZ]|…Moscow Territory` lost F and K,
  which are Kaliningrad.
- `CallResolution.tbl`: 6 of the 9 calls held back in change 3 (KU0D,
  KE7LBB, VA2WMA, VE2CSI, VE2EKA, VY0ERC). The four Canadian lines sit
  immediately **before** OK1RR's grouped line for the same call, so they win
  the tie while valid.
- `CallResolution.tbl`, appended: 199 US-family entity corrections (a KL7 call
  living in Texas, a W2 in Hawaii …), each one confirmed by the FCC ULS
  address, plus VK9DS (Christmas Island) and 3Y6BUA (Antarctica), which
  AD1C's release history dates.

Generated where it says so by `tools/ad1c-us-entities.py`. Details, and
everything deliberately left alone, in
[../docs/proposals/ctyfiles-ad1c-review-2026.md](../docs/proposals/ctyfiles-ad1c-review-2026.md).

### 5. AD1C review, second pass: UK Intermediate, dated special calls

- `AreaOK1RR.tbl`, appended: UK Intermediate licences, which Ofcom has issued
  as M8 / M9 + 3 letters since October 2025 (`M[89][A-Z]%%`, `MM[89]…`,
  `MW[89]…`, …, from 2025-10-13; before that the lines answer nothing and
  OK1RR's contest-call lines stay in charge), and the regional M7 Foundation
  series (`MM7[A-Z]%%`, `MW7…`, …, from 2008-05-13 like OK1RR's `M6 M7`).
- `CallResolution.tbl`, appended: 9 US calls held back in change 4 whose ULS
  address agrees with AD1C, bounded by the last address change and the
  cancellation; 22 UK calls AD1C places in Scotland, Wales, Northern Ireland
  or the Isle of Man where a public listing confirms it; 38 special,
  DXpedition and resident calls with researched operating dates.
- `CallResolution.tbl`: three `=TO5M|St. Martin Island` lines inserted
  **before** OK1RR's undated `=TO5M|Martinique`, which would otherwise win
  every tie.

Details in part 4 of
[../docs/proposals/ctyfiles-ad1c-review-2026.md](../docs/proposals/ctyfiles-ad1c-review-2026.md).

### 6. New licence classes from national callsign schemes (2023–2024)

`AreaOK1RR.tbl`, 4 lines appended. Each one only renames the licence class;
no DXCC entity moves.

- `DN9[A-Z][A-Z][A-Z]` → *"Federal Republic of Germany, Class N"*, from
  2024-06-24 (BNetzA class N; OK1RR had DN9 as a training class).
- `9W3[A-Z][A-Z][A-Z]` → *"West Malaysia, Class C (nationwide, may be East
  Malaysia)"*, from 2023-07-24 (MCMC guideline; OK1RR: special station).
- `5Z1[A-Z][A-Z]` / `5Z2[A-Z][A-Z]` → *"Kenya, Foundation / Intermediate
  License"*, from 2024-02-01 (CA guidelines; OK1RR: special event station).

Survey of the other administrations, and what was left alone, in
[../docs/proposals/ctyfiles-prefix-schemes-2026.md](../docs/proposals/ctyfiles-prefix-schemes-2026.md).

### 7. AD1C CTY-3640 (21 December 2026)

`CallResolution.tbl`, 41 lines appended, 6 entries closed. Nothing is
deleted: an entry AD1C no longer carries keeps its window.

- 25 zone corrections (`tools/ad1c-zones.py`) and 4 US-family entity
  corrections (`tools/ad1c-us-entities.py`). These start on the release date,
  2026-12-21, not on 2026-01-01: AD1C learned of them in this release.
- KM7INS (Hawaii) and W0MUD (Alaska), dated windows ending the day before
  the FCC cancelled the licence.
- Dated special calls: GB0WWA / GB1WWA / GB9WWA (Isle of Man, Guernsey,
  Jersey, January 2026 and January 2027), the New Year calls R027NY (European
  Russia), UE27X and UE27Z (Asiatic Russia) to 2027-01-10, and VK9/OE3GEA
  (Cocos, 2027-01-19 to 01-22).
- Closed: W5WTX (cancelled), AF4LL (moved to MD), and R7HJ/0, R9LY/P,
  RU9MV/0, VE2ZL on 2026-12-20, the day before AD1C removed them.

Details, and the calls left alone, in
[../docs/proposals/ctyfiles-ad1c-cty3640.md](../docs/proposals/ctyfiles-ad1c-cty3640.md).

### 8. AD1C CTY-3641 (24 December 2026)

`CallResolution.tbl`, 47 lines appended, 1 entry closed.

- `W1AW/<area><state>` (W1AW/7AZ, W1AW/9WI, ...) for the ARRL America250
  finale, valid 2026-12-23 to 2026-12-31. Without them W1AW/4AL resolved to
  Mexico, W1AW/4KY to Azerbaijan, and the rest to the W1 state group.
- Closed: R9CS/P on 2026-12-23, the day before AD1C removed it.

Details, and the calls left alone, in
[../docs/proposals/ctyfiles-ad1c-cty3641.md](../docs/proposals/ctyfiles-ad1c-cty3641.md).

### Pinned counts

`tSmoke.PlainTableLoads` pins the mark count at 24100, 2540 higher than
OK1RR's last release (4 + 2 + 2141 + 218 + 83 + 4 + 41 + 47). The Python and Go
smoke tests also pin the distinct description count at 9365 (OK1RR: 9056).
