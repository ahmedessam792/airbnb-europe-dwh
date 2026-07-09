---
title: Data Dictionary — Gold Warehouse
tags:
  - documentation
  - phase-5
  - data-dictionary
  - gold
date: 2026-07-04
---

# Data Dictionary — Gold Warehouse

Column-level reference for the `AirbnbEuropeDWH` Gold star schema. Two fact
tables share conformed dimensions but are never row-joined. ERD:
[[docs/erd/schema.dbml]].

> [!warning] Currency and comparability
> `FactListing` prices are **EUR** (Kaggle 2021). `FactCurrentMarketSample`
> prices are **EGP** (locale-served, current). They are not directly comparable
> without a documented FX conversion. See [[docs/assumptions_and_limitations#A-014]]
> and [[docs/assumptions_and_limitations#A-015]].

## The four price definitions (historical, EUR)

| Column | Formula | Meaning |
|---|---|---|
| `real_sum` | (original) | EUR total, 2 guests, 2 nights — **never changed** |
| `price_per_night_eur` | `real_sum / 2` | per night (2 guests) |
| `price_per_guest` | `real_sum / person_capacity` | per guest, full stay |
| `price_per_guest_per_night` | `real_sum / (2 × person_capacity)` | per guest per night |

---

## Surrogate keys

All `*_sk` columns are `INT`, assigned deterministically by the Python loader
(sorted natural key → 1..N), so a rebuild yields identical keys. This is a
deliberate refinement of the original `IDENTITY` plan — it guarantees the
"run twice = identical state" reproducibility gate and clean FK resolution.

---

## Dimensions

### gold.DimCity (10 rows)
Conformed, shared by both facts. Geo from `city_reference.csv`; external
indicators from the Phase 4 enrichment (constant per city); Wikidata context
from Phase 4E.

| Column | Type | Notes |
|---|---|---|
| `city_sk` | INT PK | |
| `city` | NVARCHAR(50) | unique, lowercase |
| `country`, `country_code`, `nuts_region_code` | | |
| `city_lat`, `city_lng` | DECIMAL | |
| `eurostat_tourism_nights_2021` | BIGINT | London NULL (A-004) |
| `eurostat_gdp_per_capita_2021` | INT | London NULL; Lisbon via NUTS-2024 PT1A (A-019) |
| `wb_gdp_per_capita_usd_2021` | DECIMAL | |
| `wb_tourism_arrivals_2019` | BIGINT | 2019 baseline (A-012) |
| `wb_cpi_2021` | DECIMAL | |
| `ia_listing_count_current` … `ia_shared_room_share` | | Inside Airbnb; all 10 cities since 2026-06 (A-008) |
| `ia_median_price_current_local` | DECIMAL | IA median daily price, **LOCAL currency** (A-011); Paris NULL (A-013) |
| `ia_price_currency` | CHAR(3) | EUR ×7 / GBP london / HUF budapest / NULL paris |
| `wiki_city_population`, `wiki_city_area_km2`, `wiki_population_density` | BIGINT / DECIMAL | Wikidata, city-proper, "today" (A-018) |
| `wiki_data_qid`, `wiki_fetch_date` | NVARCHAR / DATE | Wikidata provenance |

> [!note] Source-specific NULLs are expected and intentional (A-016)
> A NULL means *that specific source* has no value for that city. It is **never**
> back-filled from a different source or unit (no Airbnb sample price in
> `ia_median_price_current_local`; no World Bank USD in `eurostat_*`).
> After the Phase 4E refresh (Lisbon GDP same-source fix, Budapest IA coverage),
> the remaining honest gaps are:
>
> | Column(s) | NULL cities | Reason |
> |---|---|---|
> | `eurostat_tourism_nights_2021` | London | Eurostat/UK post-Brexit gap (A-004) |
> | `eurostat_gdp_per_capita_2021` | London | A-004 |
> | `ia_median_price_current_local`, `ia_price_currency` | Paris | price field empty upstream (A-013) |
> | all other external columns | none | full coverage |
>
> Dashboards needing a gap-free field read the labelled *display* columns from
> `gold.vw_city_context`, where the fallback's source and currency are exposed.

### gold.DimRoomType (4 rows)
`Entire home/apt`, `Private room`, `Shared room`, **`unknown`**. Columns:
`room_type_sk`, `room_type`, `is_shared`, `is_private`, `is_known` (0 for
`unknown`). The current sample maps almost entirely to `unknown`; room type is
never inferred aggressively (A-014).

### gold.DimHostProfile (8 rows)
Full `is_superhost × is_multi_listing × is_business` grid + `profile_label`.
Used by FactListing only.

### gold.DimDayType (2 rows)
`weekday` / `weekend`. The only time-like dimension — no Date dimension (A-003).

### gold.DimLocationBand (24 rows)
One row per distinct `dist_band × metro_band` pair present + `combined_label`.
Used by FactListing.

### gold.DimDatasetSnapshot (1 row)
Historical provenance: `snapshot_year=2021`, `osm_fetch_date`, `eurostat_data_year`,
`wb_gdp_cpi_year`, `wb_arrivals_year`, `ia_scrape_note`, `wikidata_fetch_date`
(Phase 4E, A-018), `notes`.

### gold.DimCurrentSampleSnapshot (2 rows)
Current-sample provenance. Two rows distinguish the two additive samples:

| `current_sample_snapshot_sk` | currency | sample_version | scrape_date | role |
|---|---|---|---|---|
| 1 | EGP | Phase 4C full | 2026-07-03 | audit / cross-check |
| 2 | EUR | Phase 4D EUR full | 2026-07-04 | **canonical for the comparison** |

Both share `guests`/`nights` = 2/2, stay window 2026-08-03 → 2026-08-05,
`scrape_method` = "Playwright + BeautifulSoup", `natural_site_page_ceiling` = 15.

---

## Facts

### gold.FactListing (51,707 rows)
Grain: one Kaggle 2021 listing observation. FKs → DimCity, DimRoomType,
DimHostProfile, DimDayType, DimLocationBand, DimDatasetSnapshot. Lineage:
`source_file`, `source_row_id`. Measures: the four EUR prices, `price_band`
(degenerate dim), listing attributes, outlier flags, 7 POI counts +
`poi_density_score`. `real_sum` carried through unchanged.

### gold.ListingLocationContext (51,707 rows — Phase 4G-b)
1:1 extension of FactListing: `listing_sk` is both PK and FK, so the
cardinality is enforced by the schema. Fifteen `ia_context_*` columns of
**current** Inside Airbnb market aggregates around each historical row's
coordinates (tiered 300/500/1000 m radius recorded per row) — location
context, **never** listing attributes or a listing match (A-022,
[[docs/ia_location_context]]). FactListing's validated 36-column shape is
untouched; quality scripts 50–57 re-run unchanged.

| Column group | Columns | Notes |
|---|---|---|
| key | `listing_sk` | PK + FK → FactListing (same deterministic keys) |
| structure | `ia_context_listing_count`, `ia_context_nearest_listing_m` | count within used radius; nearest distance (transparency only — PBI-hidden) |
| metadata | `ia_context_radius_m`, `ia_context_coverage_status` | 300/500/1000/NULL · `ok_300m`/`ok_500m`/`ok_1000m`/`insufficient_neighbors` (172 rows) |
| market | `ia_context_median_rating_current` (0–5), `ia_context_median_review_count_current`, `ia_context_superhost_share_current`, `ia_context_entire_home_share_current`, `ia_context_median_availability_365_current`, `ia_context_median_min_nights_current`, `ia_context_median_amenity_count_current` | medians/shares over current neighbors; NULL = honest gap |
| price | `ia_context_median_price_local_current`, `ia_context_price_currency`, `ia_context_price_index_city_current` | LOCAL currency + companion (A-011); Paris NULL (A-013); the **unitless index** is the dashboard-safe signal |
| label | `ia_context_neighbourhood` | neighbor-inferred display text |

### gold.FactCurrentMarketSample (2,685 rows) — EGP, **audit-only**
Grain: one current Airbnb search-result observation. FKs → DimCity, DimRoomType,
DimCurrentSampleSnapshot **only** — no FK or join path to FactListing (A-014).
It is **not matched row-by-row** to the 2,685 vs 51,707 historical listings.

> [!note] Audit / back-up only — not the dashboard comparison source
> This EGP fact is **retained for audit and never deleted or modified**, but it is
> **not** the canonical comparison source. The dashboard uses the EUR fact
> `gold.FactCurrentMarketSampleEur` (currency-consistent with the Kaggle EUR prices).
> In Power BI the EGP fact/views can be hidden or omitted unless an audit page is
> wanted. See A-017.

**Source provenance:** the **Playwright full sample is the canonical source**
(`data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_full.parquet`).
The **Selenium v2 sample (1,176 rows) is a documented fallback / cross-check and
is NOT loaded to Gold.**

| Column | Type | Notes |
|---|---|---|
| `current_sample_sk` | INT PK | |
| `city_sk`, `room_type_sk`, `current_sample_snapshot_sk` | INT FK | |
| `sample_rank` | SMALLINT | post-dedup rank within city |
| `page_number` | SMALLINT | **Optional lineage/audit metadata; may be NULL.** Row-level page provenance is not required for the analytical model, so it is not reconstructed. |
| `scrape_date`, `check_in_date`, `check_out_date` | DATE | |
| `guests`, `nights` | TINYINT | 2 / 2 |
| `current_price`, `price_per_night` | DECIMAL | **EGP** |
| `currency` | CHAR(3) | EGP |
| `source_url_hash`, `listing_title_hash` | CHAR(64) | sha256; raw values never stored |
| `scrape_method`, `coverage_status`, `notes` | | |

### gold.FactCurrentMarketSampleEur (≈2,752 rows)
Grain: one current Airbnb search-result observation collected with Airbnb display
currency = **EUR** (Phase 4D full sample). **Additive and separate** from the EGP
`FactCurrentMarketSample` (which is untouched, `snapshot_sk=1`); this fact uses
`snapshot_sk=2`. Identical 20-column structure to the EGP fact, but `currency = 'EUR'`
and `current_price`/`price_per_night` are EUR.

**This is the canonical current-price source for the Power BI historical-vs-current
comparison** because its currency matches the Kaggle EUR historical prices. FKs →
DimCity, DimRoomType, DimCurrentSampleSnapshot only — no join path to FactListing;
still city-level directional, no listing-level match (A-017). Row count is
documented-expected (2,752) but soft (a re-scrape may differ).

---

## Views (Power BI connection layer)

| View | Purpose |
|---|---|
| `gold.vw_fact_listing_full` | denormalised historical fact + all dim attributes |
| `gold.vw_city_summary` | per-city historical aggregates (EUR) |
| `gold.vw_row_count_audit` | Silver↔Gold reconciliation for both facts |
| `gold.vw_current_market_sample` | denormalised EGP current sample (audit) |
| `gold.vw_historical_vs_current_city_price` | directional EUR-vs-EGP, **no delta column** (audit) |
| `gold.vw_current_market_sample_eur` | denormalised EUR current sample (canonical) |
| `gold.vw_historical_vs_current_city_price_eur` | **canonical** comparison — both sides EUR, city-level, directional, **no delta column** (A-017) |
| `gold.vw_city_context` | gap-friendly GDP + price-signal *display* fields, each with `_source` and `_currency` (A-016), plus the `wiki_*` context. Additive over DimCity; fills no source column. |
| `gold.vw_listing_location_context` | denormalised Phase 4G context + city + historical prices, with the display-only `context_neighbourhood_display` COALESCE label (A-022) |
| `gold.vw_context_coverage_audit` | city × coverage-status counts for the audit page |

### gold.vw_city_context

Additive, read-only over `gold.DimCity` (plus a per-city median from
`gold.FactCurrentMarketSampleEur` for the price-signal fallback). Exposes
display fields so dashboards don't break on the honest source-specific NULLs,
without ever cross-filling a source column.

| Column | Notes |
|---|---|
| `gdp_per_capita_display_value` | `COALESCE(eurostat_gdp_per_capita_2021, wb_gdp_per_capita_usd_2021)` |
| `gdp_per_capita_display_source` | `Eurostat NUTS2 2021` / `World Bank country 2021` (London only) / `unavailable` |
| `gdp_per_capita_display_currency` | `EUR` (Eurostat, per inhabitant) / `USD` (WB, per capita) / NULL — **units differ; always read with the source** |
| `current_price_signal_value` | IA local-currency median preferred; else our Phase 4D EUR-sample median (Paris) |
| `current_price_signal_source` | `Inside Airbnb current` / `airbnb_playwright_eur_2026-07-04` / `unavailable` |
| `current_price_signal_currency` | from `ia_price_currency` (EUR/GBP/HUF) or `EUR` for the sample fallback |
| `wiki_city_population` … `wiki_fetch_date` | Wikidata context passthrough (A-018) |

> [!warning] The price signal is multi-source but always labeled — never EGP
> Every value carries its `_source` and `_currency`. The only fallback source is
> our own **EUR** Phase 4D sample (currency-consistent, approved 2026-07-05);
> there is **no EGP fallback** — the all-city EGP signal lives separately in
> `gold.vw_historical_vs_current_city_price`. No fallback is ever written back
> to an `ia_*` column.

---

## Optional future — gold.DimFxRate (design only, not implemented)
`fx_rate_sk`, `currency_from`, `currency_to`, `rate_date`, `fx_rate`,
`source_name`, `notes`. Only a documented EUR↔EGP rate would enable a true
comparison column; until then, directional only.
