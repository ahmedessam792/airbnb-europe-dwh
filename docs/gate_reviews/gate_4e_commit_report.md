---
title: Gate 4E Commit Report
tags:
  - documentation
  - phase-4e
  - gate-review
  - commit-report
date: 2026-07-05
status: committed
---

# Gate 4E Commit Report

Post-commit summary for Phase 4E (enrichment NULL resolution, Inside Airbnb
currency correction, Wikidata city context). See [[gate_4e_review]] for the
full gate review.

## 1. Commit hash

**`026c34f`** — `Phase 4E: enrichment NULL resolution, IA currency correction, Wikidata city context`
- 21 files changed, +1,236 / −168.
- 3 new files: `docs/gate_reviews/gate_4e_review.md`,
  `sql/quality/57_enrichment_refresh_checks.sql`,
  `src/airbnb_dwh/external/wikidata_fetch.py`.

## 2. git status

Clean — `nothing to commit, working tree clean`. Branch `main`.

## 3. Confirmation — no data files committed

The only `data/` path in the commit is **`data/reference/city_reference.csv`**,
the intended, always-tracked join spine (added `eurostat_gdp_geo_code` and
`wikidata_qid` columns).

> [!check] Zero generated data artifacts committed
> No parquet, no `.pkl` caches, no `.csv.gz` (Budapest listings), no raw HTML
> snapshots, no `run_summary` files, no DB files. All remain gitignored on disk
> only. Verified via `git show --stat 026c34f` — the sole `data/` entry is
> `data/reference/city_reference.csv`.

## 4. SQL scripts to run in SSMS

Idempotent upgrade blocks; run in this order (re-running is a no-op):

```
sql/staging/30_silver_listings_staging.sql   -- +5 wiki_* columns
sql/dims/10_dim_city.sql                      -- rename IA price col + ia_price_currency + wiki_*
sql/dims/15_dim_dataset_snapshot.sql          -- +wikidata_fetch_date
sql/views/42_city_context_view.sql            -- CREATE OR ALTER (references FactCurrentMarketSampleEur)
```

> [!note] Order
> `42_city_context_view.sql` now references `gold.FactCurrentMarketSampleEur`.
> On a fresh install run it after `sql/fact/24_fact_current_market_sample_eur.sql`.
> On the existing DB (Phase 5-EUR already applied) the order above is fine.

## 5. Python load command

```
python -m airbnb_dwh.gold.build_gold --load
```

Optional dry-run first (`python -m airbnb_dwh.gold.build_gold`) — expect
`dim_city 10 × 23`, `fact_listing 51707 × 36`, `fact_current 2685 × 20`,
`fact_current_eur 2752 × 20`.

## 6. Quality script

```
sql/quality/57_enrichment_refresh_checks.sql
```

10 PASS checks: Lisbon GDP = 31,600 (PT1A) · Budapest `ia_*` populated ·
`ia_price_currency` HUF/GBP/EUR/NULL-paris · `wiki_*` populated ×10 · London
Eurostat still NULL · Eurostat-GDP NULL only for London · IA price NULL only for
Paris · `vw_city_context` price signal covers all 10 cities · FactListing =
51,707 with `real_sum` 34.78 / 18,545.45 · FactCurrentMarketSample (EGP) = 2,685.
Scripts 50–56 still pass unchanged.

## 7. Confirmation — Phase 6 not started

Phase 6 (Power BI dashboard) has **not** been started. No Power BI / semantic
model / report files were created or modified in this commit.
