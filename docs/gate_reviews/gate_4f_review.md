---
title: Gate 4F Review — Current Listing Feature Enrichment (Zero-Network Re-parse)
tags:
  - documentation
  - phase-4f
  - gate-review
  - enrichment
date: 2026-07-06
status: implemented — awaiting commit approval
---

# Gate 4F Review — Phase 4F

> [!info] Scope
> Investigate whether the current Airbnb EUR sample can be safely enriched
> with listing-level features (instructor expectation; a colleague's project
> added rating/reviews/host type/property type/availability/amenities), and
> whether lat/lng can fill NULLs or match listings. Outcome: **Option B —
> zero-network re-parse of the already-saved search snapshots — implemented**;
> detail-page scraping deferred; no listing matching attempted or claimed.
> **No new Airbnb request was made in this entire phase.**

---

## 1. Investigation findings (read-only probes, 2026-07-06)

- The 150 saved `raw_eur/` snapshots contain, per visible card: rating +
  review count, property type + location label (title), bedrooms/beds/baths
  text, Superhost/Guest-favorite badges, and the `/rooms/` link.
- **Join contract proven before building:** sha256 of the canonical rooms URL
  reproduces the stored `source_url_hash` — 2,752/2,752 parquet rows matched.
- The embedded deferred-state JSON (numeric rating, typed bed info, **per-
  listing approximate coordinates**) is server-rendered for **page 1 only**
  → coordinates cover just 180 listings (6.5%).
- Amenities, availability, host details beyond the Superhost badge, and
  addresses are **not present** in search-result HTML — detail pages would be
  required (deferred: ~2,752 extra requests, heavier anti-bot surface,
  fragile client-rendered structures, modest incremental value).
- **Lat/lng feasibility:** historical lat/lng already powers the Phase 4
  OSM POI enrichment; it cannot fill the remaining warehouse NULLs (London
  Eurostat / Paris IA price are *source* gaps), and coordinate proximity can
  never prove Kaggle↔current same-listing identity (obfuscated coords,
  shared buildings, 2021→2026 churn, no Kaggle id). Comparison stays
  city-level directional.

## 2. What was implemented (Phase 4F-a)

Zero-network feature extraction, additive outputs only:

- `src/airbnb_dwh/external/airbnb_current_sample/parse_card_features.py` —
  bs4 card parser + page-1 JSON coordinate pass; reuses `_sha256` /
  `detect_block` from `parse_results.py`; hashes-only privacy rule.
- `src/airbnb_dwh/external/airbnb_current_sample/build_listing_features.py` —
  CLI builder (`python -m …build_listing_features`): reads `raw_eur/` + the
  EUR sample parquet (strictly read-only), writes the features parquet +
  coverage JSON; refuses to run if the output path equals the sample path.
- `config.py` — Phase 4F path constants (`LISTING_FEATURES_PARQUET`,
  `LISTING_FEATURE_COVERAGE_JSON`, `RAW_EUR_DIR`, `EUR_SAMPLE_PARQUET`,
  `FEATURE_SCRAPE_METHOD`).

## 3. Run results (builder executed 2026-07-06 — local files only)

| Metric | Value |
|---|---|
| Pages parsed / cards seen | 150 / 2,820 (68 duplicates — matches `run_summary_eur.json` exactly) |
| Rows joined | **2,752 / 2,752 (100%)**, all `feature_coverage_status = ok` |
| Rating / reviews coverage | 91.5% (missing ≈ "New" listings — honest NULLs) |
| Property type | 100% (Apartment 1,359 · Room 393 · Place to stay 253 · Condo 237 · Hotel 90 …) |
| Location label | 95.4% (display text, not addresses) |
| Bedrooms / beds / baths | 71.1% / 93.0% / 93.6% |
| Superhost / Guest-favorite badge shown | 17.7% / 40.6% |
| Coordinates | 180 rows (6.5%), labeled `airbnb_search_approximate_page1_only` |
| Network requests | **0** |
| Raw URLs/ids/titles stored | **none** — hashes only (verified by test + column scan) |

## 4. Invariants confirmed

| Invariant | Status |
|---|---|
| `airbnb_current_price_sample_eur_full.parquet` | ✅ untouched (2,752 × 16, mtime unchanged) |
| EGP artifacts | ✅ untouched |
| `FactListing` / `real_sum` / Gold | ✅ not touched (no SQL run, no load run) |
| New files additive & gitignored | ✅ features parquet + coverage JSON only |

## 5. Tests

**145 passed, 0 failed** (was 132 — net +13, all in new
`tests/test_airbnb_listing_features.py`): fixture-HTML parsing (rating, bed
vs bedroom disambiguation, title split incl. compound types, blocked page),
hash join contract, **no-raw-URL rule**, coordinate JSON decode +
malformed-JSON safety, and artifact contract tests (1:1 alignment,
sample-parquet-untouched, plausibility ranges, coverage-report schema —
skip cleanly where artifacts absent).

## 6. Files changed (code/docs/tests only — no data files staged)

```
M  docs/assumptions_and_limitations.md            (+A-021)
M  docs/external_data_registry.md                 (§6 Phase 4F subsection)
M  src/airbnb_dwh/external/airbnb_current_sample/config.py
?? docs/airbnb_current_listing_features.md
?? docs/gate_reviews/gate_4f_review.md
?? src/airbnb_dwh/external/airbnb_current_sample/build_listing_features.py
?? src/airbnb_dwh/external/airbnb_current_sample/parse_card_features.py
?? tests/test_airbnb_listing_features.py
```

(`notebooks/data.ipynb` also exists untracked — the user's own exploration
notebook, **not** part of this phase; include or exclude at commit time.)

## 7. Deferred (documented, separately gated)

- **4F-b — Gold load:** separate additive table `gold.CurrentListingFeatureEur`
  (1:1 FK to the EUR fact via `current_sample_sk`), scripts
  `sql/staging/33` / `sql/fact/25` / `sql/views/44` / `sql/quality/58`,
  loader extension. Not started — needs approval.
- **4F-c — Power BI spec updates:** Page 3 rating/reviews/property-type/badge
  visuals, City Detail feature cards, audit coverage table. Not started.
- **Detail-page pilot (Option C):** NO-GO for now; revisit only if the
  dashboard story needs amenities/availability.

## 8. Commit recommendation

One commit, code/docs/tests only (both generated outputs are gitignored):

```
Phase 4F: zero-network listing-feature re-parse of saved EUR snapshots
```

Not committed — awaiting your approval.
