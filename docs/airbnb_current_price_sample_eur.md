---
title: Airbnb Current Price Sample — EUR (Phase 4D)
tags:
  - documentation
  - phase-4d
  - current-market-sample
  - eur
  - playwright
date: 2026-07-04
---

# Airbnb Current Price Sample — EUR (Phase 4D)

> [!info] Canonical current-price source for the dashboard comparison
> This EUR sample is currency-consistent with the Kaggle EUR-2021 historical
> prices, so it drives the Power BI historical-vs-current comparison. The EGP
> sample ([[docs/airbnb_current_price_sample]]) is retained as an audit/cross-check.

## Why an EUR sample

Airbnb lets a visitor set the display currency to EUR. Collecting the current
sample in EUR removes the EUR-vs-EGP incomparability that the first (EGP) sample
had — no FX assumption is needed to compare against the Kaggle EUR prices.

> [!warning] EUR fixes only the currency — not the time gap or the match
> The comparison is still **city-level and directional**: 2021 (Kaggle) vs current
> (scrape), **different listings**, **not inflation-adjusted**, and **no
> listing-level match** (Kaggle has no listing_id/url). No % delta is published.
> See [[docs/assumptions_and_limitations#A-017]].

## Collection

Same collector, parser, compliance, and dedup as the EGP Phase 4C run — the only
change is the display currency:

- `build_playwright_sample --full --currency EUR`
- EUR set via a one-time public homepage visit (`/?currency=EUR`) **and** a
  `&currency=EUR` query parameter on each search URL. No login, no evasion.
- Pilot first (Amsterdam + Athens) confirmed EUR renders and parses; then the
  10-city full run.
- Outputs are additive and isolated from the EGP artifacts: snapshots in
  `raw_eur/`, parquet `airbnb_current_price_sample_eur_full.parquet`,
  `run_summary_eur.json` — all gitignored.

## Coverage (full run, 2026-07-04)

Stay window 2026-08-03 → 2026-08-05 (Mon→Wed, 2 guests), 15 pages/city, all `ok`.

| City | Rows (EUR) | Rows (EGP) | Median €/night |
|------|-----------|-----------|-----------------|
| Amsterdam | 269 | 270 | €152 |
| Athens | 271 | 270 | €74 |
| Barcelona | 276 | 273 | €157 |
| Berlin | 275 | 263 | €102 |
| Budapest | 273 | 265 | €78 |
| Lisbon | 285 | 268 | €110 |
| London | 283 | 255 | €124 |
| Paris | 261 | 262 | €114 |
| Rome | 283 | 285 | €107 |
| Vienna | 276 | 274 | €94 |

**Total: 2,752 rows** (EGP 2,685; +2.5%, within ±10%). Currency EUR ×100%,
0 price nulls, 0 blocked, 0 post-dedup duplicates (68 removed during build).
`room_type` = unknown ×2,750 + 2 literal "Shared room".

> [!note] Cross-check with the EGP sample
> Under a plausible ~57 EGP/EUR rate the EGP medians map onto the EUR medians
> (e.g. Amsterdam 8,064 EGP ≈ €141 vs observed €152; Athens 4,008 EGP ≈ €69 vs
> €74) — the same market, natively displayed.

## Gold (Phase 5-EUR)

- Staging `silver.airbnb_current_sample_eur` (mirror of the parquet).
- Fact `gold.FactCurrentMarketSampleEur` — additive, `currency = EUR`,
  `snapshot_sk = 2`; shares DimCity + DimRoomType + DimCurrentSampleSnapshot; no
  link to FactListing.
- `DimCurrentSampleSnapshot` now has 2 rows: EGP (`sk=1`) + EUR (`sk=2`).
- Views: `gold.vw_current_market_sample_eur`,
  `gold.vw_historical_vs_current_city_price_eur` (both EUR, no delta column).
- Quality: `sql/quality/56_current_sample_eur_checks.sql`.

The EGP fact (2,685) and `FactListing` (51,707) are provably unchanged by the
additive EUR load.
