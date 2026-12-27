# AD1C CTY-3641: W1AW/<area><state> for the America250 finale

**Status: APPLIED 2026-12-27** to `data/dxcc/CallResolution.tbl` — local
change 8 in [../../data/README.md](../../data/README.md). Follows
[ctyfiles-ad1c-cty3640.md](ctyfiles-ad1c-cty3640.md).

Sources: AD1C CTY-3641 (24 December 2026, `VER20261224`), FCC ULS
`l_amat.zip` of 20 December 2026, and ARRL's
[All States On Board](https://www.arrl.org/news/all-states-on-board-for-arrl-america250-grand-finale-december-23-31)
announcement.

`ad1c-zones.py` and `ad1c-us-entities.py`, run with `--since 2026/12/24`,
write nothing. They report the W1AW calls as "not active in FCC ULS", because
the portable forms are not licences, so the lines below are made by hand.

## Added (47 marks)

ARRL's America250 finale runs from 0000 UTC on 23 December to 2359 UTC on
31 December 2026. Several W1AW portables share a call area, so the suffix
carries the state: `W1AW/9WI`, `W1AW/1CT`.

Our tables answered these wrongly:

| call | before | why |
|---|---|---|
| W1AW/4AL | Mexico (50) | the suffix `4AL` is taken as a prefix, 4A |
| W1AW/4KY | Azerbaijan (18) | the suffix `4KY` is taken as a prefix, 4K |
| the other 45 | `USA - CT,MA,ME,NH,RI,VT` | the suffix is dropped, leaving W1AW |

Each call AD1C lists gets an exact entry: `USA - <state>`, the coordinates of
the state group, AD1C's zones, valid 2026/12/23-2026/12/31. The window is
ARRL's, not the release date. Outside it nothing changes.

The two ADIF moves (4AL, 4KY) rest on ARRL's announcement as well as AD1C.

Not added: California, Alaska and Hawaii. AD1C does not list them in this
form, and no source was found for the calls used there.

## Removed by AD1C

| call | action | basis |
|---|---|---|
| R9CS/P | closed on 2026-12-23 | as for the portables in CTY-3640; plain R9CS gives the same answer |
| WB7N | left open | ULS: active, Kailua Kona HI |
| KN4ICW | left open | ULS: active, Anchorage AK |
| R9OAR/1 | nothing to do | no entry of ours; resolves to European Russia |

## Counts

Mark count 24053 → 24100 (+47). Distinct descriptions 9318 → 9365.
