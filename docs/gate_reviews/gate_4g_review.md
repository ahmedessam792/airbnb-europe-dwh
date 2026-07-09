---
title: Gate 4G Review — Historical Location-Context Enrichment (Inside Airbnb, radius aggregates)
tags:
  - documentation
  - phase-4g
  - gate-review
  - enrichment
date: 2026-07-06
status: implemented — awaiting commit approval
---

# Gate 4G Review — Phase 4G-a

> [!info] Scope
> Enrich the **main historical dataset** (51,707 Kaggle rows) with the
> instructor-expected listing-style features — rating, reviews, superhost,
> property mix, availability, amenities — honestly: as **current-market
> radius aggregates** around each row's coordinates, sourced from Inside
> Airbnb's listing-level data already cached on disk. **Zero airbnb.com
> requests; no listing matching claimed anywhere.** Direct Airbnb scraping
> for row-level matching was evaluated and rejected (no id bridge,
> anonymized coordinates, 2021→2026 churn — see plan + A-022).

---

## 1. What was implemented

- **New module** `src/airbnb_dwh/external/ia_location_context.py` — per-city
  BallTree (haversine) radius aggregation, reusing the OSM enrichment
  pattern (`EARTH_RADIUS_M`) and the IA price parser. Radius **300 m**,
  **≥5 neighbors** else NULL (both in `config/config.yaml` under
  `external.ia_location_context`).
- **Pipeline step 8** in `build_external.py` (after Wikidata; reads the
  caches the IA city-aggregate step downloads earlier in the same run).
  `EXPECTED_COLS` 56 → **67**.
- **11 new `ia_loc_*` columns** on `listings_enriched.parquet`: count,
  nearest-distance (transparency), median review score / reviews / price
  (LOCAL currency) / availability-365 / minimum-nights / amenities-count,
  superhost share, entire-home share, neighbour label (majority vote).
- Safety behaviors: missing/empty city cache → NULLs + warning (never a
  failure); 0–100-scaled review scores → column NULLed for that city, never
  rescaled; text label column uses None; all-NaN neighbor slices handled.

## 2. Build results (2026-07-06, caches only — no airbnb.com traffic)

| Metric | Value |
|---|---|
| Output shape | **51,707 × 67** (was × 56) |
| `real_sum` min/max | **34.78 / 18,545.45 — unchanged** (validated in-build) |
| Rows with full aggregates | **50,504 (97.7%)**; rest honest NULLs (min-neighbors guard) |
| Per-city coverage | 86.0% (berlin) → 99.9% (athens, paris) |
| IA listings used | 10,480 (amsterdam) → 96,871 (london); 323k total |
| Sanity | median context score 4.7–4.9; Budapest median price 33,094 **HUF** (A-011); **Paris price NULL ×6,688** (A-013 propagated); nearest-listing median 12–39 m |
| Network | 1 GET to the Inside Airbnb data page (pre-existing link-discovery step); **0 airbnb.com requests** |

## 3. Honesty verification

- `ia_loc_*` are **context aggregates**, never listing attributes or matches
  — enforced by naming (`_current`), docs, and the absence of any
  nearest-listing attribute copy (new **A-022**; A-008 identity prohibition
  unchanged; comparison stays city-level directional per A-014/A-017).
- No cross-source fill: Eurostat/WB/city-IA/Wikidata columns untouched;
  Paris price NULL propagates rather than being filled.
- Silver master untouched; historical invariants re-validated on build.

## 4. Tests

**152 passed, 0 failed** (was 145 — net +7 in new
`tests/test_ia_location_context.py`): synthetic-cache aggregation math
(medians, shares, majority label, nearest distance), min-neighbors NULL
behavior, missing-cache resilience, 0–100 scale guard, plus contract tests
on the rebuilt parquet (67 cols, plausibility ranges, coverage >90%,
Paris-price-NULL propagation). Updated 56→67 contracts in `test_external.py`
and the two isolation tests.

## 5. Files changed (code/config/docs/tests only — data outputs gitignored)

```
M  config/config.yaml                          (external.ia_location_context block)
M  docs/assumptions_and_limitations.md         (+A-022)
M  docs/data_dictionary.md                     (Phase 4G note under FactListing)
M  docs/external_data_registry.md              (§4 Phase 4G subsection)
M  src/airbnb_dwh/external/build_external.py   (step 8, EXPECTED_COLS 67)
M  tests/test_airbnb_current_sample.py         (56→67)
M  tests/test_airbnb_current_sample_playwright.py (56→67)
M  tests/test_external.py                      (56→67)
?? docs/ia_location_context.md
?? docs/gate_reviews/gate_4g_review.md
?? src/airbnb_dwh/external/ia_location_context.py
?? tests/test_ia_location_context.py
```

(Also untracked from previous sessions: Phase 4F-a files awaiting their own
gate decision, and the user's `notebooks/data.ipynb`.)

## 6. Not touched

No SQL executed; Gold database unchanged (still 56-col-era Silver loaded —
Gold reload happens at 4G-b); no scraping; EUR/EGP sample parquets and
`real_sum` untouched; nothing committed.

## 7. Next steps (each separately gated)

1. **4G-b — Gold:** 1:1 table `gold.ListingLocationContext` (listing_sk
   PK/FK), staging upgrade block, `sql/quality/59_location_context_checks.sql`,
   loader extension, then SSMS run + `--load` + quality scripts.
2. **4G-c — Power BI:** Historical page context-vs-price visuals + audit
   coverage additions to the `powerbi/` specs.
3. Then the manual PBIX build (Phase 6 specs + 4G-c additions).

## 8. Commit recommendation

Suggested message (12 files above; decide separately whether the pending
Phase 4F-a files ride along or get their own commit):

```
Phase 4G: historical location-context enrichment from Inside Airbnb (radius aggregates)
```

Not committed — awaiting your approval.
