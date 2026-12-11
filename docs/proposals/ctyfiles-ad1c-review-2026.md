# AD1C review: missing prefixes, held-back zone calls, US-family entities

**Status: APPLIED 2026-12-11** — local change 4 in
[../../data/README.md](../../data/README.md). Follows
[ctyfiles-zones-ad1c-2026.md](ctyfiles-zones-ad1c-2026.md) and uses the same
AD1C release (CTY-3639, 30 November 2026) and FCC ULS download
(6 December 2026).

Every `cty.dat` token was resolved by our engine and its DXCC entity compared
with AD1C's (`cty.csv` carries the ADIF number). Prefixes matched 97 %, exact
calls 88 %. The three parts below deal with what was left over.

## 1. Prefixes (`AreaOK1RR.tbl`)

### Added: allocations our tables did not know

Checked with realistic calls (`P61BA`, `6C1A`, …); each resolved to nothing.

| line | basis |
|---|---|
| `P[6-9]\|DPR of Korea\|…\|1995/05/14-=344` | ITU P5A–P9Z; validity copied from P5 |
| `6C\|Syria\|…\|=384` | ITU 6CA–6CZ, beside YK |
| `S8\|South Africa\|…\|1994/04/28-=462` | ITU S8. Before that date OK1RR's Transkei line answers, unchanged |
| `ZR8 ZT8 ZU8\|Prince Edward & Marion Islands\|…\|1989/01/01-=201` | as OK1RR's ZS8 |
| `HE0\|Liechtenstein\|…\|=251` | AD1C |
| `TE9\|Cocos Island\|…\|=37` | AD1C |
| `PJ0\|Sint Maarten\|…\|2010/10/10-=518` | AD1C. Our own `=PJ0DX` 2018–2023 is Sint Maarten too; before 2010-10-10 OK1RR's Curaçao line answers, unchanged |

### Fixed: Russian U8 and U2

- **U8 + letter** resolved to undated *"Uzbekistan, …, World War II.
  Veteran"* lines (14 of them), so a current Russian `U8AA` came out as
  Tashkent. The U block has been Russia's since the USSR; OK1RR's other U8
  Uzbekistan lines already end on 1992-12-31. The 14 veteran lines now end
  there too. Two lines take over, mirroring OK1RR's `R8 R9|Russia (Asiatic),
  Siberia` and its Perm entries: `U8` → Asiatic Russia from 1993-01-01, and
  `U8[F-G]` → European Russia (Perm) from 2011-12-01. Club Log's account of
  the 2010 Russian scheme puts U8 with F, G or X in European Russia
  (https://clublog.freshdesk.com/support/solutions/articles/54015-russian-callsign-update-2010).
- **U2F / U2K** resolved to *"Moscow Territory"*: the undated line
  `U2[DEFHJKMNUVXYZ]` included F and K, which OK1RR itself assigns to
  Kaliningrad (`U2[FK]` from 2010, `U2F` before). F and K were removed from
  the Moscow line; `U2FA` is now Kaliningrad on both sides of 2010.

### Left as they are

- **H5, S4, V9**: AD1C says South Africa, undated. OK1RR has dated Bantustan
  entries (Bophuthatswana, Ciskei, Venda, 1976–1994, ADIF 462), and the
  prefixes are unallocated afterwards. Ours is the better answer.
- **PO**: ITU allocates PKA–POZ to Indonesia, but OK1RR lists PO with Brazil's
  special and contest prefixes. Not changed without a source for either use.
- **SS**: ITU splits it (SSA–SSM Egypt, SSN–STZ Sudan) by the third letter,
  which a call like SS1A does not have. AD1C says Egypt, OK1RR Sudan.
  Unresolved.

## 2. The 9 calls held back from the zone corrections (`CallResolution.tbl`)

| call | outcome |
|---|---|
| KU0D | `USA - FL`, CQ 5 / ITU 8, **from 2026-06-18**. ULS: the MN licence expired in 2016, a new one with a Florida address was issued 2026-06-18; AD1C's CQ 4 is the old address |
| KE7LBB | `USA - WY`, AD1C's CQ 4 / ITU 7, **2026-01-01 to 2026-12-01**: ULS shows it cancelled on 2026-12-01 |
| VA2WMA, VE2CSI, VE2EKA | OK1RR's *"Canada, Quebec (QU)"*, with AD1C's ITU 4 instead of 9, from 2026-01-01 |
| VY0ERC | OK1RR's *"Canada, Eureka, …"*, with AD1C's ITU 75 instead of 2, from 2026-01-01 |
| W4TLK | not added: cancelled in ULS in 2020 |
| N5DX | not changed: active licence in Arkansas (CQ 4), which is what we answer. AD1C's CQ 5 may be a correction sent in by the operator; nothing to check it against |
| VY0PW | not changed: AD1C's CQ 4 / ITU 3 is western Canada, while OK1RR has the call as Nunavut. A line with both would contradict itself |

The four Canadian calls already have exact entries in OK1RR's grouped lines.
Two exact entries for one call tie, and the first in the table wins, so the
new lines are inserted **immediately before** OK1RR's line. From 2026 they
win; for earlier dates they are not valid and OK1RR's entry answers, as
before (VE2CSI in 2020: ITU 9).

## 3. Exact calls in a different entity

321 exact calls disagree on the entity.

### US family: 201 applied

AD1C lists US licensees who are not where their prefix says: a KL7 call in
Texas, a W2 call in Hawaii, and so on. An entry is written **only if the
licensee address in the FCC ULS confirms AD1C's entity** (AK → Alaska,
HI → Hawaii, PR → Puerto Rico, VI, GU, MP, AS; the 48 + DC → USA).

| AD1C entity | written |
|---|---|
| United States | 89 |
| Alaska | 56 |
| Hawaii | 28 |
| Puerto Rico | 12 |
| Guam | 6 |
| US Virgin Islands | 6 |
| Mariana Islands | 2 |

- USA lines name the state (`=AL3X|USA - MD|…=291`), as in the zone
  corrections; the others take our own string for the entity (`Hawaii`,
  `Puerto Rico`, …). Zones are AD1C's.
- Valid from 2026-01-01, or from the ULS issue date when later. N1GU (Guam)
  and WK1K (Hawaii) are listed as changed in this release's HISTORY.TXT, so
  they start on 2026-11-30.
- Generated by [`tools/ad1c-us-entities.py`](../../tools/ad1c-us-entities.py).
  Rerunning it on the patched tables writes nothing, and with the block
  removed it reproduces the block byte for byte.

**Held back (29):**

- 5 where the ULS address contradicts AD1C: KH7X (AD1C USA, ULS HI), NH8S
  (USA / AS), N6VHF and WV6K (Hawaii / CA), KH6WI (Alaska / HI).
- 24 not active in ULS: AH6FF, AH6SU, AL1VE, G8ERJ, KH6ND, NH6PK, NL7XM/B,
  WH6AQ, WP3ME (AD1C: USA); KH6KK, KO6JHQ, W4MIC (Guam); AC1WV, KD7WJM,
  KH0WJ, KK7OMR (Hawaii); K1D, K4V, K7D, KB1RHJ, KB1RUQ, KF3BJ, KI5JBR,
  NP2R/4 (Puerto Rico). Several are 1×1 special-event calls, which ULS does
  not hold.

### Dated by this release: 2 applied

HISTORY.TXT for CTY-3639 dates two non-US changes, so they start on
2026-11-30:

- `=VK9DS|Christmas Islands|…=35` (moved from Cocos in this release; our
  answer was *"Australia, Special Station"*)
- `=3Y6BUA|Antarctica|…|67|38||R|2026/11/30-=13` (new; we had nothing)

### Not applied: about 90 DXpedition and special calls

The rest are one-off operations: VK0EK (Heard), VK0MQ (Macquarie), TX3X
(Chesterfield), TX5S (Clipperton), TX5EU (Austral), 3Y0X (Peter I),
3Y/LB5SH (Bouvet), VP6A (Ducie), E51MWA (North Cook), HF0PAS (South
Shetland), LU1DMZ/Z (South Orkney), TO1O, TO5M, TO5T (St. Martin), TO7K
(Réunion), the Cocos calls VK9BSA, VK9DEE, VK9FISH, VK9AFP (Christmas),
Sardinian II0/IP0/IQ0 calls, Russian R330/R80/R85/R036 specials, Kaliningrad
R2MWO and RA/EU1FY, UK GB/G/M8/M9 calls AD1C places in Scotland, Wales,
Northern Ireland or the Isle of Man, and a few more.

AD1C gives no dates, and for these the date is the whole question: VK0EK was
on the air only in 2016, so an entry from 2026 changes nothing, while an
undated one is wrong as soon as the call is reused. VK9DS has just shown that
reuse happens. Each needs its operating dates looked up.

Also left alone: `=VERSION`, AD1C's version marker (it resolves to
whichever entity is the release's version entity, here Samoa); `=RA0LQ/MM`,
because maritime mobile carries no DXCC country; and `=4Y1A`, `=C7A`, which
AD1C puts in Austria / Vienna Intl Ctr while OK1RR has them as UN
organisations with no DXCC credit.

## Counts

Mark count 23707 → 23925 (+11 prefix marks, +6 held-back zone calls, +201
entity corrections). Distinct descriptions 9185 → 9220.
