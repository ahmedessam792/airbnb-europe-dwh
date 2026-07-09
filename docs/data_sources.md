---
title: Data Sources — Airbnb Europe DWH
tags:
  - data-sources
  - provenance
date: 2026-07-09
---

# Data Sources

Reviewer-facing summary. The exhaustive registry — endpoints, request headers, licence
terms, refresh dates, NUTS-2 mappings — lives in
[external_data_registry.md](external_data_registry.md).

## 1. Historical base dataset (the spine of the warehouse)

**Gyódi, K. & Nawaro, Ł. (2021), _Airbnb Prices in European Cities_** — Kaggle / Zenodo, CC BY 4.0.

- 20 CSVs = 10 cities × {weekdays, weekends}, **51,707 rows**, committed to `data/raw/`.
- `city` and `day_type` exist **only in the filenames** and are derived during Bronze ingestion.
- A static 2021 snapshot: no dates, no listing IDs, no booking timestamps.

> [!IMPORTANT]
> `realSum` is the **total price in EUR for 2 guests staying 2 nights** — not a nightly rate.
> The column is never modified. Four derived prices are added in Silver:
> `price_per_night_eur` = `realSum / 2`, `price_per_guest` = `realSum / person_capacity`,
> and `price_per_guest_per_night` = `realSum / (2 * person_capacity)`.

## 2. Current EUR market sample (directional only)

Collected with the Playwright collector in
`src/airbnb_dwh/external/airbnb_current_sample/`, run manually:

```powershell
python -m airbnb_dwh.external.airbnb_current_sample.build_playwright_sample --full --currency EUR
```

| | |
|---|---|
| Rows | **2,752** |
| Cities | 10 (same as historical) |
| Scraped | 2026-07-04 |
| Stay window | 2 guests · 2 nights |
| Loaded as | `gold.FactCurrentMarketSampleEur`, `snapshot_sk = 2` |

A second sample in EGP (**2,685 rows**, `gold.FactCurrentMarketSample`, `snapshot_sk = 1`) exists
in SQL Server as a currency cross-check. It is **deliberately not loaded** into the Power BI model
so that EGP values cannot leak into a visual.

> [!WARNING]
> This sample is **directional, not a market census**. It is a bounded page-limited sample of
> search results, the Kaggle source has no listing identifier, and therefore **no same-listing
> matching between 2021 and 2026 exists or is claimed**. Comparisons are city-level medians only,
> across different listings, five years apart, not inflation-adjusted.

**Compliance posture.** The collector visits public search pages with a real browser, does not
bypass login, captcha, or rate limiting, and uses no anti-bot evasion. Raw listing URLs, room IDs,
and titles are never persisted — only salted hashes. HTML snapshots are saved so that parsing can
be re-run offline without a second visit to the site.

## 3. External context sources

All joined through **one** spine, `data/reference/city_reference.csv`. None of them is joined
row-by-row to a listing.

| Source | Grain | Used for | Licence |
|---|---|---|---|
| **OpenStreetMap** (Overpass API) | listing coordinates | POI counts within radius — restaurants, transit stops, parks | ODbL |
| **Eurostat** | NUTS-2 region, 2021 | population, density, tourism indicators | Eurostat terms |
| **World Bank Open Data** | country, 2021 | GDP per capita and economic context | CC BY 4.0 |
| **Wikidata** (SPARQL) | city | descriptive city context | CC0 |
| **Inside Airbnb** | city aggregate + coordinate radius | directional validation; Phase 4G location context | non-commercial, attribution |

### Inside Airbnb, specifically

Used in two distinct ways, neither of which is a row-level join to a 2021 listing:

1. **City aggregates** — sanity-check that the 2021 price rank order still roughly holds today.
2. **Phase 4G location context** — for each 2021 listing's coordinates, aggregate *current*
   neighbouring listings over a tiered radius (300 m → 500 m → 1000 m). This populates
   `gold.ListingLocationContext`, a 1:1 key extension of `FactListing`.

Only the **unitless price index** from this context reaches a visual; the raw mixed-currency local
price is loaded audit-only and hidden. 172 rows have too few neighbours even at 1000 m and are
flagged `insufficient_neighbors` rather than imputed.

## Honest gaps that are left visible

These are not bugs. They are shown as blanks, not filled in:

- **London** has no Eurostat NUTS-2 row for the 2021 vintage (UK post-Brexit).
- **Paris** has a NULL Inside Airbnb price field.
- **172 listings** lack sufficient Inside Airbnb neighbours for location context.
- **OSM POIs are fetched today** against 2021 listings — a documented freshness mismatch.

Full register with IDs A-001 … A-022: [assumptions_and_limitations.md](assumptions_and_limitations.md).

## Attribution

Base data: Gyódi & Nawaro (2021), CC BY 4.0 · Map/POI data © OpenStreetMap contributors (ODbL) ·
Eurostat · World Bank Open Data (CC BY 4.0) · Inside Airbnb (non-commercial, attribution) ·
Wikidata (CC0). Project code: MIT.
