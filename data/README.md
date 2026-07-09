---
title: Data Folder — Airbnb Europe DWH
tags:
  - data
  - provenance
date: 2026-07-09
---

# Data

**Large raw/intermediate data files are excluded from GitHub. Sample files or schema references
are provided where appropriate.**

Concretely: the raw source CSVs and the join spine **are committed**, because the project should
be reproducible from a single clone. Everything a pipeline run can regenerate is not.

## What is committed

| Path | Size | Why it ships |
|---|---|---|
| `raw/` | ~11 MB, 20 CSVs | The Kaggle source (CC BY 4.0). One clone → full reproducibility |
| `reference/city_reference.csv` | small | The **single join spine** every external source joins through |

`raw/` holds 10 cities × {weekdays, weekends}, 51,707 rows total. `city` and `day_type` live only
in the filenames and are derived during Bronze ingestion — see
[docs/architecture.md](../docs/architecture.md).

## What is excluded, and how to regenerate it

These directories exist with a `.gitkeep` and fill up when you run the pipeline. Combined they are
roughly **800 MB**, dominated by saved HTML snapshots and Inside Airbnb city dumps.

| Path | Contents | Regenerate with |
|---|---|---|
| `bronze/` | `listings.parquet` | `python -m airbnb_dwh.bronze.ingest` |
| `silver/` | `listings_master.parquet`, `listings_enriched.parquet` | `python -m airbnb_dwh.silver.build`, then `python -m airbnb_dwh.external.build_external` |
| `gold/` | *(empty by design)* | Gold is materialized in SQL Server, not on disk |
| `external/` | OSM, Eurostat, World Bank, Wikidata, Inside Airbnb caches; scraped HTML snapshots and current-sample parquets | `python -m airbnb_dwh.external.build_external`; current sample is collected separately |

> [!NOTE]
> `gold/` stays empty on purpose. The Gold star schema lives in SQL Server
> (`localhost\SQLEXPRESS`, database `AirbnbEuropeDWH`), created by the scripts in
> [`sql/`](../sql/README.md) and loaded by `python -m airbnb_dwh.gold.build_gold --load`.

## The current market sample

`external/airbnb_current_sample_playwright/` holds the canonical current EUR sample
(**2,752 rows**, scraped 2026-07-04) plus the raw HTML snapshots it was parsed from. Snapshots are
retained so the parse can be re-run offline without revisiting the site.

Raw listing URLs, room IDs, and titles are **never persisted** — only salted hashes. See
[docs/data_sources.md](../docs/data_sources.md) for the full compliance posture.

## Licence

Base data: Gyódi, K. & Nawaro, Ł. (2021), *Airbnb Prices in European Cities*, CC BY 4.0.
External sources retain their own licences — see
[docs/external_data_registry.md](../docs/external_data_registry.md).
