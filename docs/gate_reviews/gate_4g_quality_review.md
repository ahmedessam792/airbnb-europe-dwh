---
title: Gate 4G Quality Review — NULL Diagnosis, Renaming, Tiered Radius (4G-a2)
tags:
  - documentation
  - phase-4g
  - gate-review
  - data-quality
date: 2026-07-06
status: implemented — awaiting commit approval
---

# Gate 4G Quality Review (4G-a2)

> [!info] Scope
> Pre-Gold quality review of the Phase 4G-a `ia_loc_*` columns: diagnose the
> NULLs, fix naming, decide the Gold/Power BI feature set. Outcome
> implemented as the **4G-a2 refinement**: renamed `ia_context_*` scheme,
> tiered fallback radius, 4 new metadata/index columns, rebuilt parquet.
> No SQL run, no scraping, no commit. Follows
> [[docs/gate_reviews/gate_4g_review|Gate 4G]] (`62c5af5`).

---

## 1. NULL diagnosis (all verified against the parquet)

| Observation (pre-refinement) | Verified cause | Verdict |
|---|---|---|
| 1,203 NULLs on 8 aggregate columns | exactly the rows with <5 IA neighbors within 300 m (Berlin 348 · Budapest 293 · Vienna 209 · Amsterdam 141; 262 rows had 0 neighbors, 941 had 1–4; median nearest listing 170 m) | fixable honestly via tiered radius |
| rating 1,205 (2 extra) | 2 Berlin rows whose 8 neighbors are all unrated | acceptable honest gap |
| price 7,887 | 1,203 (guard) + **6,679 Paris** covered rows (upstream export has no prices, A-013) + 5 all-NaN pockets (Vienna 4, London 1) | Paris part source-driven — must never be cross-filled |

**Fallback simulation** (read-only, before implementing): 500 m recovers
606/1,203 (50%); 1000 m recovers 1,031/1,203 (86%); residual 172 rows
(0.33%).

## 2. What 4G-a2 changed

1. **Renamed** `ia_loc_*` → **`ia_context_*`** (self-describing, cannot be
   read as listing attributes, PBI-friendly): `median_review_score` →
   `median_rating_current`, `median_price_current_local` →
   `median_price_local_current`, `neighbourhood_label` →
   `neighbourhood`, etc.
2. **Tiered fallback radius** — primary 300 m; sparse rows widen to 500 m,
   then 1000 m; the tier used is recorded per row. Explicit window
   enlargement with disclosure, not imputation.
3. **4 new columns:** `ia_context_radius_m` (300/500/1000/NULL),
   `ia_context_coverage_status` (`ok_300m`/`ok_500m`/`ok_1000m`/
   `insufficient_neighbors`), `ia_context_price_currency` (EUR/GBP/HUF,
   present iff price present — A-011 pattern), and
   **`ia_context_price_index_city_current`** = radius median ÷ citywide IA
   median — same currency ⇒ **unitless**, the only price signal intended
   for Power BI visuals (the mixed-currency local price is Gold-loaded but
   report-hidden).
4. Enriched parquet **67 → 71 columns**; config `radius_m` →
   `radii_m: [300, 500, 1000]`.

## 3. Rebuild results (2026-07-06, zero airbnb.com traffic)

| Metric | Value |
|---|---|
| Shape | **51,707 × 71** |
| `real_sum` | **34.78 / 18,545.45 — unchanged** (validated in-build) |
| Coverage | **99.67%** — 50,504 `ok_300m` (97.7%) · 606 `ok_500m` · 425 `ok_1000m` · **172 `insufficient_neighbors`** (matches the simulation exactly) |
| Currency domain | EUR 30,932 · GBP 9,992 · HUF 3,918 · NULL 6,865 (Paris + guard + all-NaN pockets) |
| Price index | median **1.01**, range 0.11–6.29, all > 0 |
| Paris | price, currency, and index NULL ×6,688 — A-013 propagated, never filled |
| Rating | 3.2–5.0 (0–5 scale confirmed; scale guard active) |

## 4. Gold / Power BI dispositions (locked for 4G-b/4G-c)

- Gold: separate 1:1 **`gold.ListingLocationContext`** (`listing_sk` PK/FK)
  with all 15 columns; FactListing's 36-column shape untouched; quality
  script 59 (row count, orphans, rating ∈ [0,5], shares ∈ [0,1], radius ∈
  {300,500,1000,NULL}, status/currency domains, Paris NULL, index > 0,
  FactListing invariants).
- Power BI visible: listing count, rating, review count, superhost share,
  entire-home share, availability, amenity count, price **index**,
  neighbourhood. **Hidden:** `nearest_listing_m` (identity-misreading
  risk), local price + currency (mixed currency), min-nights (detail only),
  radius (tooltips). Every context visual carries the A-022 caveat.
- **NULL display rule (172 insufficient rows):** numeric fields stay NULL
  in Silver, Gold, and the model — no fallback numbers ever. The never-NULL
  `ia_context_coverage_status` drives an "Unavailable" display label in
  Power BI; for text fields a display-only COALESCE column may be added in
  the 4G-b view layer, never written back to the data.

## 5. Tests

**155 passed, 0 failed** (was 152 — the 4G test module grew to 10 tests):
tier fallback recording (500/1000 m), insufficient-at-every-tier NULLs,
price-index math, A-011 currency map, radius↔status consistency,
currency-iff-price companion rule, Paris propagation, plus the earlier
aggregation/scale-guard/resilience tests. Column contracts updated 67→71 in
three suites.

## 6. Files changed

```
M  config/config.yaml                          (radii_m tier list)
M  docs/assumptions_and_limitations.md         (A-022 rewritten for 4G-a2)
M  docs/data_dictionary.md                     (Phase 4G note updated)
M  docs/external_data_registry.md              (§4 subsection updated)
M  docs/ia_location_context.md                 (names, tiers, coverage)
M  src/airbnb_dwh/external/build_external.py   (EXPECTED_COLS 71)
M  src/airbnb_dwh/external/ia_location_context.py (renames, tiers, metadata, index)
M  tests/test_airbnb_current_sample.py         (67→71)
M  tests/test_airbnb_current_sample_playwright.py (67→71)
M  tests/test_external.py                      (67→71)
M  tests/test_ia_location_context.py           (rewritten, 10 tests)
?? docs/gate_reviews/gate_4g_quality_review.md
```

## 7. Not touched

No SQL executed (Gold still holds the pre-4G Silver load — reloads happen at
4G-b); no scraping; EUR/EGP sample parquets and `real_sum` untouched;
nothing committed.

## 8. Commit recommendation

```
Phase 4G-a2: ia_context renaming, tiered fallback radius, price index and metadata
```

Then proceed to **4G-b** (Gold table + SQL + reload + quality 59) and
**4G-c** (Power BI spec additions). Not committed — awaiting your approval.
