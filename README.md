# Airbnb Europe Data Warehouse & Power BI Analytics

An end-to-end data engineering project on the European Airbnb market. Twenty raw CSVs of 2021
listings are ingested through a **Bronze → Silver → Gold medallion pipeline** in Python, enriched
with open external data, modeled as a **star schema on SQL Server**, sampled against the current
EUR market with a browser-automation collector, and surfaced in **Power BI**.

The organizing principle is that the data is not allowed to claim more than it knows. The 2021
source has no listing IDs and no dates, so the warehouse is deliberately shaped to make a
same-listing or time-series comparison *impossible to write by accident*.

## Visual Preview

**Power BI semantic model**

![Power BI Model View](powerbi/images/model_view.jpeg)

**SQL star schema**

![SQL Star Schema](powerbi/images/sql_schema.png)

## Project Highlights

- Built a **Gold-layer star schema** with conformed dimensions.
- Created the SQL Server fact/dimension model — 31 idempotent scripts.
- Processed **51,707 rows** of historical Airbnb 2021 data across 10 cities.
- Built a current **EUR sample pipeline** using a Playwright collector.
- Prepared the Power BI semantic model, 40 DAX measures, and dashboard.
- Added data quality checks, pipeline gate tests, and a documented assumptions register.

> [!IMPORTANT]
> **What `realSum` actually is.** It is the **total price in EUR for 2 guests staying 2 nights** —
> not a nightly rate. This repo keeps `realSum` untouched and derives `price_per_night_eur`
> (`realSum / 2`), `price_per_guest` (`realSum / person_capacity`), and
> `price_per_guest_per_night` (`realSum / (2 * person_capacity)`).

## Architecture

```
Raw Data  →  Bronze  →  Silver  →  Gold  →  SQL Server  →  Power BI
```

```
data/raw/  20 Kaggle CSVs · 51,707 rows          [committed, ~11 MB]
    │
    ▼
Bronze     as-is + lineage columns                data/bronze/listings.parquet
    │
    ▼
Silver     typed, cleaned, derived prices,        data/silver/listings_master.parquet
    │      outlier FLAGS (never deletions)        33 columns
    │
    ├──► External enrichment                      data/silver/listings_enriched.parquet
    │    OSM · Eurostat · World Bank              71 columns
    │    Wikidata · Inside Airbnb
    ▼
Gold       star schema                            SQL Server · localhost\SQLEXPRESS
    │
    ▼
Power BI   Import mode over the Gold views        powerbi/AirbnbEuropeDWH.pbix
```

Layer contracts, and why there is no date dimension: [`docs/architecture.md`](docs/architecture.md).

## Main Folder Structure

```
src/airbnb_dwh/   pipeline package — bronze / silver / external / gold / profiling
sql/              31 idempotent scripts: bootstrap, dims, facts, staging, views, quality
notebooks/        data profiling and dataset inventory
powerbi/          AirbnbEuropeDWH.pbix, theme, screenshots
reports/          EDA charts produced by the profiling notebook
docs/             architecture, data sources, data dictionary, assumptions, runbook
```

## Data Warehouse Model

A **star schema** in the `gold` schema of the `AirbnbEuropeDWH` database.

**Facts**

| Table | Rows | Notes |
|---|---|---|
| `FactListing` | 51,707 | Historical Airbnb 2021 listings, EUR |
| `FactCurrentMarketSampleEur` | 2,752 | Current EUR sample — canonical current fact |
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

## Data Sources

| Source | Role |
|---|---|
| **Gyódi & Nawaro (2021)**, *Airbnb Prices in European Cities* (Kaggle/Zenodo, CC BY 4.0) | Historical base — 51,707 rows |
| **Current EUR market sample** — collected with Playwright | Directional comparison — 2,752 rows |
| **OpenStreetMap** (Overpass) | POI counts near each listing |
| **Eurostat** / **World Bank** / **Wikidata** | City and country economic context |
| **Inside Airbnb** | Directional validation + neighbourhood location context |

> [!WARNING]
> The current sample is **directional, not a market census** — a bounded, page-limited sample of
> public search results. The Kaggle source contains no listing identifier, so **no same-listing
> matching between 2021 and 2026 exists or is claimed.**

Details and compliance posture: [`docs/data_sources.md`](docs/data_sources.md).

## Power BI

> [!NOTE]
> **The dashboard is in progress.** The semantic model, SQL warehouse, measures, and initial visuals
> are prepared. Final report polishing is planned as future work.

- The **PBIX is included** — `powerbi/AirbnbEuropeDWH.pbix`.
- The **model and schema are prepared**: 14 objects, 12 single-direction relationships, 40 DAX
  measures, built manually in Import mode over the Gold views.
- **Screenshots are included** above and in `powerbi/images/`.

Six visible pages — Executive Overview, Historical Airbnb Market, Current EUR Market Sample, City
Context & Enrichment, Historical vs Current EUR, and Data Quality / Audit — plus a hidden City
Detail drill-through page and a hidden tooltip page. See [`powerbi/README.md`](powerbi/README.md).

## Limitations

- **The historical data is a static 2021 snapshot.** No dates, no listing IDs. Temporal analysis is
  impossible; `weekday`/`weekend` is the only time-like axis.
- **The current EUR sample is directional, not the full market** — 2,752 listings across a bounded
  number of search pages.
- **No same-listing matching** exists between the historical and current data.
- **The Power BI dashboard is still being finalized.**

Full register (A-001 … A-022):
[`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md).

## How to Run

**Prerequisites:** Python 3.12, SQL Server Express (`localhost\SQLEXPRESS`), ODBC Driver 18,
Power BI Desktop.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # defaults to localhost\SQLEXPRESS, Windows auth
```

Run the pipeline one layer at a time. Each entrypoint validates its own output and raises rather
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

## Browser-Automation Module

The Selenium work lives in `src/airbnb_dwh/external/airbnb_current_sample/`. It was later superseded
for production by a Playwright collector, which reuses the same assembly, dedup, and validation
logic and produced the canonical EUR sample.

Both collectors visit only public search pages, do not bypass login, captcha, or rate limiting, and
use no anti-bot evasion. Listing URLs, room IDs, and titles are never persisted — only salted hashes.

## Attributions

Base data: Gyódi, K. & Nawaro, Ł. (2021), *Airbnb Prices in European Cities*, CC BY 4.0 ·
Map/POI data © OpenStreetMap contributors (ODbL) · Eurostat · World Bank Open Data (CC BY 4.0) ·
Inside Airbnb (non-commercial, attribution) · Wikidata (CC0).

Code: MIT — see [`LICENSE`](LICENSE).

## Author

**Ahmed Essam**
