---
title: SQL Runbook — Phase 5 Gold Warehouse
tags:
  - documentation
  - phase-5
  - sql-server
  - runbook
date: 2026-07-04
---

# SQL Runbook — Gold Warehouse

Step-by-step to build and load `AirbnbEuropeDWH` on `localhost\SQLEXPRESS`.
CREATE is done by the `sql/` scripts (run manually in SSMS / Azure Data Studio);
LOAD is done by the Python module. **Nothing runs automatically.**

> [!warning] Three facts, no cross-join
> `FactListing` is historical Kaggle 2021 (EUR). The two current-sample facts share
> only `DimCity` / `DimRoomType` with it and are **never** row-joined; `real_sum` is
> never altered.

> [!important] Current-sample source of truth for Power BI
> - **`gold.FactCurrentMarketSampleEur` (EUR) is the CANONICAL current sample** for the
>   dashboard historical-vs-current comparison — its currency matches the Kaggle EUR
>   prices. The main Power BI model uses the **EUR** fact and the EUR views
>   (`gold.vw_current_market_sample_eur`, `gold.vw_historical_vs_current_city_price_eur`).
> - **`gold.FactCurrentMarketSample` (EGP) is retained for AUDIT / back-up only.** It is
>   never deleted and never modified, but it is **not** the comparison source. In Power BI
>   it can be **hidden or not loaded** unless a dedicated audit page is wanted; the EGP
>   views are audit-only.
> - See A-017 in [assumptions_and_limitations.md](assumptions_and_limitations.md).

---

## Prerequisites

- SQL Server Express running at `localhost\SQLEXPRESS` (Windows auth).
- `.env` present (copy from `.env.example`) — connection settings.
- Python venv with `pip install -r requirements.txt` (adds `pyodbc`, `sqlalchemy`).
- Parquets present:
  - `data/silver/listings_enriched.parquet` (51,707 × 71 — Phase 4G-a2 added 15 `ia_context_*` columns)
  - `data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_full.parquet` (2,685 × 16)
  - `data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_eur_full.parquet` (2,752 × 16)

Connection string (from `.env`, Windows auth):
`Driver={ODBC Driver 18 for SQL Server};Server=localhost\SQLEXPRESS;Database=AirbnbEuropeDWH;Trusted_Connection=yes;TrustServerCertificate=yes`

---

## Step 1 — CREATE (run once, in order)

Run these in SSMS / ADS. All are idempotent (`IF NOT EXISTS` / `CREATE OR ALTER`),
so re-running is safe.

| # | Script | Context |
|---|--------|---------|
| 1 | `sql/00_create_database.sql` | master |
| 2 | `sql/01_create_schemas.sql` | AirbnbEuropeDWH |
| 3 | `sql/staging/30_silver_listings_staging.sql` | AirbnbEuropeDWH |
| 4 | `sql/staging/31_silver_current_sample_staging.sql` | AirbnbEuropeDWH |
| 5 | `sql/dims/10_dim_city.sql` | AirbnbEuropeDWH |
| 6 | `sql/dims/11_dim_room_type.sql` | AirbnbEuropeDWH |
| 7 | `sql/dims/12_dim_host_profile.sql` | AirbnbEuropeDWH |
| 8 | `sql/dims/13_dim_day_type.sql` | AirbnbEuropeDWH |
| 9 | `sql/dims/14_dim_location_band.sql` | AirbnbEuropeDWH |
| 10 | `sql/dims/15_dim_dataset_snapshot.sql` | AirbnbEuropeDWH |
| 11 | `sql/dims/16_dim_current_sample_snapshot.sql` | AirbnbEuropeDWH |
| 12 | `sql/fact/20_fact_listing.sql` | AirbnbEuropeDWH |
| 13 | `sql/fact/22_fact_current_market_sample.sql` | AirbnbEuropeDWH |
| 14 | `sql/views/40_gold_views.sql` | AirbnbEuropeDWH |
| 15 | `sql/views/41_current_sample_views.sql` | AirbnbEuropeDWH |
| 16 | `sql/views/42_city_context_view.sql` | AirbnbEuropeDWH |
| 17 | `sql/staging/32_silver_current_sample_eur_staging.sql` | AirbnbEuropeDWH |
| 18 | `sql/fact/24_fact_current_market_sample_eur.sql` | AirbnbEuropeDWH |
| 19 | `sql/views/43_current_sample_eur_views.sql` | AirbnbEuropeDWH |
| 20 | `sql/fact/26_listing_location_context.sql` | AirbnbEuropeDWH |
| 21 | `sql/views/44_listing_context_views.sql` | AirbnbEuropeDWH |

**Phase 5-EUR (additive):** scripts 17–19 add the EUR current sample —
`silver.airbnb_current_sample_eur`, `gold.FactCurrentMarketSampleEur`, and the two
EUR views. They are `IF NOT EXISTS` / `CREATE OR ALTER` and touch nothing existing.
The second `DimCurrentSampleSnapshot` row (EUR, `snapshot_sk=2`) comes from the Python
load — no DDL change to that dimension. `gold.FactCurrentMarketSample` (EGP, 2,685) is
never modified.

> [!important] Phase 4E upgrade — re-run scripts 3, 5, 10, 16 on an existing DB
> Phase 4E changed four scripts; each carries an idempotent upgrade block, so
> **re-running them on an existing database applies the change and re-running
> again is a no-op**:
> - `sql/staging/30_silver_listings_staging.sql` (#3) — adds 5 `wiki_*` columns.
> - `sql/dims/10_dim_city.sql` (#5) — renames `ia_median_price_current_usd` →
>   `ia_median_price_current_local` (A-011 correction) and adds
>   `ia_price_currency` + 5 `wiki_*` columns.
> - `sql/dims/15_dim_dataset_snapshot.sql` (#10) — adds `wikidata_fetch_date`.
> - `sql/views/42_city_context_view.sql` (#16) — `CREATE OR ALTER`; price signal
>   now labels the IA local currency and falls back to the Phase 4D EUR sample
>   for Paris (A-013/A-016). **Run it after script 18** (the EUR fact) on a
>   fresh install, since the view now references `FactCurrentMarketSampleEur`.
> Then reload with `--load` (Step 2) and run quality script 57 (Step 3).

Dims must exist before facts (FK targets). Views last (they reference all tables).

> [!important] Phase 4G-b upgrade — re-run script 3, then run 20 and 21
> Phase 4G-b added the historical location context. On an existing database:
> - re-run `sql/staging/30_silver_listings_staging.sql` (#3) — its idempotent
>   upgrade block adds the 15 `ia_context_*` columns (Silver is 71 columns
>   since Phase 4G-a2);
> - run `sql/fact/26_listing_location_context.sql` (#20) — creates
>   `gold.ListingLocationContext`, the 1:1 extension of FactListing
>   (`listing_sk` PK = FK; context, never a listing match — A-022);
> - run `sql/views/44_listing_context_views.sql` (#21).
> Then reload with `--load` (Step 2) and run quality scripts 50–57 (must pass
> unchanged) plus the new 59 (Step 3).

`42_city_context_view.sql` is additive and read-only over `gold.DimCity` — it
adds gap-friendly GDP + price-signal *display* fields (each with `_source` and
`_currency`) so dashboards don't break on the honest source-specific NULLs.
It changes no DimCity data and cross-fills nothing (A-016). Being
`CREATE OR ALTER`, it can be run on its own at any time without re-running the
rest.

---

## Step 2 — LOAD (Python, pyodbc / SQLAlchemy)

First **dry-run** (builds every frame in memory, prints shapes, touches no DB):

```
python -m airbnb_dwh.gold.build_gold
```

Expected: `fact_listing 51707 × 36`, `listing_location_context 51707 × 16`
(Phase 4G-b), `fact_current 2685 × 20`, `fact_current_eur 2752 × 20`,
`dim_location_band 24`, `dim_city 10 × 23`. Then load for real:

```
python -m airbnb_dwh.gold.build_gold --load
```

The loader clears in FK-safe order (facts → dims → staging) and reloads
(staging → dims → facts) in one transaction — **idempotent**, re-runnable.
Surrogate keys are deterministic (Python-assigned by sorted natural key), so a
reload reproduces identical keys.

---

## Step 3 — Quality checks (run, scan for FAIL)

| Script | Verifies |
|--------|----------|
| `sql/quality/50_row_count_reconciliation.sql` | FactListing=51,707; FactCurrent=2,685; silver=gold |
| `sql/quality/51_orphan_fk_check.sql` | 0 orphan FKs on both facts |
| `sql/quality/52_null_check.sql` | real_sum / FKs / current_price / currency not null |
| `sql/quality/53_duplicate_check.sql` | lineage unique; no dup url_hash within city |
| `sql/quality/54_outlier_check.sql` | real_sum min/max 34.78 / 18,545.45; outliers flagged |
| `sql/quality/55_current_sample_checks.sql` | 10 cities; EGP; unknown member used; historical re-asserted |
| `sql/quality/56_current_sample_eur_checks.sql` | EUR fact 10 cities / EUR-only / no orphans / no dup url; snapshot has EGP(1)+EUR(2); EGP 2,685 + FactListing 51,707 unchanged |
| `sql/quality/57_enrichment_refresh_checks.sql` | Phase 4E: Lisbon GDP=31,600 (PT1A); Budapest ia_* filled; ia_price_currency HUF/GBP/EUR/NULL-paris; wiki_* ×10; London eurostat still NULL; view covers 10 cities; historical invariants re-asserted |
| `sql/quality/59_location_context_checks.sql` | Phase 4G-b: context 51,707 & true 1:1 with FactListing; rating/shares/index ranges; radius↔status consistency (172 insufficient documented); currency⇔price companion; Paris price/currency/index NULL; historical + current-sample invariants re-asserted |

Every check prints `PASS` / `FAIL`. All should be `PASS`.

---

## Step 4 — Business queries (optional)

`sql/business_queries/business_queries.sql` — 10 analytical queries mirroring the
dashboard pages, including `BQ-09` (directional historical-vs-current) and
`BQ-10` (row-count audit).

---

## Idempotency / rebuild

- Re-running any CREATE script is a no-op (already-exists guard).
- Re-running `--load` fully clears and reloads (DELETE, not TRUNCATE, so FK
  references are respected). Deterministic keys ⇒ identical state.
- Full reset: `DROP DATABASE AirbnbEuropeDWH;` then start at Step 1.

## Currency & comparison rule

`vw_historical_vs_current_city_price` exposes EUR and EGP in separately named,
unit-suffixed columns with **no delta/ratio**. A true percentage comparison needs
a documented FX conversion (future `DimFxRate`) and is intentionally not provided.
See A-015 in [assumptions_and_limitations.md](assumptions_and_limitations.md).
