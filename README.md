# Airbnb Europe Data Warehouse & Power BI Analytics

An end-to-end data engineering project: 20 raw CSVs of 2021 European Airbnb listings are ingested
through a **Bronze → Silver → Gold medallion pipeline** in Python, enriched with open external data
(OpenStreetMap, Eurostat, World Bank, Wikidata, Inside Airbnb), modeled as a **star schema on SQL
Server**, sampled against the **current EUR market** with a browser-automation collector, and
surfaced in a **Power BI** dashboard.

The project's organizing principle is that the data is not allowed to claim more than it knows.
The 2021 source has no listing IDs and no dates, so the warehouse is deliberately shaped to make a
same-listing or time-series comparison *impossible to write by accident*.

> [!IMPORTANT]
> **What `realSum` actually is.** `realSum` is the **total price in EUR for 2 guests staying
> 2 nights** — it is *not* a nightly rate. This repo keeps `realSum` untouched and derives:
>
> | column | formula |
> |---|---|
> | `realSum` | original 2-guests / 2-nights EUR total |
> | `price_per_night_eur` | `realSum / 2` |
> | `price_per_guest` | `realSum / person_capacity` |
> | `price_per_guest_per_night` | `realSum / (2 * person_capacity)` |

## Project goals

1. Build a clean, layered data warehouse with enforced contracts at every boundary.
2. Analyze the historical European Airbnb market across 10 cities.
3. Compare 2021 prices against a **current EUR directional sample** — honestly, at city level.
4. Enrich listings with city economics and neighbourhood location context.
5. Ship a Power BI dashboard whose caveats are visible on the canvas, not buried in a footnote.

## Architecture

```
Raw Data  →  Bronze  →  Silver  →  Gold  →  SQL Server  →  Power BI
```

```
data/raw/  20 Kaggle CSVs · 51,707 rows              [committed, ~11 MB]
    │
    ▼
Bronze     as-is + lineage columns                    data/bronze/listings.parquet
    │      source_file · city · day_type · snapshot_year
    ▼
Silver     typed, cleaned, derived prices,            data/silver/listings_master.parquet
    │      outlier FLAGS (never deletions), bands     33 columns
    │
    ├──► External enrichment                          data/silver/listings_enriched.parquet
    │    OSM · Eurostat · World Bank                  71 columns
    │    Wikidata · Inside Airbnb
    ▼
Gold       star schema                                SQL Server · localhost\SQLEXPRESS
    │
    ▼
Power BI   Import mode over the Gold views            powerbi/AirbnbEuropeDWH.pbix
```

Layer contracts, and why there is no date dimension: [`docs/architecture.md`](docs/architecture.md).

## Repository structure

```
airbnb-europe-dwh/
├── src/airbnb_dwh/          pipeline package — bronze / silver / external / gold / profiling
│   └── external/airbnb_current_sample/   current-market collectors (off the critical path)
├── sql/                     31 idempotent scripts: bootstrap, dims, facts, staging, views, quality
├── powerbi/                 AirbnbEuropeDWH.pbix, theme, semantic model & page specs
├── notebooks/               data profiling and dataset inventory
├── docs/                    architecture, data sources, data dictionary, assumptions, runbook
├── data/                    raw CSVs + join spine committed; pipeline outputs regenerated
├── tests/                   9 pytest modules — one per pipeline gate
├── reports/                 EDA charts produced by the profiling notebook
└── config/config.yaml       paths, thresholds, expected row counts
```

## Data sources

| Source | Role | Grain |
|---|---|---|
| **Gyódi & Nawaro (2021)**, *Airbnb Prices in European Cities* (Kaggle/Zenodo, CC BY 4.0) | Historical base — 51,707 rows, 10 cities × weekday/weekend | listing |
| **Current EUR market sample** — collected with Playwright, 2026-07-04 | Directional comparison — 2,752 rows, 10 cities | listing (sampled) |
| **OpenStreetMap** (Overpass) | POI counts near each listing | coordinates |
| **Eurostat** / **World Bank** / **Wikidata** | City and country economic context | city / country |
| **Inside Airbnb** | Directional validation + neighbourhood location context | city aggregate / coordinate radius |

> [!WARNING]
> The current sample is **directional, not a market census**. It is a bounded, page-limited sample
> of public search results. The Kaggle source contains no listing identifier, so **no same-listing
> matching between 2021 and 2026 exists or is claimed.** Comparisons are city-level medians across
> *different* listings, five years apart, not inflation-adjusted.

Details, compliance posture, and the honest NULLs that are left visible:
[`docs/data_sources.md`](docs/data_sources.md).

## SQL / data warehouse

A **star schema** in the `gold` schema of the `AirbnbEuropeDWH` database.

**Facts**

| Table | Rows | Notes |
|---|---|---|
| `FactListing` | 51,707 | Historical, EUR |
| `FactCurrentMarketSampleEur` | 2,752 | Canonical current fact, `snapshot_sk = 2` |
| `FactCurrentMarketSample` | 2,685 | EGP audit cross-check — **not loaded into Power BI** |
| `ListingLocationContext` | 51,707 | 1:1 key extension of `FactListing` |

**Dimensions**

`DimCity` (10, conformed) · `DimRoomType` (4, conformed) · `DimDayType` (2) ·
`DimHostProfile` (8) · `DimLocationBand` (24) · `DimDatasetSnapshot` (1) ·
`DimCurrentSampleSnapshot` (2)

The two facts have **no relationship to each other**. They meet only through the conformed
`DimCity` and `DimRoomType` — which is precisely what makes the comparison honest. `CREATE` and
`LOAD` are strictly separated: the scripts in `sql/` are idempotent DDL and read-only checks; data
is loaded by Python.

Script map: [`sql/README.md`](sql/README.md) · Run order: [`docs/sql_runbook.md`](docs/sql_runbook.md)
· Columns: [`docs/data_dictionary.md`](docs/data_dictionary.md)

## Power BI dashboard

> [!NOTE]
> **Power BI dashboard is currently in progress. The semantic model, SQL warehouse,
> measures/specs, and initial visuals are prepared. Final report polishing is planned as future
> work.**

The report (`powerbi/AirbnbEuropeDWH.pbix`) is built **manually in Power BI Desktop** in Import
mode over the Gold views — nothing is auto-generated. 14 objects, 12 single-direction
relationships, 40 DAX measures.

**Six visible pages**, plus a hidden `City Detail` drill-through page and a hidden tooltip page:

| Page | Content |
|---|---|
| Executive Overview | KPI cards, bubble map, 2021-vs-current median bar, directional table |
| Historical Airbnb Market | Price-metric field parameter, city/room-type bars, weekday-vs-weekend, price-band and satisfaction charts |
| Current EUR Market Sample | Provenance cards, median €/night by city, sample size, collection-method panel |
| City Context & Enrichment | Two bookmark tabs — *Economy & Tourism* and *Location Context* |
| Historical vs Current EUR | Caveat banner, clustered bar, identity-diagonal scatter, per-city delta table |
| Data Quality / Audit | Status cards, row-count audit, outlier cards, coverage matrix |
| *City Detail* (hidden) | Drill-through on `DimCity[city]` |

Percentage deltas exist **only** as labeled DAX measures beside a caveat banner — never as a SQL
view. The EGP sample is excluded from the model entirely so it cannot leak into a visual.

Specs: [`powerbi/README.md`](powerbi/README.md) · Measures:
[`powerbi/dax_measures.md`](powerbi/dax_measures.md) · Model:
[`powerbi/model_relationships.md`](powerbi/model_relationships.md)

## Screenshots

Place the images in `powerbi/images/` — see [that folder's README](powerbi/images/README.md).

![SQL Schema](powerbi/images/sql_schema.png)

![Power BI Model](powerbi/images/model_view.png)

## Key limitations

These are design constraints, stated up front rather than discovered by a reader:

- **The historical data is a static 2021 snapshot.** No dates, no listing IDs, no booking
  timestamps. Temporal analysis is impossible; `weekday`/`weekend` is the only time-like axis.
- **The current EUR sample is a scraped sample, not the full market** — 2,752 listings across a
  bounded number of search pages.
- **No same-listing matching exists between the historical and current data.** The 2021 source has
  no listing identifier.
- **Price comparisons are directional**: different listings, 2021 vs 2026, not inflation-adjusted,
  and shown only at city level.
- **The Power BI dashboard is still being finalized.**
- **Honest gaps are left visible, not imputed**: London has no 2021 Eurostat NUTS-2 row, Paris has a
  NULL Inside Airbnb price, and 172 listings lack enough neighbours for location context.
- **OSM POIs are fetched today against 2021 listings** — a documented freshness mismatch.

Full register (A-001 … A-022):
[`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md).

## How to run

**Prerequisites:** Python 3.12, SQL Server Express (`localhost\SQLEXPRESS`), ODBC Driver 18,
Power BI Desktop.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # defaults to localhost\SQLEXPRESS, Windows auth
```

Run the pipeline, one layer at a time. Each entrypoint validates its own output and raises rather
than writing a bad parquet.

```powershell
python -m airbnb_dwh.bronze.ingest             # → data/bronze/listings.parquet
python -m airbnb_dwh.silver.build              # → data/silver/listings_master.parquet
python -m airbnb_dwh.external.build_external   # → data/silver/listings_enriched.parquet
python -m airbnb_dwh.gold.build_gold           # dry run — builds the star in memory
```

Create the warehouse objects by running the scripts in [`sql/`](sql/README.md) in numeric order
(see [`docs/sql_runbook.md`](docs/sql_runbook.md)), then load and verify:

```powershell
python -m airbnb_dwh.gold.build_gold --load    # truncate + bulk insert into SQL Server
pytest                                          # pipeline gate tests
```

Run the checks in `sql/quality/` — all must report PASS. Then open
`powerbi/AirbnbEuropeDWH.pbix`.

**Optional** — re-collect the current market sample (needs `requirements-scraping.txt`):

```powershell
python -m airbnb_dwh.external.airbnb_current_sample.build_playwright_sample --full --currency EUR
```

This module is never imported by the pipeline; it is run by hand and only its output is consumed.

## Project status

| Component | Status |
|---|---|
| Data pipeline (Bronze → Silver → External) | ✅ Complete |
| SQL warehouse & star schema | ✅ Complete |
| Quality checks & tests | ✅ Complete |
| External enrichment + location context | ✅ Complete |
| Power BI semantic model & measures | ✅ Complete |
| Power BI dashboard design | 🚧 In progress — final report polishing is future work |

## Notes on the browser-automation module

The instructor-required Selenium work lives in
`src/airbnb_dwh/external/airbnb_current_sample/` — `selenium_collect.py` (collector),
`build_sample.py` (orchestrator), and `parse_results.py` (parser). It was later superseded for
production by a Playwright collector (`playwright_collect.py` + `bs4_parse_results.py`), which
reuses the same assembly, dedup, and validation logic and produced the canonical EUR sample.

Both collectors visit only public search pages, do not bypass login, captcha, or rate limiting, and
use no anti-bot evasion. Listing URLs, room IDs, and titles are never persisted — only salted
hashes. See A-009 and A-014 in [`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md).

## Attributions

Base data: Gyódi, K. & Nawaro, Ł. (2021), *Airbnb Prices in European Cities*, CC BY 4.0 ·
Map/POI data © OpenStreetMap contributors (ODbL) · Eurostat · World Bank Open Data (CC BY 4.0) ·
Inside Airbnb (non-commercial, attribution) · Wikidata (CC0).

Code: MIT — see [`LICENSE`](LICENSE).

## Author

**Ahmed Essam**
