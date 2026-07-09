---
title: Airbnb Current Listing Features — Phase 4F (zero-network re-parse)
tags:
  - documentation
  - phase-4f
  - current-market-sample
  - enrichment
date: 2026-07-06
---

# Airbnb Current Listing Features — Phase 4F

> [!info] What this is
> Card-level features (rating, reviews, property type, beds/baths, badges,
> approximate coordinates) for the **canonical EUR current sample** (2,752
> rows), extracted by **re-parsing the search-page snapshots already saved**
> during the Phase 4D run ([[docs/airbnb_current_price_sample_eur]]).
> **Zero new Airbnb requests were made** — the input is 150 HTML files that
> were already on disk.

## Why a re-parse, not a new scrape

The instructor expectation was that scraping should add useful listing-level
features. Investigation (Gate 4F) showed the saved snapshots already contain
most of them — so the safest possible design was chosen: parse what we
already have. Detail-page scraping (amenities, availability, host details)
was evaluated and **deferred** — higher request count and block risk for
modest incremental value (see [[docs/gate_reviews/gate_4f_review]]).

## Method

- `parse_card_features.py` — BeautifulSoup over each saved page's visible
  result cards (`data-testid="card-container"`): rating/review string,
  title split into property type + location display label, bedroom/bed/bath
  text, badge presence, and the `/rooms/` link.
- **Join contract:** `source_url_hash = sha256(canonical rooms URL)` — the
  identical recipe used when the sample was built — so features attach to
  the existing parquet rows exactly. **2,752 / 2,752 rows matched (100%).**
  Raw URLs, room ids, and titles are hashed or discarded in-parser; only
  hashes are stored (same privacy rule as Phase 4B/4C).
- **Coordinates:** Airbnb's embedded deferred-state JSON exposes per-listing
  approximate coordinates, but it is server-rendered for **page 1 only** —
  180 listings (6.5%). Stored with
  `current_location_precision = "airbnb_search_approximate_page1_only"` and
  never used for listing identity (A-021).
- Builder: `python -m airbnb_dwh.external.airbnb_current_sample.build_listing_features`
  — reads `raw_eur/` + the EUR sample parquet (strictly read-only), writes
  the two additive outputs below, refuses to run if the output path collides
  with the sample path.

## Outputs (gitignored, additive)

| File | Content |
|---|---|
| `airbnb_current_listing_features_eur.parquet` | 2,752 rows × 21 cols — one per EUR sample row |
| `listing_feature_coverage_report.json` | per-city and overall coverage, parse stats, honesty notes |

## Coverage (full run, snapshots of 2026-07-04)

| Field | Coverage | Note |
|---|---|---|
| `current_rating`, `current_reviews_count` | 91.5 % | missing ≈ listings with no rating shown ("New") |
| `current_property_type` | 100 % | title prefix: Apartment 1,359 · Room 393 · Place to stay 253 · Condo 237 · Hotel 90 … |
| `current_location_label` | 95.4 % | title suffix — a coarse **display label**, not an address |
| `current_bedrooms` | 71.1 % | studios/hotels often show no bedroom count |
| `current_beds` (+ `current_bed_type_text`) | 93.0 % | |
| `current_bathrooms_text` | 93.6 % | kept as text ("1 shared bath", "2.5 baths") |
| `current_is_superhost_badge` | 100 % (share shown: 17.7 %) | badge **displayed on card** — display truth, not host-API truth |
| `current_guest_favorite_badge` | 100 % (share shown: 40.6 %) | same |
| `current_lat` / `current_lng` | 6.5 % (180 rows) | page-1 JSON only; approximate by design |

Residual NULLs are **honest gaps** — nothing is imputed
([[docs/assumptions_and_limitations#A-021|A-021]]).

## Honesty rules

> [!warning] What these features are — and are not
> - They describe the **current EUR sample only**. They are never attached to
>   the 51,707 historical Kaggle rows — no row-level match exists or is
>   claimed (no listing id/url in Kaggle; A-014/A-017).
> - `current_property_type` is Airbnb's card taxonomy ("Apartment", "Room",
>   "Place to stay"…) — a **different taxonomy** from `DimRoomType`
>   (entire/private/shared), which is **never backfilled** from it.
> - Coordinates are approximate areas, cover 6.5 % of rows, and can never
>   prove same-listing identity against historical lat/lng (A-021).
> - Amenities, availability, host details beyond the Superhost badge, and
>   addresses are **not in search cards** and remain absent — a detail-page
>   pilot is documented future work, not implemented.
> - `real_sum`, the EUR/EGP sample parquets, and all Gold tables are
>   untouched by this phase.

## Tests

`tests/test_airbnb_listing_features.py` — 13 tests: fixture-HTML parsing
(rating/beds/badges/title split/blocked page), hash join contract,
no-raw-URL rule, coordinate JSON decode, and contract tests against the
generated artifacts (row alignment, sample-parquet-untouched, plausibility,
coverage-report schema).
