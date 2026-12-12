# AD1C review: missing prefixes, held-back zone calls, US-family entities

**Status: APPLIED 2026-12-11, second pass 2026-12-12** — local changes 4
and 5 in [../../data/README.md](../../data/README.md). Follows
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

### Not applied in the first pass: about 90 DXpedition and special calls

(Taken up in part 4, which also corrects this count: several of these
already had dated entries of OK1RR's and only showed up because the
comparison ran on 2026-11-30.)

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

## 4. Second pass (2026-12-12)

### The 29 held-back US calls

Read again against the ULS history (`HS.dat`). Most "not active" calls were
cancelled in October–December 2026, a few weeks after an address update:
the pattern of someone who moved to Guam, Hawaii or Puerto Rico and then
took a vanity call there. AD1C saw the old call on the air from the new
place. Where the ULS address agrees with AD1C, an entry runs **from the
last address action (or 2026-01-01) to the day before cancellation**:

| call | entity | window | ULS |
|---|---|---|---|
| AL1VE | USA - WA | 2026-01-01 – 2026-07-10 | WA, cancelled 2026-07-11 |
| KH6KK | Guam | 2026-05-12 – 2026-11-16 | renewal 05-12, GU, cancelled 11-17 |
| W4MIC | Guam | 2026-09-12 – 2026-10-16 | address update 09-12, GU |
| KO6JHQ | Guam | 2026-11-11 – 2026-11-30 | address update 11-11, GU |
| KD7WJM | Hawaii | 2026-11-11 – 2026-11-30 | address update 11-11, HI |
| KK7OMR | Hawaii | 2026-10-30 – 2026-11-17 | address update 10-30, HI |
| KB1RHJ | Puerto Rico | 2026-10-13 – 2026-11-02 | modification 10-13, PR |
| KF3BJ | Puerto Rico | 2026-10-14 – 2026-11-02 | address update 10-14, PR |
| NL7XM/B | USA - PA | from 2026-01-01 | beacon of NL7XM (active, PA; `=NL7XM` already USA - PA) |

Still not applied: AH6FF, AH6SU, KH6ND, NH6PK, WH6AQ, WP3ME, KB1RUQ, KH0WJ
(cancelled or expired before 2026); AC1WV (ULS: CT) and KI5JBR (TX), which
contradict AD1C; KH7X, NH8S, N6VHF, WV6K, KH6WI (ULS contradicts AD1C;
WV6K's ULS record is a new holder in California, so ours is already right);
G8ERJ (not a US call). K1D, K4V, K7D and NP2R/4 are below.

### UK: M8 / M9 are Intermediate licences now

Ofcom stopped issuing the `2` series to Intermediate licensees and issues
**M8 / M9 + 3 letters** instead (live in the licensing portal from
October 2025; OARC: no new `2` calls after 2025-10-13; RSGB news
https://rsgb.org/main/?p=43006, OARC https://wiki.oarc.uk/uk-callsigns,
Ofcom statement of February 2024). OK1RR's `M#%` / `MM#%` … lines made every
one of them a *"Special or Contest Station"*. Since February 2024 the
Regional Secondary Locator is also **optional** for G and M calls, which is
why AD1C lists bare M8/M9 calls of Scottish and Welsh licensees one by one.

Added to `AreaOK1RR.tbl`, from 2025-10-13: `M[89][A-Z]%% ME[89][A-Z]%%`
(England) and `MM`, `MW`, `MI`, `MD`, `MJ`, `MU` + `[89][A-Z]%%`, each
*"<nation>, Intermediate License"*. One-letter contest calls (M8A) keep
OK1RR's answer. While there: the regional **M7 Foundation** series (`MM7`,
`MW7`, …) was missing altogether (`MW7KOD` came out as a contest station);
added from 2008-05-13, as OK1RR dates `M6 M7`.

UK exact calls applied (from 2026-01-01, M8/M9 from 2025-10-13) where a
public listing (HamQTH, RadioID, the RSGB special contest call list) puts the
holder in the nation AD1C names: G0HCQ, G0JCE, G1R, G4WZG, G4X, G5RDX, GB3ANG
(70 cm beacon near Dundee), M3I, M8IYV, M8SNT, M9SRU (Scotland); G0X, G5DXR,
G5MUT, M7KOD, M8FBB, M9LPZ, M9MWZ, M9SAE, M9SAW (Wales); M8TSH (Northern
Ireland); G6ICR (Isle of Man). Not applied for lack of any source: G5RRR,
GB1DAA, GB1RBL, GB5SJ, GB5NCL, M7HPC, M8LAO, M8UAT, M8XZA, M8YPH, M9SNW,
M9YDD, M8CYE, M8ENA, M9TGX, M9YCX, M9SMC, M9WGP.

### Special, DXpedition and resident calls

Dates from AD1C's own release notes, DX Marathon's call notes, NG3K ADXO,
DX-World, 425 DX News, QRZ.ru licence terms and the 1×1 call database.
Already in OK1RR's table with dates, nothing to do: 3Y0X, TX3X, TX5S,
VK0EK, VK0MQ, VP6A, E51MWA (2025), II0ICV (2021), TO5M (SPM 2019).

| call | entity | window | basis |
|---|---|---|---|
| TX5EU | Austral | 2026-03-12 – 03-25 | DX-World, dxmaps |
| 3Y/LB5SH | Bouvet | 2026-03-01 – 03-14 | side call of 3Y0K; outer bound of its log |
| VK9AFP | Christmas | from 2025-09-01 | resident |
| VK9BSA, VK9DEE | Cocos-Keeling | from 2026-04-07 | on the island for work, no QRT seen |
| VK9FISH | Cocos-Keeling | from 2025-12-31 | resident; AD1C re-added it that day |
| E51MWA | North Cook | 2026-10-21 – 11-16 | second Manihiki operation |
| TO7K | Reunion | from 2023-09-01 | resident contest team |
| HF0PAS | South Shetland | from 2026-05-01 | Arctowski, still active |
| LU1DMZ/Z | South Orkney | from 2026-01-21 | Base Orcadas, 2026 season |
| TO1O | St. Martin | 2026-10-24 – 10-25 | CQ WW SSB |
| TO5M | St. Martin | 2022-10-25 – 10-31, 2023-03-04 – 03-05, 2024-03-02 – 03-03 | NG3K, DX-World, 3830; inserted before OK1RR's undated Martinique line |
| HJ0JAP | Colombia (Cesar) | from 2026-06-09 | resident, Aguachica |
| 9M4GKS | East Malaysia (Sarawak) | from 2026-07-19 | resident |
| JD1BPS/1 | Japan (Kanto) | from 2026-02-07 | resident on the mainland |
| AM800CT | Spain | 2026-11-14 – 11-22 | special event |
| EA5IYX/P | Balearic Islands | from 2024-09-01 | resident |
| II0BV, IP0Y, IQ0AAI | Sardinia | from 2026-10-24 / 2023-12-01 / 2022-12-31 | resident, contest call, club station |
| II0ICV | Sardinia | 2026-03-06 – 03-15 | yearly Tavolara event |
| R330BF | Kaliningrad | 2026-10-30 – 11-06 | QRZ.ru licence term |
| R2MWO | Kaliningrad (club) | 2007-01-25 – 2015-09-26 | QRZ.ru licence term; AD1C's entry is the old one |
| R036DX | European Russia (Rostov) | 2026-11-16 – 11-30 | QRZ.ru |
| R80SAA | European Russia (Ryazan) | 2026-10-03 – 10-20 | QRZ.ru |
| R85TOO, R85ZKP | European Russia (Tula) | 2026-12-07 – 12-20 / 12-14 | QRZ.ru |
| UE0DX | **Asiatic** Russia (Primorsky) | 2026-11-16 – 11-30 | QRZ.ru: Nakhodka. AD1C says European; it is wrong here, and so was our oblast (Yevreyskaya AO) |
| K1D, K4V, K7D | Puerto Rico | 2026-10-16 – 10-18, 06-26 – 06-29, 10-20 – 10-25 | 1×1 database grants; other 2026 grants of the same calls are mainland and keep the mainland answer |
| NP2R/4 | Puerto Rico | 2025-02-16, 03-01 – 03-02, 05-25, 06-08, 06-24 | AD1C's dated 2025 entries |

Not applied: R036Z (QRZ.ru: Primorsky, so our Asiatic answer is right and
AD1C's European wrong); RI0SP (drifting station North Pole-42, not Irkutsk,
but no DXCC entity to give it with confidence); R330RTF, R330TF, R330RBF,
RA/EU1FY, UA4RX/1, UA9JTJ/4 (no dates or no location found; AD1C itself
moved UA9JTJ/4 twice in three weeks); TO5T, EA9HU (no source).

Pre-existing, left as found: OK1RR's undated `=TO5M|Martinique` also hides
its own `=TO5M|Reunion 2004/10/23-2004/11/15` line and a duplicate
`=TO5M|St. Martin 2022/10/25-2022/10/31` further down.

Mark count 23925 → 24008 (+14 UK prefix marks, +9 US calls, +60 dated
calls). Distinct descriptions 9220 → 9280.
