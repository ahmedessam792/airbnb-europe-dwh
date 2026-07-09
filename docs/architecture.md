---
title: Architecture — Airbnb Europe DWH
tags:
  - architecture
  - medallion
date: 2026-07-09
---

# Architecture

A medallion pipeline: each layer has one job, and no layer reaches backwards.

```
data/raw/  20 Kaggle CSVs, 51,707 rows          [committed, ~11 MB]
    │
    ▼
Bronze     as-is + lineage columns              [data/bronze/listings.parquet]
    │      source_file · city · day_type · snapshot_year · ingestion_timestamp_utc
    ▼
Silver     typed, cleaned, derived prices,      [data/silver/listings_master.parquet]
    │      outlier FLAGS, banded dimensions     33 columns
    │
    ├──► External enrichment                    [data/silver/listings_enriched.parquet]
    │    OSM · Eurostat · World Bank            71 columns
    │    Wikidata · Inside Airbnb
    ▼
Gold       star schema on SQL Server            [localhost\SQLEXPRESS, db AirbnbEuropeDWH]
    │
    ▼
Power BI   Import mode over the Gold views      [powerbi/AirbnbEuropeDWH.pbix]
```

## Layer contracts

| Layer | Rule it must never break |
|---|---|
| **Bronze** | Never transforms a value. Adds lineage columns only. Row count must equal 51,707. |
| **Silver** | Never deletes a row. Outliers are **flagged**, not dropped. `real_sum` is never modified. |
| **External** | Joins only through `data/reference/city_reference.csv` — the single join spine. Never invents a row-level key. |
| **Gold** | `CREATE` scripts and `LOAD` code are separate. Loaders truncate and insert; they never run DDL. |

Each layer is an independent `python -m` entrypoint with hard row/column assertions at its
exit. A layer that cannot prove its own output raises rather than writing a bad parquet.

## Why there is no date dimension

The Kaggle source is a **static 2021 snapshot**. It carries no dates, no listing IDs, and no
booking timestamps. A `DimDate` would therefore be fabricated.

Instead the model uses `DimDatasetSnapshot` (one row, describing the vintage of the whole
dataset) and `DimCurrentSampleSnapshot` (one row per scrape run). The only genuine time-like
axis in the historical data is `day_type` ∈ {weekday, weekend}, which is derived from the
source filename and modeled as `DimDayType`.

This is the central honesty constraint of the project: **no temporal analysis is possible on
the historical data**, and the schema is shaped so that nobody can accidentally attempt one.

## Why the two facts never touch

`FactListing` (historical, 51,707 rows) and `FactCurrentMarketSampleEur` (current, 2,752 rows)
have **no relationship between them**. They meet only through the conformed `DimCity` and
`DimRoomType` dimensions.

That is deliberate. The Kaggle data has no listing identifier, so a listing in the 2021 snapshot
cannot be matched to a listing in the 2026 scrape. Any fact-to-fact join would silently imply a
correspondence that does not exist. Comparison is therefore only ever **city-level and
directional**, and the percentage delta lives in a labeled DAX measure beside a caveat banner —
never in a SQL view.

See `assumptions_and_limitations.md` (A-014, A-017, A-020).

## Location context is context, not a match

`gold.ListingLocationContext` is a 1:1 key extension of `FactListing`. For each 2021 listing's
coordinates it stores current Inside Airbnb aggregates computed over a tiered radius
(300 m → 500 m → 1000 m, widening only when a tier has too few neighbours).

It answers *"what does this neighbourhood look like today?"* — never *"what is this listing worth
today?"* Rows with too few neighbours are kept and flagged rather than imputed. See A-022.

## Package layout

```
src/airbnb_dwh/
├── config.py                  loads config/config.yaml + .env, builds the ODBC string
├── logging_setup.py           shared console + rotating file logger
├── bronze/ingest.py           raw CSVs  → bronze parquet
├── silver/
│   ├── build.py               orchestrator: clean → derive → validate
│   ├── clean.py               structural cleaning
│   ├── derive.py              8 derived columns (prices, outlier flags, bands)
│   └── quality_report.py      writes docs/data_quality_report.md
├── external/
│   ├── build_external.py      orchestrator for all enrichment sources
│   ├── osm_enrich.py          Overpass POI counts via BallTree spatial join
│   ├── eurostat_fetch.py      NUTS-2 city indicators
│   ├── worldbank_fetch.py     country indicators
│   ├── insideairbnb_fetch.py  city-level aggregates (validation only)
│   ├── wikidata_fetch.py      city context via public SPARQL
│   ├── ia_location_context.py Phase 4G radius aggregates
│   └── airbnb_current_sample/ current-market scrapers (off the critical path)
├── gold/
│   ├── build_gold.py          builds star frames; --load writes to SQL Server
│   ├── dimensions.py          pure DataFrame → star builders
│   ├── load_current_sample.py resolves canonical current-sample parquet paths
│   └── load_sqlserver.py      truncate + bulk insert helpers (never DDL)
└── profiling/                 Phase 1 analysis library (used by notebooks, not the pipeline)
```

`external/airbnb_current_sample/` is never imported by the pipeline. It is run by hand, and its
**output** is what Gold consumes — see `data_sources.md`.
