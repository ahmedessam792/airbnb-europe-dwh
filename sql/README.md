---
title: SQL Layer — Airbnb Europe DWH
tags:
  - sql
  - star-schema
date: 2026-07-09
---

# SQL Layer

31 idempotent scripts building the `AirbnbEuropeDWH` Gold star schema on SQL Server
(`localhost\SQLEXPRESS`, Windows auth).

> [!NOTE]
> **`CREATE` and `LOAD` are strictly separate.** Every script here is either idempotent DDL or a
> read-only check. Data is loaded by Python (`python -m airbnb_dwh.gold.build_gold --load`), which
> truncates and inserts but never runs DDL. You can re-run any script in this folder safely.

Run order is documented in [docs/sql_runbook.md](../docs/sql_runbook.md). The numeric prefixes
encode that order.

## Folder map

| Folder | Scripts | What it does |
|---|---|---|
| _(root)_ | `00_create_database.sql`, `01_create_schemas.sql` | Bootstrap: database, then the `silver` and `gold` schemas |
| `dims/` | `10` – `16` | The seven dimensions |
| `fact/` | `20`, `22`, `24`, `26` | The two facts, the audit fact, and the location-context extension |
| `staging/` | `30` – `32` | Verbatim mirrors of the Silver parquet files, loaded before the star is built |
| `views/` | `40` – `44` | The Power BI connection layer |
| `quality/` | `50` – `57`, `59` | Read-only PASS/FAIL checks — run after every load |
| `business_queries/` | `business_queries.sql` | Analytical queries mirroring the dashboard pages |

## Dimensions — `dims/`

| Script | Table | Rows | Notes |
|---|---|---|---|
| `10_dim_city.sql` | `DimCity` | 10 | Conformed. Carries external enrichment + Wikidata context |
| `11_dim_room_type.sql` | `DimRoomType` | 4 | Conformed — shared by both facts |
| `12_dim_host_profile.sql` | `DimHostProfile` | 8 | Historical only |
| `13_dim_day_type.sql` | `DimDayType` | 2 | Historical only — weekday / weekend |
| `14_dim_location_band.sql` | `DimLocationBand` | 24 | Historical only — distance × metro bands |
| `15_dim_dataset_snapshot.sql` | `DimDatasetSnapshot` | 1 | Provenance of the 2021 Kaggle vintage |
| `16_dim_current_sample_snapshot.sql` | `DimCurrentSampleSnapshot` | 2 | One row per scrape run (EGP, EUR) |

There is **no date dimension** — the source is a static 2021 snapshot with no dates. See
[docs/architecture.md](../docs/architecture.md).

## Facts — `fact/`

| Script | Table | Rows | Notes |
|---|---|---|---|
| `20_fact_listing.sql` | `FactListing` | 51,707 | Historical, EUR |
| `24_fact_current_market_sample_eur.sql` | `FactCurrentMarketSampleEur` | 2,752 | **Canonical** current fact, `snapshot_sk = 2` |
| `22_fact_current_market_sample.sql` | `FactCurrentMarketSample` | 2,685 | EGP — audit cross-check, **not loaded into Power BI** |
| `26_listing_location_context.sql` | `ListingLocationContext` | 51,707 | 1:1 extension of `FactListing`; `listing_sk` is both PK and FK |

The two facts have **no relationship to each other**. They meet only through the conformed
`DimCity` and `DimRoomType`. That is the honest city-level comparison — there is no listing ID in
the 2021 source, so no same-listing match is possible.

Indexes are declared inline in the dimension and fact DDL; there is no separate index script.

## Views — `views/`

The Power BI report imports from these, never from raw tables.

| Script | Provides |
|---|---|
| `40_gold_views.sql` | Historical star views |
| `41_current_sample_views.sql` | EGP sample + directional comparison |
| `42_city_context_view.sql` | `vw_city_context` — additive over `DimCity` |
| `43_current_sample_eur_views.sql` | EUR, currency-consistent views |
| `44_listing_context_views.sql` | Location-context views |

## Quality checks — `quality/`

Read-only. Each emits an explicit PASS / FAIL. Run all of them after every load; a phase is not
done until they pass.

| Script | Checks |
|---|---|
| `50_row_count_reconciliation.sql` | Row counts survive the load |
| `51_orphan_fk_check.sql` | No fact row points at a missing dimension key |
| `52_null_check.sql` | No unexpected NULLs |
| `53_duplicate_check.sql` | No duplicate surrogate or business keys |
| `54_outlier_check.sql` | Price invariants survived the load |
| `55_current_sample_checks.sql` | EGP sample shape |
| `56_current_sample_eur_checks.sql` | EUR sample shape and currency purity |
| `57_enrichment_refresh_checks.sql` | External enrichment coverage |
| `59_location_context_checks.sql` | Phase 4G tiered-radius coverage and flags |

## Connecting

Server and database come from `.env` (copy `.env.example`). No credentials are stored in any
script — the DDL hardcodes only the database *name* via `USE [AirbnbEuropeDWH]`.
