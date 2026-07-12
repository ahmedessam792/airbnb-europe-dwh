# Airbnb Europe Data Warehouse & Market Intelligence

An end-to-end data engineering and BI project on the European Airbnb market:

```
Raw data (Kaggle 2021 CSVs)
  → Python cleaning & transformation (Bronze → Silver → Gold)
  → SQL Server data warehouse (star schema)
  → Power BI semantic model & DAX
  → interactive dashboard
```

The organizing principle is that the data is not allowed to claim more than
it knows. The 2021 source has no listing IDs and no dates, so the warehouse
is deliberately shaped to make a same-listing or time-series comparison
*impossible to write by accident* — every historical-vs-current visual in the
dashboard is labeled city-level directional, not a like-for-like comparison.

## Dashboard Preview

![Landing page](docs/img/dashboard/home.png)

![Executive Overview](docs/img/dashboard/executive_overview.png)

## Project Overview

- **Historical baseline** — Gyódi & Nawaro (2021) *Airbnb Prices in European
  Cities*, 51,707 listings across 10 European cities, Kaggle/Zenodo, CC BY 4.0.
- **Current EUR market sample** — 2,752 listings collected with a Playwright
  search-result collector on **2026-07-04**, display currency forced to EUR.
- **City context enrichment** — population, density, tourism nights, GDP/capita,
  and international arrivals from Wikidata, Eurostat, and the World Bank,
  joined at city or country grain.
- **Historical vs current comparison** — city-level and directional only:
  different listings, five years apart, never claimed as same-listing or
  inflation-adjusted.

## Architecture and Data Flow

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
    │    OSM · Eurostat · World Bank               71 columns
    │    Wikidata · Inside Airbnb
    ▼
Gold       star schema                            SQL Server · localhost\SQLEXPRESS
    │
    ▼
Power BI   Import mode over the Gold views        powerbi/AirbnbEuropeDWH.pbix
```

Layer contracts, and why there is no date dimension:
[`docs/architecture.md`](docs/architecture.md).

## Data Warehouse Schema

![Airbnb Europe star schema](docs/img/schema/airbnb_europe_star_schema.png)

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

The two facts have **no relationship to each other**. They meet only through
the conformed `DimCity` and `DimRoomType` — which is precisely what keeps the
comparison honest. `CREATE` and `LOAD` are strictly separated: the scripts in
`sql/` are idempotent DDL and read-only checks; data is loaded by Python.

Script map: [`sql/README.md`](sql/README.md) · Run order:
[`docs/sql_runbook.md`](docs/sql_runbook.md) · Columns:
[`docs/data_dictionary.md`](docs/data_dictionary.md)

## Power BI Model

![Power BI semantic model](docs/img/dashboard/powerbi_model.png)

This is a different diagram from the schema above: the SQL image is the
physical Gold-layer ER model; this one is the **Power BI Tabular semantic
model** as loaded into the report — measure tables, hidden key columns, and
two model-only helper tables that exist only inside Power BI (`DimPriceBand`
for price-band sort order, `ContextCoverageSource` for the coverage-by-source
matrix), never in the SQL warehouse.

## Dashboard Pages

| Page | Preview |
|---|---|
| **Landing / Home** — cinematic cover page with the project's key numbers and page navigation | ![Home](docs/img/dashboard/home.png) |
| **Executive Overview** — market at a glance: listings, cities, medians, current sample, city map | ![Executive Overview](docs/img/dashboard/executive_overview.png) |
| **Historical Airbnb Market** — 2021 price drivers by city, room type, distance band, and host profile | ![Historical Market](docs/img/dashboard/historical_market.png) |
| **Current EUR Market Sample** — collection provenance and the sampled EUR signal by city | ![Current EUR Market](docs/img/dashboard/current_eur_market.png) |
| **City Context & Enrichment — Economy & Tourism** — population, density, tourism nights, GDP/capita by source | ![City Context — Economy & Tourism](docs/img/dashboard/city_context_economy_tourism.png) |
| **City Context & Enrichment — Location Context** — current Inside Airbnb signal around each city | ![City Context — Location Context](docs/img/dashboard/city_context_location_context.png) |
| **Historical vs Current EUR Comparison** — city-level directional deltas, then vs now | ![Comparison](docs/img/dashboard/comparison.png) |

A **Data Quality / Audit** page (row-count reconciliation, outlier and
coverage checks) and two hidden pages — a **City Detail** drill-through and a
**report-page tooltip** for city hover cards — complete the report; see
[`powerbi/README.md`](powerbi/README.md) for the full page list.

## Key Features

- Python ETL with a **Bronze → Silver → Gold** medallion pipeline and
  layer-level validation (each entrypoint raises rather than writing a bad
  parquet).
- **SQL Server dimensional model** — 31 idempotent DDL/quality scripts, Gold
  analytical views for Power BI.
- **Power BI semantic model** — single-direction relationships only, DAX
  measures, Power Query, a field-parameter metric switcher.
- Custom **dashboard design system** — a cinematic landing page, consistent
  page navigation, a bookmark-driven floating filter panel, a report-page
  tooltip, and a City Detail drill-through.
- **Current EUR web-scraping sample** via Playwright + BeautifulSoup, with an
  isolated, superseded Selenium module kept for academic reference.
- **City context enrichment** from four independent open sources, joined at
  the correct grain (city, country, or external) and labeled with source and
  currency.
- **Historical vs current directional comparison**, deliberately incapable of
  claiming same-listing or inflation-adjusted results.

## Technology Stack

- **Python** — pandas, PyArrow, NumPy, scikit-learn (spatial joins)
- **Playwright + BeautifulSoup** — current EUR market sample collector
- **Selenium** — isolated academic demo module, superseded for production use
- **SQL Server** — Gold-layer star schema, T-SQL
- **Power BI** — semantic model, DAX, Power Query
- **HTML / CSS** — landing-page render source
- **Figma** — design system and background-frame source
- **Git / GitHub** — version control

## Repository Structure

```
src/airbnb_dwh/    pipeline package — bronze / silver / external / gold / profiling
sql/               31 idempotent scripts: bootstrap, dims, facts, staging, views, quality
notebooks/         data profiling and dataset inventory
powerbi/           AirbnbEuropeDWH.pbix, theme, README
design/            Figma background-frame source, tokens, landing-page HTML
docs/              architecture, data sources, data dictionary, assumptions, runbook
docs/img/          dashboard screenshots and the star-schema image
reports/           EDA charts produced by the profiling notebook
tests/             pipeline gate tests
```

## How to Explore

- **Power BI Desktop** is required to open the report:
  [`powerbi/AirbnbEuropeDWH.pbix`](powerbi/AirbnbEuropeDWH.pbix)
- **Dashboard screenshots:** [`docs/img/dashboard/`](docs/img/dashboard/)
- **Schema diagram:**
  [`docs/img/schema/airbnb_europe_star_schema.png`](docs/img/schema/airbnb_europe_star_schema.png)
- **SQL scripts:** [`sql/`](sql/README.md)
- **Python pipeline:** [`src/airbnb_dwh/`](src/airbnb_dwh/)
- **Documentation:** [`docs/`](docs/)

To run the pipeline from a fresh clone:

**Prerequisites:** Python 3.12, SQL Server Express (`localhost\SQLEXPRESS`),
ODBC Driver 18, Power BI Desktop.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # defaults to localhost\SQLEXPRESS, Windows auth
```

```powershell
python -m airbnb_dwh.bronze.ingest             # → data/bronze/listings.parquet
python -m airbnb_dwh.silver.build              # → data/silver/listings_master.parquet
python -m airbnb_dwh.external.build_external   # → data/silver/listings_enriched.parquet
python -m airbnb_dwh.gold.build_gold           # dry run — builds the star in memory
```

Create the warehouse objects by running the scripts in [`sql/`](sql/README.md)
in numeric order (see [`docs/sql_runbook.md`](docs/sql_runbook.md)), then load
and verify:

```powershell
python -m airbnb_dwh.gold.build_gold --load    # truncate + bulk insert into SQL Server
pytest                                          # pipeline gate tests
```

Run the checks in `sql/quality/` — all must report PASS. Then open
`powerbi/AirbnbEuropeDWH.pbix`.

## Data and Comparison Limitations

- The historical and current datasets contain **different listings** — no
  listing-level identifier connects them.
- **Sample sizes differ** — 51,707 historical rows vs 2,752 current rows.
- The historical-vs-current comparison is **directional at city level only**.
- It is **not same-listing matched** and **not inflation-adjusted**.
- The current sample reflects its collection date (2026-07-04) and query
  setup (2 guests, 2 nights, first ≤15 result pages per city) — it is a
  bounded search-result sample, not a market census.

Full register (A-001 … A-022):
[`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md).

## Project Assets

- Power BI report: [`powerbi/AirbnbEuropeDWH.pbix`](powerbi/AirbnbEuropeDWH.pbix)
- Dashboard screenshots: [`docs/img/dashboard/`](docs/img/dashboard/)
- Star-schema diagram: [`docs/img/schema/airbnb_europe_star_schema.png`](docs/img/schema/airbnb_europe_star_schema.png)
- Power BI model view: [`docs/img/dashboard/powerbi_model.png`](docs/img/dashboard/powerbi_model.png)
- Architecture: [`docs/architecture.md`](docs/architecture.md)
- Data dictionary: [`docs/data_dictionary.md`](docs/data_dictionary.md)
- Assumptions & limitations: [`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md)

## Attributions

Base data: Gyódi, K. & Nawaro, Ł. (2021), *Airbnb Prices in European Cities*,
CC BY 4.0 · Map/POI data © OpenStreetMap contributors (ODbL) · Eurostat ·
World Bank Open Data (CC BY 4.0) · Inside Airbnb (non-commercial, attribution)
· Wikidata (CC0).

Code: MIT — see [`LICENSE`](LICENSE).

## Author

**Ahmed Essam**
