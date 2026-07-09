---
title: Airbnb Current Price Sample — Phase 4B
tags:
  - documentation
  - phase-4b
  - current-market-sample
  - selenium
date: 2026-07-03
---

# Airbnb Current Price Sample (Phase 4B)

> [!warning] This is a current market sample — NOT matched to the Kaggle listings
> The historical Kaggle dataset (2021) has no `listing_id` and no `listing_url`.
> No row-level match between this sample and the historical listings is possible,
> and none is claimed. Historical `real_sum` values are **never changed**.
> This sample supports city-level directional comparison only.

**Dashboard disclaimer (verbatim, required on the "Current Price Signal" page):**

> "Current Airbnb price sample is not matched to historical Kaggle listings. It is used only as a directional current market signal."

---

## Why this table exists

The Kaggle base dataset is a static 2021 snapshot. The instructor requires the
project to include an updated/current price signal. Rather than corrupting the
historical data, Phase 4B collects a **separate** small sample of currently
displayed Airbnb search prices per city, stored in its own parquet and (in
Phase 5) its own Gold table `FactCurrentMarketSample` — sharing only the
`DimCity` dimension with the historical `FactListing`, with no join path
between the two fact tables.

---

## Sampling parameters

| Parameter | Value | Notes |
|---|---|---|
| Cities | the 10 project cities | from `city_reference.csv` (the join spine) |
| Guests | 2 | matches the Kaggle 2-guest basis |
| Stay length | 2 nights | matches the Kaggle 2-night basis |
| Check-in window | ~28 days ahead, rolled to next Monday | Mon→Wed weekday stay; configurable in `config.yaml` |
| Target per city | 20–50 visible search results | first-page public results only |
| Passes | exactly one | no retries against blocks, ever |

> [!note] Pricing basis differs from Kaggle despite matching guests/nights
> The Kaggle `real_sum` is a 2021 EUR **booked-stay total**. The current sample
> is a **displayed search price** for one future date window in whatever
> currency Airbnb serves. Same guests and nights ≠ same pricing basis:
> fees/taxes display rules, currency, seasonality, and ranking bias all differ.
> Only rank-order and rough magnitude comparisons are defensible.

---

## Collection method

- Plain Selenium + webdriver-manager Chrome, **headed** (visible browser window),
  default user agent — deliberately detectable, zero evasion.
- One public search URL per city (`?checkin=…&checkout=…&adults=2`). No login,
  no cookies, no session state.
- Human-pace scrolling to render lazily-loaded cards; raw HTML snapshot saved to
  `data/external/airbnb_current_sample/raw/` so parsing can be re-run offline.
- 30–60 s pause between cities. One city at a time. Single pass.
- Run manually: `python -m airbnb_dwh.external.airbnb_current_sample.build_sample`
  (needs `pip install -r requirements-selenium.txt`; never run by the pipeline).

## Ethics & compliance

Hard rules enforced in code and honoured by policy:

- ❌ No login and no login-wall workaround
- ❌ No captcha solving or bypass
- ❌ No stealth drivers, proxy rotation, fingerprint spoofing, or any anti-bot evasion
- ❌ No personal data collected; no host contact; no booking attempts
- ❌ No aggressive or repeated requests; no retries against blocks
- ✅ Raw listing URLs and titles stored **only as sha256 hashes**
- ✅ Any captcha / login wall / block / timeout → collection for that city stops
  and is recorded as `coverage_status = "blocked_or_unavailable"`

> [!important] Known limitation — Airbnb Terms of Service
> Airbnb's ToS restricts automated access to its site. This module exists as a
> tightly-constrained academic exercise (instructor requirement): a small,
> single-pass, fully detectable sample that treats any technical barrier as an
> instruction to stop, not an obstacle to defeat. A run where every city
> returns `blocked_or_unavailable` is a **valid, documented outcome** —
> "collection attempted, access not available."

---

## Output

`data/external/airbnb_current_sample/airbnb_current_price_sample.parquet` (**gitignored**)

| Column | Type | Notes |
|---|---|---|
| `city` | string | one of the 10 project cities |
| `room_type` | string | literal card-text mapping only, else "unknown" — never inferred |
| `scrape_date` | date | run date |
| `check_in_date` / `check_out_date` | date | configured stay window |
| `guests` | int8 | always 2 |
| `current_price` | float32 | displayed total for the stay; NULL if not visible |
| `currency` | string | as displayed; non-null wherever price is non-null |
| `price_per_night` | float32 | current_price / nights |
| `source_name` | string | "airbnb_public_search" |
| `source_url_hash` | string | sha256 — raw URL never stored |
| `listing_title_hash` | string | sha256 — raw title never stored |
| `sample_rank` | Int16 | position in search results |
| `scrape_method` | string | "selenium_headed_no_evasion" |
| `coverage_status` | string | ok / partial / blocked_or_unavailable |
| `notes` | string | e.g. "no price element visible on card" |

Blocked cities emit exactly **one** status row (all price fields NULL), so
per-city coverage is always auditable from the parquet itself.

---

## Coverage by city — v2 collection

Collection run: **2026-07-03** (v2, multi-page), stay window **2026-08-03 → 2026-08-05** (Mon→Wed, 2 guests).
Method: up to 6 result pages per city via the site's own visible "Next" pagination; per-city
deduplication on `source_url_hash` (fallback: title hash + price). Run details in
`run_summary.json` alongside the parquet.

| City | Status | Pages | Parsed | Dupes removed | Kept | Median/night (EGP) |
|------|--------|-------|--------|---------------|------|--------------------|
| Amsterdam | ✅ ok | 6 | 142 | 24 | 118 | 7,524 |
| Athens | ✅ ok | 6 | 120 | 8 | 112 | 3,826 |
| Barcelona | ✅ ok | 6 | 130 | 15 | 115 | 8,076 |
| Berlin | ✅ ok | 6 | 130 | 15 | 115 | 5,278 |
| Budapest | ✅ ok | 6 | 120 | 7 | 113 | 4,420 |
| Lisbon | ✅ ok | 6 | 136 | 6 | 130 | 5,818 |
| London | ✅ ok | 6 | 130 | 12 | 118 | 5,861 |
| Paris | ✅ ok | 6 | 136 | 18 | 118 | 5,794 |
| Rome | ✅ ok | 6 | 130 | 6 | 124 | 5,231 |
| Vienna | ✅ ok | 6 | 120 | 7 | 113 | 4,824 |

**Total: 1,176 samples after removing 118 duplicates, 10/10 cities ok, zero price nulls.**

*(v1, 2026-07-03 single-page, 264 rows, is archived as
`airbnb_current_price_sample_v1.parquet` with its snapshots under `raw/v1/` —
both gitignored.)*

> [!info] All prices are in EGP (Egyptian pound)
> Airbnb localised the display currency to the collection machine's region.
> Because every city shares the same currency, **cross-city rank-order
> comparison is fully valid** within this sample. Absolute comparison to the
> EUR-denominated Kaggle data requires a conversion step that is deliberately
> NOT applied (see Limitations).

> [!note] Parser lessons from this run (kept for reproducibility)
> 1. Normal Airbnb pages mention "captcha" 19+ times inside embedded JS
>    config — block detection must ignore `<script>` content and never flag
>    a page that contains result cards.
> 2. The displayed price format for this locale is `ج.م&nbsp;18,059`
>    (Arabic EGP token + non-breaking-space entity + thousands separator).
> 3. Raw snapshots made both fixes re-runnable offline via
>    `build_sample --from-snapshots` — zero repeat visits to the site.

*(This table is updated after each collection run from the parquet's
`coverage_status` values.)*

---

## Limitations

1. **Not the Kaggle pricing basis** — displayed search price ≠ 2021 booked-stay EUR total (see callout above).
2. **Single time window** — one future Mon→Wed stay; no seasonality coverage.
3. **First-page ranking bias** — Airbnb's ranking is optimised, not random; the sample over-represents promoted/high-conversion listings.
4. **Currency as displayed** — may vary by locale; recorded per row, never converted.
5. **Room type mostly "unknown"** — search cards rarely state the room type; only literal phrases are mapped.
6. **Coverage is best-effort** — any city can be `blocked_or_unavailable` at any time.

---

## Gold / Power BI connection (Phase 5+)

- Staging: `silver.airbnb_current_sample` (loaded from this parquet).
- Gold: `gold.FactCurrentMarketSample` — FK to `DimCity` and `DimDatasetSnapshot`
  only. **No FK or join path to `FactListing`.**
- View: `gold.vw_current_vs_2021` — city-level medians (Kaggle 2021 vs current
  sample), sample size, scrape date, coverage status.
- PBI page: **"Current Price Signal"** with the verbatim disclaimer above.
