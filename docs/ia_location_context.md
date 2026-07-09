---
title: IA Location Context — Phase 4G (historical-row enrichment, refined 4G-a2)
tags:
  - documentation
  - phase-4g
  - enrichment
  - inside-airbnb
date: 2026-07-06
---

# IA Location Context — Phase 4G

> [!info] What this is
> Fifteen `ia_context_*` columns on **every one of the 51,707 historical
> rows**: aggregates of the **current** Inside Airbnb listings around each
> row's coordinates, plus the metadata that keeps them honest (radius tier
> used, coverage status, price currency). They answer *"what does the
> current Airbnb market look like around this 2021 listing's location?"* —
> the same temporal stance as the OSM "today" POIs (A-005). They are **not**
> attributes of the 2021 listing and **not** a listing match (A-022).

## Why this design

The instructor expected scraping-derived features on the main dataset.
Direct Airbnb scraping cannot do this honestly: Kaggle rows have no listing
id/url, both coordinate sets are Airbnb-approximate (~150 m anonymization),
and 2021 listings churned by 2026 — no defensible row match exists (Gate 4F
evidence). Instead, Phase 4G aggregates **Airbnb-derived listing-level data
published by Inside Airbnb** around each row's lat/lng — rating, reviews,
superhost share, property mix, availability and amenity signals as
**micro-neighborhood context**, with zero airbnb.com requests.

## Method

- Module: `src/airbnb_dwh/external/ia_location_context.py`, step 8 of
  `build_external.py`.
- Input: the already-cached detailed exports
  `data/external/insideairbnb/{city}_listings.csv.gz` (79 columns/listing).
- Spatial join: BallTree (haversine) per city — the OSM enrichment pattern.
- **Tiered radius (4G-a2):** primary window **300 m**; rows with fewer than
  **5** current listings fall back to **500 m**, then **1000 m**. The tier
  actually used is recorded per row (`ia_context_radius_m`,
  `ia_context_coverage_status`) — explicit window widening, never
  imputation. Rows short even at 1000 m keep NULL aggregates
  (`insufficient_neighbors`). Config: `external.ia_location_context`
  (`radii_m: [300, 500, 1000]`, `min_neighbors: 5`).
- Scale guard: a 0–100-scaled review-score export would NULL that city's
  rating column — never rescaled or mixed.

## Columns (15, on `listings_enriched.parquet` → 71 columns total)

| Column | Meaning |
|---|---|
| `ia_context_listing_count` | current IA listings within the used radius (widest tier when insufficient) |
| `ia_context_nearest_listing_m` | distance to nearest current listing — transparency metric, **not** identity evidence |
| `ia_context_radius_m` | tier used: 300 / 500 / 1000; NULL when insufficient |
| `ia_context_coverage_status` | `ok_300m` · `ok_500m` · `ok_1000m` · `insufficient_neighbors` |
| `ia_context_median_rating_current` | median `review_scores_rating` (0–5) |
| `ia_context_median_review_count_current` | median `number_of_reviews` |
| `ia_context_superhost_share_current` | share of superhost listings |
| `ia_context_entire_home_share_current` | share "Entire home/apt" |
| `ia_context_median_price_local_current` | median nightly price, **LOCAL currency** (A-011); Paris NULL (A-013). Mixed-currency → hidden from Power BI visuals |
| `ia_context_price_currency` | EUR / GBP / HUF — present iff the price is present |
| `ia_context_price_index_city_current` | radius median ÷ **citywide** IA median — same currency, **unitless**; the Power BI-safe price signal ("this location prices ~1.2× its city") |
| `ia_context_median_availability_365_current` | median days available/365 |
| `ia_context_median_min_nights_current` | median minimum nights |
| `ia_context_median_amenity_count_current` | median amenity count (counts only — no lists copied) |
| `ia_context_neighbourhood` | majority `neighbourhood_cleansed` among neighbors — neighbor-inferred display text |

## Coverage (build of 2026-07-06, tiered)

**99.67% of rows covered** — 50,504 at 300 m (97.7%) · 606 at 500 m · 425 at
1000 m · **172 rows (0.33%) honestly NULL** (`insufficient_neighbors`;
remote-area listings, mostly Berlin/Budapest/Vienna outskirts).

Sanity: median context rating 4.7–4.9 per city, rating range 3.2–5.0;
price index median **1.01** (range 0.11–6.29 — central premium locations vs
periphery); currency counts EUR 30,932 / GBP 9,992 / HUF 3,918 / NULL 6,865
(= Paris + insufficient + all-NaN pockets); Paris price, currency, and index
NULL for all 6,688 rows (upstream A-013, propagated, never filled).

## Honesty rules

> [!warning] Context, never identity
> - No `ia_context_*` value is an attribute of the 2021 listing; every
>   dashboard use labels them as current location context (A-022).
> - `ia_context_nearest_listing_m` reflects listing **density** plus
>   coordinate anonymization on both sides — small distances are never
>   evidence that the same listing was found. Hidden in Power BI.
> - `ia_context_median_price_local_current` mixes currencies across cities
>   (EUR/GBP/HUF) — read only with `ia_context_price_currency`, hidden from
>   Power BI visuals; the unitless index is the visual-safe signal.
> - No cross-source fill: these columns fill nothing in `eurostat_*`,
>   `wb_*`, city-level `insideairbnb_*`, or any Kaggle field; `real_sum` is
>   byte-identical (validated on every build).
> - Gaps stay NULL (172 sparse rows, Paris prices, unrated pockets); no
>   imputation.

> [!note] NULL display rule (Gold / Power BI)
> **Numeric NULLs stay NULL** end to end — a fake number would silently
> pollute every average/median. The never-NULL
> `ia_context_coverage_status` column is the display mechanism: Power BI
> shows "Unavailable" by binding labels/conditional formatting to the
> status (or, at the Gold view layer in 4G-b, a display-only
> `COALESCE(ia_context_neighbourhood, 'unavailable')` column may be added
> for text fields — never written back to the data).

## Tests

`tests/test_ia_location_context.py` — 10 tests: synthetic-cache aggregation
math, tier fallback recording (500 m/1000 m), insufficient-at-every-tier
NULLs, missing-cache resilience, 0–100 scale guard, A-011 currency map, and
contract tests on the rebuilt parquet (71 cols, tier/status domains,
plausibility, currency-iff-price consistency, Paris propagation).

Gold/Power BI integration is Phase 4G-b/4G-c (separate gates) — see
[[docs/gate_reviews/gate_4g_quality_review]]. Register entry: A-022 in
[[docs/assumptions_and_limitations]]; source registry:
[[docs/external_data_registry]] §4.
