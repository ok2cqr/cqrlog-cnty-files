# AD1C CTY-3640: zones, US entities, dated special calls, closed entries

**Status: APPLIED 2026-12-22** to `data/dxcc/CallResolution.tbl` — local
change 7 in [../../data/README.md](../../data/README.md). The first follow-up
release after [ctyfiles-zones-ad1c-2026.md](ctyfiles-zones-ad1c-2026.md) and
[ctyfiles-ad1c-review-2026.md](ctyfiles-ad1c-review-2026.md), which used
CTY-3639.

Sources: AD1C CTY-3640 (21 December 2026, `VER20261221`), FCC ULS
`l_amat.zip` of 20 December 2026.

## Procedure

```sh
tools/ad1c-zones.py CTY_DIR FCC_DIR --since 2026/12/21 --lines zones.tbl --report zones.txt
tools/ad1c-us-entities.py CTY_DIR FCC_DIR --since 2026/12/21 \
    --release-date 2026/12/21 --release-calls <US calls of HISTORY.TXT> \
    --lines ent.tbl --report ent.txt
```

`--since` is the **release date**, not 2026-01-01 as in the first pass. Two
reasons:

- It is also the lookup date. With 2026-01-01 the tools report calls whose
  existing entry starts later (KU0D from 2026-06-18, 3Y6BUA from 2026-11-30)
  as unhandled and write a duplicate.
- Every call the tools now find is new in this release: AD1C did not know
  of the move before 2026-12-21, so neither do we. This is the rule
  `ad1c-us-entities.py` already applied to `--release-calls`.

Rerunning both tools on the patched tables writes nothing.

## Added (41 marks)

### Zone corrections: 25

Written by `ad1c-zones.py`, all from 2026-12-21: 23 US calls with the FCC
state (AC6J, AC9C, AF5ID, AG0K, AI6YY, K0UE, K4WTD, K7AP, KC0BRA, KF8HCS,
KI8GM, KQ4VNJ, KQ4ZIP, KY2AME, KY4WW, N2RRA, N3FAA, N3RCB, N4KGY, NQ6N,
W0RXC, W4ENN, W9SWH), plus two Russians:

- `R036Z`: CQ 19 / ITU 34. In the second pass we kept our Asiatic answer
  against AD1C's European one (QRZ.ru: Primorsky). CTY-3640 has now moved it
  to Asiatic Russia, so AD1C agrees with us, and its Far East zones are
  applied.
- `R2ET/9`: CQ 18 / ITU 31.

KU0D, "CQ zone 5, not 4" in this release, is already right in our tables
(`USA - FL` from 2026-06-18, second pass).

### US-family entities: 4 by the tool, 2 by hand

`ad1c-us-entities.py`, from 2026-12-21: K9MEW and KE7ELS (Hawaii), N2JVO
(US Virgin Islands), NH7A (`USA - CA`). The FCC address agrees with AD1C for
all four.

By hand, using the second pass's rule for licences cancelled after a move
(from the last address action to the day before cancellation, where the
ULS address agrees with AD1C):

| call | entity | window | ULS |
|---|---|---|---|
| KM7INS | Hawaii | 2026-12-05 – 2026-12-07 | issued 11-17 as a 7-land sequential call, modification 12-03, address update 12-05, HI, cancelled 12-08 |
| W0MUD | Alaska | 2026-11-26 – 2026-12-14 | address update 11-26, Tok AK, cancelled 12-15 |

Held back: **WF1A** (AD1C Hawaii; ULS: active licence in Berkeley, CA).

### Dated special calls: 10

| call | entity | window | basis |
|---|---|---|---|
| GB0WWA | Isle of Man | 2026-01-01 – 01-31, 2027-01-01 – 01-31 | RSGB World Wide Award calls; WWA runs 1–31 January (hamaward.cloud rules for 2027; 2026 QSL listings at qsl.net/va3rj) |
| GB1WWA | Guernsey | same | same |
| GB9WWA | Jersey | same | same |
| R027NY | European Russia | 2026-12-21 – 2027-01-10 | Russian New Year marathon (Miller DX Club / Rostov), runs to 2027-01-10; AD1C says European, we said Asiatic |
| UE27X, UE27Z | Asiatic Russia, CQ 19 / ITU 34 | 2026-12-21 – 2027-01-10 | same marathon; AD1C's zones |
| VK9/OE3GEA | Cocos (Keeling) | 2027-01-19 – 01-22 | DXZone announcement; we answered Austria |

Each WWA call gets two lines, one per edition. Between editions the calls
fall back to *United Kingdom, Special Station*. The New Year calls start on
the release date, because the marathon's start date was not published.

Not applied, for want of any source: GB0DXQSL and M0KTC (AD1C: Scotland),
IR0AWW (Sardinia), EA6SA/P (Spain; we say Balearic). The others added to
CTY-3640 (DE, EA1RCI/P, EA6SX/8, EA8RM/P, TO2FY, GB4WWA, GB6WWA, GB8WWA,
IR0WWA, the LU portables, the rest of the Russian specials, RY0AAN/P,
R9JAY/0) already resolve to AD1C's entity, and where AD1C gives zones, to
its zones as well.

## Closed (6 entries)

CTY-3640 removed a number of calls. Entries of ours are **not deleted**:
their validity is closed, so QSOs inside the window keep their answer.

| call | closed on | basis |
|---|---|---|
| W5WTX | 2026-12-11 | ULS: cancelled 2026-12-12 |
| AF4LL | 2026-12-17 | ULS: address update 2026-12-18, now MD (we had KY) |
| R7HJ/0, R9LY/P, RU9MV/0 | 2026-12-20 | removed by AD1C; portable operations, nothing else to go on |
| VE2ZL | 2026-12-20 | removed by AD1C |

Left open:

- 19 US zone calls AD1C removed (AC2K, K3JWI, K4KSV, K4UY, K5AGC, K5WK,
  K9IA, K9SF, K9WZB, KD5PCK, KF7CG, KI4NG, KQ4YGJ, KX4PR, W0GUY, W5BMO,
  W8BAR, WB0NDY, WU5SKY). The FCC licence is active with the same state our
  entry names, so the zones still hold. AD1C probably dropped them for
  another reason, such as falling out of the SCP database.
- M9SAE (Wales): confirmed by a public listing in the second pass.
- KE7LBB, W4MIC, K1D, K7D, KB1RHJ, KF3BJ, TO1O, R80SAA: already closed.
- OK1RR's own lines for 9M4CHQ and GB0GDS (grouped, undated): untouched.

## Counts

Mark count 24012 → 24053 (+25 zone, +4 tool entity, +2 hand entity, +10
dated special). Distinct descriptions 9284 → 9318.
