# India: new VU2x / VU3x series, and General / Restricted Grade

**Status: APPLIED 2026-12-11** to `data/dxcc/AreaOK1RR.tbl` — local change 2
in [../../data/README.md](../../data/README.md). OK1RR no longer maintains the
tables, so this is maintained here rather than sent upstream.

## What changed in India

Since **2025-06-25** the WPC Wing issues new amateur licences in a new format;
existing callsigns are unchanged and stay valid.

| grade | old format | new format | examples |
|---|---|---|---|
| General    | VU2 + 2–3 letters (e.g. VU2TO)  | **VU21–VU29** + 2 letters | VU22DX, VU25GA, VU29IG |
| Restricted | VU3 + 2–3 letters (e.g. VU3LMS) | **VU31–VU39** + 2 letters | VU32AB, VU33AC, VU38AP |

The primary source is Jose Jacob VU2JOS (NIAR), *New Callsign prefixes for
Radio Amateurs in India* — https://qsl.net/vu2jos/New_Bio.pdf:

> General Grade: VU21-VU29 series followed by 2 letter suffixes
> Restricted Grade: VU31-VU39 series followed by 2 letter suffixes

It lists 35 newly issued calls (VU22AR … VU38AP); every one is VU2x or VU3x
followed by exactly two letters. VU20 and VU30 are not used.

Secondary reports, some of them wrong in detail — notably "VU33ABS" (three
letters) and "VU22–VU29 / VU32–VU39", both contradicted by the document above:

- Amateur Radio Newsline, 2025-07-31 —
  https://www.arnewsline.org/news-text/2025/7/31/india-sweden-introduce-new-callsign-suffixes-prefixes
- DXNews, *VU22DX – VU29AR – VU33ABS* —
  https://dxnews.com/forum/forum/amateur-radio-news/65709-vu22dx-vu29ar-vu33abs
- Wikipedia, *Call signs in India* — https://en.wikipedia.org/wiki/Call_signs_in_India

Not checked against the WPC notice itself; the date (25 June 2025) is
VU2JOS's, and the secondary sources agree.

## The problem

Upstream's India block in `AreaOK1RR.tbl` ends:

```
VU## 8[T-Y]## A[T-W]## V[TVW]##|India, Special Station|...|R|=324
VU[2-3]%%/F1 VU[2-3]%%%/F1|India, Special Station (Formula 1 Car Racing)|...|R|=324
VU[156890]|India, Special Station|...|R|=324
VU2 VU3|India|...|R|=324
```

`VU##` (four positions) beats `VU2` (three), so every new call lands on
*"India, Special Station"*. ADIF is 324 either way — DXCC standings are not
affected, only the country string.

## The fix

Two lines inserted before the `VU##` entry, and OK1RR's `VU2 VU3|India` line
split by licence grade:

```
VU2[1-9]%%|India, General Grade|AS|-5.5|29N|77E|41|22||R|2025/06/25-=324
VU3[1-9]%%|India, Restricted Grade|AS|-5.5|29N|77E|41|22||R|2025/06/25-=324
...
VU2|India, General Grade|AS|-5.5|29N|77E|41|22||R|=324
VU3|India, Restricted Grade|AS|-5.5|29N|77E|41|22||R|=324
```

- VU2 is General Grade and VU3 Restricted Grade in both the old and the new
  format, so the description names the grade instead of plain "India". This
  also changes the string for every existing VU2 / VU3 call already logged —
  intentionally; ADIF stays 324.
- `[1-9]` counts as one position, so `VU2[1-9]%%` (6) is longer than `VU##`
  (4) and wins outright.
- Marks match a **prefix** of the callsign, so the two `%` do not cap the
  suffix length: a longer suffix (VU22ABC) still lands on the grade. Nothing
  shorter than two letters is caught.
- Dated `2025/06/25-` so that a VU2/VU3 + digit special call from before the
  change keeps resolving as a special station.

## Verified behaviour

`tools/dxcclookup --explain`, before → after:

| call | date | before | after |
|---|---|---|---|
| VU21AB       | 2026-12-01 | Special Station (`VU##`) | General Grade (`VU2[1-9]%%`) |
| VU22DX       | 2026-12-01 | Special Station | General Grade |
| VU29IG       | 2026-12-01 | Special Station | General Grade |
| VU22DX/P     | 2026-12-01 | Special Station | General Grade |
| VU31AB       | 2026-12-01 | Special Station | Restricted Grade (`VU3[1-9]%%`) |
| VU33AB       | 2026-12-01 | Special Station | Restricted Grade |
| VU38AP       | 2026-12-01 | Special Station | Restricted Grade |
| VU2TO        | 2026-12-01 | India | General Grade (`VU2`) |
| VU3LMS       | 2026-12-01 | India | Restricted Grade (`VU3`) |
| VU33AB       | 2024-01-01 | Special Station | Special Station (unchanged) |
| VU20AB, VU30AB | 2026-12-01 | Special Station | Special Station (unchanged) |
| VU2F1/F1     | 2026-12-01 | Special Station (F1) | unchanged |
| VU4AN/VU2ABC | 2006-04-15 | Andaman & Nicobar | unchanged |

ADIF is 324 in every row.

## Open points

- Whether WPC ever issues VU20 / VU30 as ordinary calls (VU2JOS says no).
