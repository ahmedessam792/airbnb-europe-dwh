---
title: External Data Registry
tags:
  - documentation
  - data-sources
  - phase-4
date: 2026-07-03
---

# External Data Registry

Enrichment sources for the Airbnb Europe DWH. Every source records merge LEVEL, match CONFIDENCE, and implementation status.

> [!warning] Golden rule
> Never claim a row-level join you cannot justify with a real key.
> All external joins go through [[data/reference/city_reference.csv]] — the single join spine.

## Base dataset recap

Gyódi & Nawaro 2021, 10 cities × {weekday, weekend}, 51,707 rows. No date, no listing_id.
Join keys available: `city` (from filename), `lat`/`lng` (per row), `country_code` (via city_reference).

**Enriched output:** `data/silver/listings_enriched.parquet` — 51,707 rows × 51 columns.
Silver master `data/silver/listings_master.parquet` is **never modified**.

---

## 1. OpenStreetMap — Overpass API

**Status:** ✅ Implemented (Phase 4). Source: `src/airbnb_dwh/external/osm_enrich.py`

| Column | POI type | Radius | Merge level |
|--------|----------|--------|-------------|
| `poi_restaurants_500m` | `amenity=restaurant` | 500 m | ROW (BallTree) |
| `poi_cafes_500m` | `amenity=cafe` | 500 m | ROW (BallTree) |
| `poi_bars_500m` | `amenity=bar` | 500 m | ROW (BallTree) |
| `poi_transit_stops_500m` | bus/rail/tram stops | 500 m | ROW (BallTree) |
| `poi_attractions_1km` | `tourism=attraction` | 1 km | ROW (BallTree) |
| `poi_museums_1km` | `tourism=museum` | 1 km | ROW (BallTree) |
| `poi_parks_1km` | `leisure=park` | 1 km | ROW (BallTree) |
| `poi_density_score` | min-max log-sum of all 7 | — | derived |

- **Licence:** ODbL (attribution required, share-alike on derived DB).
- **Merge key:** listing `lat`/`lng` → scikit-learn BallTree (haversine metric) against city-bbox POI cache. ONE query per city × category (70 total), NEVER per listing.
- **Match confidence:** HIGH — real GPS coordinates, haversine-exact radius.
- **Cache:** `data/external/osm/{city}_{category}.json` — idempotent, skip if exists. Invalidate manually.
- **Freshness:** live OSM at pipeline run time (not 2021). See [[docs/assumptions_and_limitations#A-005]].
- **Fetch date (Phase 4):** 2026-07-03.
- **Dashboard value:** VERY HIGH — Location Intelligence page, strongest price-driver signal.

> [!note] User-Agent requirement
> The Overpass API requires a meaningful `User-Agent` header; Python's default UA returns HTTP 406.
> The implementation sends `User-Agent: airbnb-europe-dwh-portfolio/1.0 (educational data project)`.

---

## 2. Eurostat REST API

**Status:** ✅ Implemented (Phase 4). Source: `src/airbnb_dwh/external/eurostat_fetch.py`

| Column | Dataset | Filter |
|--------|---------|--------|
| `eurostat_tourism_nights_2021` | `TOUR_OCC_NIN2` | freq=A, nace_r2=I551-I553, c_resid=TOTAL, unit=NR; geo = `nuts_region_code` |
| `eurostat_gdp_per_capita_2021` | `NAMA_10R_2GDP` | freq=A, unit=EUR_HAB; geo = `eurostat_gdp_geo_code` (Lisbon → PT1A, A-019) |

- **Source:** Eurostat REST API (direct HTTP, not the `eurostat` Python package — more reliable for NUTS filtering).
  URL: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{DATASET}?geo={nuts}&time=2021`
- **Licence:** open, free reuse with attribution.
- **Merge key:** city → `nuts_region_code` in city_reference → Eurostat NUTS-2 code.
- **Match confidence:** MEDIUM-HIGH (NUTS-2 mapping manually verified per city).
- **Cache:** `data/external/eurostat/{dataset}.pkl`

> [!important] London / UKI — NULL (post-Brexit, A-004)
> The UK stopped reporting NUTS data to Eurostat after Brexit. HTTP 400 returned for UKI, 2019+.
> London's `eurostat_tourism_nights_2021` and `eurostat_gdp_per_capita_2021` are **permanently NULL**.
> Do NOT fill with World Bank or other values — these are Eurostat-only columns.
> See [[docs/assumptions_and_limitations#A-004]].

> [!note] Lisbon GDP — NUTS-2024 code change (Phase 4E, A-019)
> Portugal's NUTS-2024 revision discontinued PT17; the GDP dataset serves 2021
> only under **PT1A (Grande Lisboa)** while the tourism back-series stays on PT17.
> `city_reference.csv` therefore carries a per-dataset `eurostat_gdp_geo_code`.
> Same source, same dataset, same unit — only the region code was stale.

- **Other 9 cities:** confirmed non-null for both datasets (2021 vintage).
- **Dashboard value:** HIGH — "price vs local economy" narrative, market-context visuals.

---

## 3. World Bank Open Data

**Status:** ✅ Implemented (Phase 4). Source: `src/airbnb_dwh/external/worldbank_fetch.py`

| Column | Indicator | Notes |
|--------|-----------|-------|
| `wb_gdp_per_capita_usd_2021` | `NY.GDP.PCAP.CD` | USD, country-level, year=2021 |
| `wb_tourism_arrivals_2019` | `ST.INT.ARVL` | international arrivals, country, year=2019 (see A-012) |
| `wb_cpi_2021` | `FP.CPI.TOTL` | consumer price index, country, year=2021 |

- **Source:** `wbgapi` Python library. Licence: CC-BY 4.0.
- **Merge key:** city → `country_code` (ISO alpha-2) → converted to alpha-3 for wbgapi. Year=2021 for GDP/CPI; year=2019 for tourism arrivals (2021 not reported, see A-012).
- **Match confidence:** MEDIUM (country granularity only; all cities in a country share the same value).
- **Primary use for London:** GBR values are the only economic fallback where Eurostat is NULL.
- **Cache:** `data/external/worldbank/{indicator_safe}.pkl`
- **Dashboard value:** MEDIUM overall; HIGH for London where Eurostat is unavailable.

---

## 4. Inside Airbnb — city-level market signal

**Status:** ✅ Implemented (Phase 4). Source: `src/airbnb_dwh/external/insideairbnb_fetch.py`

| Column | Computation |
|--------|-------------|
| `insideairbnb_median_price_current` | median of `price` column (**LOCAL currency** — EUR/GBP/HUF; A-011) |
| `insideairbnb_listing_count_current` | row count of active listings |
| `insideairbnb_entire_home_share_current` | fraction of "Entire home/apt" room type |
| `insideairbnb_private_room_share_current` | fraction of "Private room" |
| `insideairbnb_shared_room_share_current` | fraction of "Shared room" |

> [!warning] Currency correction (Phase 4E, A-011)
> The IA data dictionary defines `price` as "daily price in **local currency**;
> the $ sign is a technical artifact". The Gold column is
> `ia_median_price_current_local` + `ia_price_currency` — the earlier `_usd`
> label was wrong and has been corrected.

- **Source:** `https://insideairbnb.com/get-the-data/` — HTML fetched, CSV links discovered via regex, latest date taken per city.
- **Licence:** non-commercial, attribution required.
- **Merge key:** `city` slug from city_reference → Inside Airbnb URL path match.
- **Merge level:** CITY-LEVEL aggregate. NO row-level join — no listing_id exists. See [[docs/assumptions_and_limitations#A-008]].
- **Match confidence:** LOW (current market ≠ 2021 snapshot; use for directional context only).
- **Coverage:** **10/10 cities since 2026-06** — Inside Airbnb added Budapest
  (scrape 2026-06-28; earlier phases had it NULL, A-008). Paris `price` is empty
  upstream → price NULL for Paris only (A-013). Cities NULL if download fails.
- **Cache:** `data/external/insideairbnb/{city}_listings.csv.gz`
- **Dashboard value:** MEDIUM — "2021 snapshot vs current market" framing, room-type mix validation.

---

### Phase 4G — location-context radius aggregates (row-level, coordinate merge)

**Status:** ✅ Implemented (Phase 4G). Source:
`src/airbnb_dwh/external/ia_location_context.py` (build step 8). Full
contract: [[docs/ia_location_context]].

Phase 4G upgrades Inside Airbnb from city-level-only to a second
**coordinate-level** source (the OSM merge pattern): for each of the 51,707
historical rows, the current IA listings around the row are aggregated into
15 `ia_context_*` columns (median rating, review count, superhost share,
entire-home share, median local price + currency + unitless city price
index, availability, minimum nights, amenity count, density,
nearest-distance, neighbour label, radius tier, coverage status). Inputs are
the same cached `{city}_listings.csv.gz` detailed exports — **zero
additional network** beyond the existing city-aggregate step.

- **Merge level:** coordinate radius **aggregate** — tiered 300 m → 500 m →
  1000 m (≥5 neighbors; the tier used is recorded per row, 4G-a2). Match
  confidence: aggregate-only by design — the A-008 identity prohibition is
  unchanged; this is context, never a listing match (A-022).
- Coverage 99.67% of rows (172 honestly NULL); Paris price/currency/index
  NULL (A-013 propagates); prices in LOCAL currency (A-011) with the
  unitless index as the dashboard-safe signal.

## 5. Natural Earth / GADM geometry (optional — Phase 5+)

- **Source:** naturalearthdata.com / gadm.org. Licence: public domain / free academic.
- **Use:** clean city/country polygons for choropleth map visuals in Power BI.
- **Status:** NOT implemented yet. Deferred to Phase 5 / Power BI map layers.
- **Merge level:** geometry join via `city_reference.csv` bounding boxes. Confidence: HIGH.

---

## 6. Airbnb current price sample — Phase 4B (isolated, instructor-required)

**Status:** ✅ Implemented (Phase 4B). Source: `src/airbnb_dwh/external/airbnb_current_sample/`
Full contract: [[docs/airbnb_current_price_sample]].

| Column | Notes |
|--------|-------|
| `current_price` / `currency` / `price_per_night` | displayed search price for a 2-guest, 2-night future stay |
| `room_type` | literal card-text mapping only, else "unknown" |
| `coverage_status` | ok / partial / blocked_or_unavailable — per city, always auditable |
| `source_url_hash` / `listing_title_hash` | sha256 only — raw URLs/titles never stored |

- **Merge level:** SEPARATE FACT. `FactCurrentMarketSample` (Phase 5) shares only `DimCity` — **no join path to FactListing**, no row-level match claimed (no listing_id exists).
- **Match confidence:** N/A for rows (deliberately unmatched); city-level directional signal only.
- **Cache/output:** `data/external/airbnb_current_sample/` — gitignored, incl. raw HTML snapshots.
- **Dependencies:** `requirements-selenium.txt` only — NOT in core `requirements.txt`, NOT imported by the pipeline.

> [!important] Compliance posture (supersedes the previous blanket exclusion)
> This registry previously excluded all airbnb.com scraping. Phase 4B is a
> tightly-constrained instructor-required exception: a small (≤50/city),
> single-pass, **headed, fully detectable** Selenium sample of public search
> results. No login, no captcha bypass, no anti-bot evasion of any kind.
> Any block/captcha/login wall stops collection for that city and is recorded
> as `coverage_status = "blocked_or_unavailable"` — a valid, documented outcome.
> Airbnb's ToS restricts automated access; this is documented as a known
> limitation in [[docs/airbnb_current_price_sample]] and A-014.

### Phase 4F — listing-feature re-parse (zero network)

**Status:** ✅ Implemented (Phase 4F). Source:
`src/airbnb_dwh/external/airbnb_current_sample/parse_card_features.py` +
`build_listing_features.py`. Full contract: [[docs/airbnb_current_listing_features]].

**No new collection.** Phase 4F re-parses the already-saved Phase 4D EUR
search snapshots (`raw_eur/`, 2026-07-04) with BeautifulSoup and extracts the
card-level features that were always in the HTML: rating, review count,
property type, location display label, bedrooms/beds/baths text, and
Superhost / Guest-favorite badge display. Zero network requests were made.

- **Merge level:** 1:1 to the EUR sample rows by `source_url_hash` (sha256 of
  the canonical rooms URL — recomputed, never stored raw). 2,752/2,752 rows
  matched (100%).
- **Coordinates:** only the page-1 deferred-state JSON exposes per-listing
  approximate coordinates → 180 listings (6.5%), labeled
  `airbnb_search_approximate_page1_only`; never used for listing identity (A-021).
- **Cache/output:** `airbnb_current_listing_features_eur.parquet` +
  `listing_feature_coverage_report.json` under
  `data/external/airbnb_current_sample_playwright/` — gitignored, additive;
  the price-sample parquets are untouched.
- **Not available from search cards** (and honestly absent, not imputed):
  amenities, availability, host details beyond the Superhost badge, addresses.

---

## 7. Wikidata — city context (Phase 4E)

**Status:** ✅ Implemented (Phase 4E). Source: `src/airbnb_dwh/external/wikidata_fetch.py`

| Column | Property | Notes |
|--------|----------|-------|
| `wiki_city_population` | P1082 | city-proper, latest point-in-time statement |
| `wiki_city_area_km2` | P2046 | km² |
| `wiki_population_density` | derived | population / area |
| `wiki_data_qid` | — | pinned QID from city_reference.csv (provenance) |
| `wiki_fetch_date` | — | ISO date of the fetch — values are "today", not 2021 |

- **Source:** Wikidata Query Service SPARQL API (`query.wikidata.org/sparql`),
  one query for all 10 cities, project User-Agent. Chosen over scraping
  Wikipedia HTML: structured, deterministic, and licence-clean.
- **Licence:** CC0 (public domain).
- **Merge key:** city → `wikidata_qid` in city_reference (amsterdam=Q727,
  athens=Q1524, barcelona=Q1492, berlin=Q64, budapest=Q1781, lisbon=Q597,
  london=Q84, paris=Q90, rome=Q220, vienna=Q1741). No name matching.
- **Merge level:** CITY-LEVEL. Match confidence: HIGH (QID-pinned).
- **Never fills** `eurostat_*` / `wb_*` / `insideairbnb_*` columns — new
  clearly-named `wiki_` columns only (A-016, A-018).
- **Cache:** `data/external/wikidata/city_context.json` (gitignored); cache-hit
  reruns make zero network calls; fetch failure → NULLs, never a pipeline error.
- **Dashboard value:** MEDIUM — city size/density context for price-per-city
  visuals; population density vs price narrative.

---

## Explicitly excluded

- **Large-scale / evasive airbnb.com scraping** — login-required data, captcha bypass, stealth drivers, proxy rotation, aggressive crawling: EXCLUDED from all phases. (The constrained Phase 4B sample above is the only permitted exception.)
- **Row-level matching of any current Airbnb data to the Kaggle listings** — no join key exists. EXCLUDED.
- **Paid APIs (AirROI etc.)** — not needed for a portfolio piece. EXCLUDED.

---

## NUTS-2 code mapping (city_reference.csv)

| City | Country | NUTS-2 | Eurostat status |
|------|---------|--------|-----------------|
| Amsterdam | NL | NL32 | ✅ |
| Athens | GR | EL30 | ✅ |
| Barcelona | ES | ES51 | ✅ |
| Berlin | DE | DE30 | ✅ |
| Budapest | HU | HU11 | ✅ |
| Lisbon | PT | PT17 (tourism) / PT1A (GDP — NUTS-2024, A-019) | ✅ |
| London | GB | UKI | ❌ NULL (post-Brexit) |
| Paris | FR | FR10 | ✅ |
| Rome | IT | ITI4 | ✅ |
| Vienna | AT | AT13 | ✅ |

---

## Attribution block (for README and docs)

OpenStreetMap contributors (ODbL) · Eurostat (open reuse with attribution) · World Bank Open Data (CC-BY 4.0) · Inside Airbnb (non-commercial, attribution required) · Wikidata (CC0) · Base dataset: Gyódi & Nawaro (2021) via Kaggle (CC-BY 4.0).
