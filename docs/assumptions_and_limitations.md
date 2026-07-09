---
title: Assumptions and Limitations
tags:
  - documentation
  - data-quality
---

# Assumptions & Limitations

Every assumption or limitation discovered during the project is logged here in the phase where it was first identified.
This document is append-maintained — new entries are added alongside the code change that introduced or uncovered them.

> [!warning] Read before interpreting dashboard numbers
> Many of the limitations below directly affect how numbers in the Power BI dashboard should be read.
> Each dashboard tooltip page links back here.

---

## Phase 0 — Repo Setup

### A-001 · realSum is a 2-guests/2-nights EUR total

`realSum` is the total price paid by 2 guests for a 2-night stay, denominated in EUR.
It is **not** a nightly rate and **not** a per-person price.

All four price definitions are enforced throughout the codebase:

| column | formula | meaning |
|---|---|---|
| `realSum` | (original) | EUR total, 2 guests, 2 nights |
| `price_per_night_eur` | `realSum / 2` | per night (still for 2 guests) |
| `price_per_guest` | `realSum / person_capacity` | per guest for the full stay |
| `price_per_guest_per_night` | `realSum / (2 × person_capacity)` | per guest per night |

**Impact:** any average price reported on the dashboard uses one of these four definitions. The definition is stated in every tooltip page.

---

### A-002 · city and day_type exist only in filenames

The raw dataset contains no `city` column and no `day_type` column.
Both are derived exclusively from the CSV filename during Bronze ingestion:
`{city}_{weekdays|weekends}.csv` → `city` = first part, `day_type` = `weekday` / `weekend`.

**Impact:** if a file is renamed, city and day_type derivation silently breaks. The Bronze quality gate validates both values.

---

### A-003 · Static 2021 snapshot — no temporal analysis possible

The dataset is a one-time cross-sectional snapshot from 2021. There are no dates, no listing IDs, and no booking timestamps.

**Impact:**
- No time-series analysis is possible within this dataset.
- The only "time" dimension is weekday vs weekend (from filenames).
- The Gold schema uses `DimDatasetSnapshot` (snapshot_year=2021) instead of a Date dimension.
- External enrichment includes `external_data_year` per source (Eurostat 2021 vintage, World Bank 2021, OSM "today").

---

## Phase 1 — Data Understanding & Profiling

### A-004 · Eurostat NUTS enrichment unavailable for London / UK

**Finding (2026-07-03):** Eurostat REST API probed for UK/UKI across:
- `tour_occ_nin2` (tourism nights, NUTS-2): structure present, 0 observations for 2019–2025.
- `nama_10r_2gdp` (GDP by NUTS-2): 0 observations for UK.
- `tgs00004` (population NUTS-2): HTTP 404.

**Reason:** UK stopped reporting to Eurostat after Brexit. Observation data ends around 2018.
The geographic codes (UKI etc.) still exist in the metadata but all value cells are empty for recent years.

**Fallback strategy for London:**
- Eurostat NUTS enrichment column set → **NULL** for London in `DimCity`.
- World Bank country-level indicators for GBR (GDP per capita, CPI, tourism arrivals) are used instead.
- The dashboard notes this limitation on the City Performance and Location Intelligence pages.
- NUTS code `UKI` kept in `city_reference.csv` for structural completeness but documented as coverage-unavailable.

> [!note] All other 9 cities have Eurostat NUTS coverage confirmed to 2021+.

---

### A-005 · OSM POI data is "today", listings are 2021

OpenStreetMap POIs (restaurants, transit stops, attractions, etc.) are fetched at pipeline run time, not from a 2021 snapshot.
A restaurant that opened in 2022 or closed in 2020 will appear in today's OSM data but not reflect the 2021 listing's environment.

**Phase 4 fetch date:** 2026-07-03.

**Mitigation:** documented on every dashboard page that uses OSM features; OSM fetch date stored in `DimDatasetSnapshot.osm_fetch_date`.

---

### A-006 · price_outlier thresholds are heuristic

Outlier flags use two heuristics:
- **Global flag**: `realSum > 99th percentile` (€1,161 from the 2021 data).
- **City flag**: `realSum > Q3 + 3×IQR` per city.

Both thresholds are configurable in `config.yaml` (`silver.outliers`).
There is no "true" ground truth for what constitutes an outlier in short-term rental pricing.

**Impact:** 771 rows (1.5%) are flagged globally. These are flagged, never removed. Dashboard visuals offer a filter toggle.

---

### A-007 · Global correlations are weak; city-level patterns are stronger

No numeric feature has a global Pearson |r| > 0.4 with realSum.
Per-city analysis shows stronger patterns (e.g. `dist` r≈−0.24 in London, compared to r≈−0.05 globally).

**Impact:** OSM POI enrichment and city-level Eurostat/World Bank indicators are **necessary** to build a meaningful price-driver model — the internal features alone are not sufficient.

---

### A-008 · Inside Airbnb data is aggregate validation only — no row-level join

Inside Airbnb provides city/neighbourhood aggregate summaries for the project cities.
Because the base dataset has no `listing_id`, Inside Airbnb data **cannot** be joined row-by-row.
It is used only for directional sanity checks (e.g. "does the price rank order from 2021 still hold today?").

**Coverage update (Phase 4E, 2026-07-05):** Inside Airbnb **added Budapest** (scrape
2026-06-28, 11,454 listings), so all 10 cities are now covered — earlier phases had
Budapest NULL. The only remaining IA gap is the Paris price field (A-013). The
aggregate-only / no-row-join rule is unchanged.

---

### A-009 · Selenium module is an isolated academic exercise

The instructor-required Selenium module is `src/airbnb_dwh/external/airbnb_current_sample/`
(Phase 4B — superseded the originally planned generic `selenium_demo/` target).
- It is NOT imported by the production pipeline.
- Its output is NOT row-joined to the listings.
- It does NOT bypass login, captcha, or rate limiting, and uses no anti-bot evasion.
- Scope, sampling design, and compliance policy: see A-014 and [[docs/airbnb_current_price_sample]].

---

## Phase 4 — External Enrichment

### A-010 · Overpass API requires a meaningful User-Agent header

The public Overpass API (`overpass-api.de`) blocks Python's default `python-requests/x.y.z` User-Agent with HTTP 406 Not Acceptable. This is a server-side policy to deter automated scraping without identification.

**Fix:** all Overpass requests send `User-Agent: airbnb-europe-dwh-portfolio/1.0 (educational data project)`. This is documented in the code and in [[docs/external_data_registry#1-openstreetmap--overpass-api]].

---

### A-011 · Inside Airbnb prices are in LOCAL currency (corrected in Phase 4E)

> [!warning] Correction (2026-07-05) — the original USD assumption was wrong
> This entry originally claimed IA prices were USD. The Inside Airbnb data
> dictionary defines `price` as **"daily price in local currency. NOTE: the $
> sign is a technical artifact of the export, please ignore it."** The mislabel
> was caught by cross-checking against our own Phase 4D EUR scrape (IA Athens 78
> vs €74 observed, Berlin 104 vs €102, Vienna 93 vs €94 — clearly EUR, not USD)
> and confirmed by Budapest's median of 32,234 (HUF ≈ €78).

Inside Airbnb's `price` column is the **current** daily price in the **listing's
local currency**: EUR for the 7 eurozone cities, GBP for London, HUF for Budapest.
The Gold column was renamed `ia_median_price_current_usd` →
`ia_median_price_current_local`, with a new companion `ia_price_currency`
(EUR/GBP/HUF; NULL for Paris, whose price is NULL — A-013). The Silver column
name (`insideairbnb_median_price_current`) was always currency-neutral and is
unchanged. Stored values were never converted — only the label was wrong.

**Implication:** any dashboard panel showing the IA price must read
`ia_price_currency` alongside it; it is still current (not 2021) and still not
comparable to `real_sum` without currency and date adjustment.

---

### A-012 · World Bank tourism arrivals uses 2019 data (pre-pandemic baseline)

`ST.INT.ARVL` (international tourism arrivals) has no reported values for 2021 or later for European countries in the World Bank dataset. The pipeline fetches 2019 data instead, labelled as `wb_tourism_arrivals_2019`.

**Why 2019:** 2020 arrivals are severely COVID-distorted (e.g. France dropped from 218M to 117M). 2019 is the last representative year of normal tourism volume and is widely used as the "pre-pandemic baseline" in tourism research.

**Implication:** `wb_tourism_arrivals_2019` measures pre-pandemic tourism pressure, not 2021. Country-level only; same value applies to all cities in that country.

---

### A-013 · Inside Airbnb Paris has no parseable price data

The Paris listings CSV from Inside Airbnb has a `price` column where all values are null/missing. `insideairbnb_median_price_current` is therefore `NULL` for all Paris rows (6,688 rows in the Kaggle 2021 dataset). All other Inside Airbnb columns for Paris are correctly populated.

**Cause:** Inside Airbnb's Paris export omits price data in some scrape formats. This is an upstream data quality issue.

**Re-verified (Phase 4E, 2026-07-05):** the latest Paris export (2026-06-16) still
has price 0/81,853 non-null, and no older snapshot is offered on the data page —
a genuine honest gap that cannot be filled from this source. For display,
`gold.vw_city_context` falls back to our own Phase 4D EUR sample median for
Paris, clearly labeled with its source and currency (see A-016); the `ia_*`
column itself stays NULL.

---

## Phase 4B — Airbnb Current Price Sample

### A-014 · Current Airbnb sample is a separate, unmatched market signal

Phase 4B (`src/airbnb_dwh/external/airbnb_current_sample/`) collects a small sample of currently displayed Airbnb search prices per city (2 guests, 2 nights, one future Mon→Wed window, ≤50 results/city).

**Not the Kaggle pricing basis:** `real_sum` is a 2021 EUR booked-stay total; the sample is a displayed search price in whatever currency Airbnb serves, for one future date, with first-page ranking bias. Same guests/nights ≠ same basis. Only city-level rank-order and rough-magnitude comparisons are defensible.

**No row-level match:** the Kaggle data has no listing_id/listing_url, so no match to current listings is possible or claimed. In Gold, `FactCurrentMarketSample` shares only `DimCity` with `FactListing` — there is no join path between the two fact tables. Historical `real_sum` is never changed.

**Access limitation:** Airbnb's ToS restricts automated access. The collector is headed, single-pass, and uses zero evasion; any captcha/login wall/block stops that city and is recorded as `coverage_status = "blocked_or_unavailable"`. An all-cities-blocked run is a valid, documented outcome.

**Dashboard rule:** every visual using this sample carries the disclaimer — *"Current Airbnb price sample is not matched to historical Kaggle listings. It is used only as a directional current market signal."* See [[docs/airbnb_current_price_sample]].

---

## Phase 5 — Gold Warehouse

### A-015 · Historical EUR and current EGP are not directly comparable

The Gold model holds two fact tables. `FactListing` prices are **EUR** (Kaggle 2021). `FactCurrentMarketSample` prices are **EGP** — Airbnb served its display currency based on the collection machine's locale during the Phase 4C run.

**No naive percentage difference.** `gold.vw_historical_vs_current_city_price` keeps the two currencies in separately named, unit-suffixed columns (`kaggle_mean_price_per_night_eur`, `current_mean_price_per_night_egp`) and exposes **no delta or ratio**. A true comparison requires a documented FX conversion (the optional, not-yet-implemented `gold.DimFxRate`). Until then the comparison is **directional only** — cross-city rank order and rough magnitude, never a percentage.

**Natural site ceiling.** The Phase 4C full run stopped at **page 15 per city** because Airbnb removed the "Next" control after page 15 — a natural visible-result limit, honoured without any workaround. Practical yield was ~255–285 rows/city (2,685 total), not the 5,000 ceiling.

**Canonical vs fallback.** The **Playwright full sample (2,685 rows)** is the primary current sample loaded to Gold. **Selenium v2 (1,176 rows)** is retained as a documented fallback/cross-check and is **not** loaded to Gold.

**Surrogate keys.** Gold surrogate keys are deterministic INT values assigned by the Python loader (sorted natural key → 1..N), a deliberate refinement of the original IDENTITY plan that guarantees reproducible rebuilds. See [[docs/data_dictionary]] and [[docs/sql_runbook]].

---

### A-016 · DimCity source-specific NULLs are kept honest (no cross-source fill)

DimCity carries one column per external source. Where a source lacks a city, that column stays **NULL** and is never back-filled from a different source or unit.

**After the Phase 4E refresh (2026-07-05)** — which fixed Lisbon's GDP from the
*same* Eurostat dataset (NUTS-2024 code, A-019) and filled Budapest from Inside
Airbnb's *own* new coverage (A-008) — the honest gaps that remain are:

| Column(s) | NULL cities | Reason |
|---|---|---|
| `eurostat_tourism_nights_2021` | London | Eurostat/UK post-Brexit gap (A-004) |
| `eurostat_gdp_per_capita_2021` | London | A-004 (Lisbon fixed via PT1A — A-019) |
| `ia_median_price_current_local`, `ia_price_currency` | Paris | Paris price field empty upstream (A-013) |

These cannot be filled from their own sources — the sources themselves lack the
data — and are therefore preserved as documented NULLs.

**Hard rule:** a source-specific column is never overwritten with another source's value — no Airbnb Playwright price in `ia_median_price_current_local`, no World Bank USD in `eurostat_*`. **No statistical imputation** is applied either (no mean/median/regression fill). The goal is not to hide NULLs but to avoid wrong or misleading imputation; the honest gap is preserved and explained. The only "filling" that exists is the transparent, source-and-currency-labelled COALESCE in `gold.vw_city_context` — a display convenience, never written back to DimCity.

**Display fallback.** For dashboards that need a gap-free field, `gold.vw_city_context` exposes labelled *display* columns: GDP prefers Eurostat regional (EUR/inhabitant) then World Bank country (USD), always with `_source` and `_currency`. The current price signal prefers the Inside Airbnb median (local currency, read `ia_price_currency`) and, where IA has no price (Paris), falls back to **our own Phase 4D Airbnb EUR sample median** — labelled `airbnb_playwright_eur_2026-07-04`, currency EUR (approved 2026-07-05). There is **no EGP fallback** anywhere — the all-city EGP signal lives in `gold.vw_historical_vs_current_city_price`. The view is additive and read-only; it changes no DimCity value.

**page_number note.** `FactCurrentMarketSample.page_number` is optional lineage/audit metadata and may be NULL — row-level page provenance is not required for the analytical model, so it is not reconstructed.

---

### A-017 · EUR current sample is currency-consistent but still time-gapped

Airbnb lets a visitor set the display currency to EUR. Phase 4D re-collected the current sample with `currency=EUR` (Playwright full, ~2,752 rows), giving prices in **EUR** — the same currency as the Kaggle historical prices. This is loaded to Gold as the **additive, separate** fact `gold.FactCurrentMarketSampleEur` (`snapshot_sk=2`). The EGP sample (`FactCurrentMarketSample`, 2,685, `snapshot_sk=1`) is **kept unchanged as an audit/cross-check** and is not deleted.

**EUR fixes only the currency problem.** `gold.vw_historical_vs_current_city_price_eur` compares `kaggle_mean_price_per_night_eur` with `current_mean_price_per_night_eur` — both EUR, so no FX assumption is needed. But it remains **city-level and directional**: it is still 2021 (Kaggle) vs current (scrape), different listings, **not inflation-adjusted**, and **there is no listing-level match** (Kaggle has no listing_id/url). The comparison view therefore exposes **no % delta/ratio column**; a real percentage would require inflation/market adjustment and same-listing matching, neither of which exists.

**Canonical vs audit.** The **EUR sample is canonical** for the Power BI comparison (currency-consistent); the **EGP sample is retained for audit**. Both are additive; historical `real_sum` and `FactListing` (51,707) are unchanged. Cross-check: the EUR medians match the EGP medians under a plausible EGP/EUR rate (e.g. Amsterdam €142 ≈ 8,064 EGP), confirming the same market natively displayed.

---

## Phase 4E — Enrichment refresh + Wikidata context

### A-018 · Wikidata city context is "today", city-proper, and QID-pinned

Phase 4E adds five `wiki_*` columns to DimCity from the **Wikidata Query Service**
(SPARQL API, CC0 licence): `wiki_city_population`, `wiki_city_area_km2`,
`wiki_population_density` (derived = population / area), `wiki_data_qid`,
`wiki_fetch_date`. This is a **new, clearly-named source** — it never fills
`eurostat_*`, `wb_*`, or `ia_*` columns (A-016).

**Basis and limits:**
- Values are **current Wikidata statements**, not 2021 — the fetch date is stored
  per row and in `DimDatasetSnapshot.wikidata_fetch_date`.
- Population/area are **city-proper** (municipality), not metro area — e.g.
  Amsterdam ~921k, Paris ~2.1M. Do not mix with NUTS-2 regional indicators.
- Each city is pinned to its Wikidata QID in `city_reference.csv` (amsterdam=Q727
  … vienna=Q1741) — no name matching, so no wrong-city risk.
- Multi-valued properties are resolved deterministically: latest point-in-time
  statement first (query `ORDER BY`), first value per city wins.
- Collected via the public API with the project User-Agent, cached to
  `data/external/wikidata/city_context.json` (gitignored); cache-hit reruns make
  zero network calls; a failed fetch yields NULLs, never a pipeline failure.

---

### A-019 · NUTS-2024 discontinued PT17 — Lisbon GDP now via PT1A (Grande Lisboa)

Portugal's NUTS-2024 revision (Regulation 2023/674, applicable from 2024-01-01)
split the former **PT17 Área Metropolitana de Lisboa** into **PT1A Grande Lisboa**
and **PT1B Península de Setúbal**. Verified against the live Eurostat API
(2026-07-05):

- `nama_10r_2gdp` (GDP/inhabitant): **PT17 empty; PT1A = €31,600 for 2021.** The
  original Phase 4 fetch queried PT17 and honestly recorded NULL — a **stale
  region code**, not a source gap. Phase 4E queries PT1A via the new
  `eurostat_gdp_geo_code` column in `city_reference.csv`.
- `tour_occ_nin2` (tourism nights): the 2021 back-series is still served under
  **PT17** (8,770,496 nights) and PT1A is empty — so tourism keeps
  `nuts_region_code = PT17`.

**Boundary nuance (documented, not hidden):** Lisbon's GDP figure now refers to
**Grande Lisboa** (narrower, city-side of the Tejo) while its tourism figure
refers to the former **AML** (wider). Both are honest Eurostat values for the
region named by their geo code; they are city-context indicators, not
interchangeable region aggregates. All other cities use one code for both
datasets. London (UKI) remains NULL for both — the UK reports nothing to
Eurostat post-Brexit (A-004); no ONS substitute is loaded (decision 2026-07-05).

---

## Phase 6 — Power BI Dashboard

### A-020 · Historical-vs-current % deltas exist only as labeled DAX measures — never in SQL

The Gold comparison views (`vw_historical_vs_current_city_price`,
`vw_historical_vs_current_city_price_eur`) expose **no delta or ratio column**
(A-015/A-017): a bare percentage in SQL invites uncaveated reuse by any future
consumer.

The Power BI report *does* show `Current vs Hist Median Diff €` and
`Current vs Hist Median Diff %`, because a report controls its own display
context. The measures are legal only under all of these conditions:

- They compare the **EUR** current sample (canonical, `snapshot_sk=2`) with the
  Kaggle 2021 EUR medians — same currency, no FX assumption.
- They appear **only** on the Comparison page and the City Detail drill-through,
  always beside the fixed caveat banner (*city-level directional; 2021 vs
  current; different listings; not inflation-adjusted; no same-listing
  matching*), and the same caveat is embedded in each measure's description.
- They are **medians**, not means, and are never presented as a like-for-like
  price change or market growth figure.

The EGP sample takes no part in any comparison; it is not loaded into the
Power BI model at all (see [[docs/data_dictionary]] and `powerbi/README.md`).

**Impact:** SQL remains the conservative contract (no deltas anywhere);
percentage language exists only where its caveat is physically attached.

---

## Phase 4F — Current listing feature enrichment (zero-network re-parse)

### A-021 · Card features attach to the current EUR sample only; coordinates are approximate and never prove listing identity

Phase 4F re-parsed the **already-saved** Phase 4D EUR search snapshots
(150 HTML files, 2026-07-04) and extracted card-level features — rating,
review count, property type, location display label, bedrooms/beds/baths
text, Superhost / Guest-favorite badge display — joined 1:1 to the canonical
EUR sample via the recomputed `source_url_hash` (2,752/2,752 matched, 100%).
**Zero new Airbnb requests were made.** See [[docs/airbnb_current_listing_features]].

**Scope limits (each one deliberate):**

- **Current-sample only.** No feature is ever attached to the 51,707
  historical Kaggle rows — Kaggle has no listing id/url, so no row-level
  match exists or is claimed (A-014/A-017 unchanged). The historical-vs-
  current comparison remains city-level directional.
- **Coordinates ≠ identity.** Per-listing coordinates exist only in the
  page-1 deferred-state JSON (180 rows, 6.5%), are **approximate by design**
  (Airbnb shows an area, not an address, pre-booking), and are labeled
  `airbnb_search_approximate_page1_only`. Coordinate proximity to a
  historical lat/lng can never prove same-listing identity: coords are
  obfuscated, multiple listings share buildings, and 2021 listings churned
  by 2026. They are location-based context at most — never a match key.
- **Display truth, not API truth.** Badge booleans mean "badge displayed on
  the search card at scrape time"; `current_property_type` is Airbnb's card
  taxonomy and is **never backfilled** into `DimRoomType`.
- **Honest gaps stay NULL.** ~8.5% of rows show no rating ("New" listings),
  ~29% no bedroom count. No statistical imputation of rating, reviews,
  property type, beds, or anything else.
- **Not collectable from search cards** (and therefore absent, not faked):
  amenities, availability, host details beyond the Superhost badge,
  addresses. A detail-page pilot was evaluated and deferred (higher request
  count and block risk; see [[docs/gate_reviews/gate_4f_review]]).
- **Nothing upstream changed:** `real_sum`, `FactListing` (51,707), the EUR
  and EGP sample parquets, and all Gold tables are untouched; outputs are
  two new gitignored files only.

---

## Phase 4G — Historical location-context enrichment

### A-022 · `ia_context_*` columns are current-market radius aggregates around a 2021 location — never listing attributes, never a match

Phase 4G adds 15 `ia_context_*` columns to all 51,707 historical rows by
aggregating the **current** Inside Airbnb listings around each row's
coordinates (BallTree haversine). The 4G-a2 quality refinement (2026-07-06)
renamed the original `ia_loc_*` set, added a **tiered radius** — primary
**300 m**, sparse rows widen to **500 m** then **1000 m**, the tier recorded
per row (`ia_context_radius_m`, `ia_context_coverage_status`) — and added a
row-consistent `ia_context_price_currency` plus a **unitless**
`ia_context_price_index_city_current` (radius median ÷ citywide median, same
currency). Tier widening is explicit window enlargement with full per-row
disclosure — **not imputation**. Coverage: **99.67%** (50,504 rows at 300 m ·
606 at 500 m · 425 at 1000 m); 172 rows stay honestly NULL
(`insufficient_neighbors`). See [[docs/ia_location_context]].

**What they mean — and what they must never be read as:**

- **Temporal:** values describe the **2026 market around the 2021 listing's
  location** — the same "today" stance as the OSM POIs (A-005). They are not
  2021 attributes and are never presented as properties of the historical
  listing itself.
- **No listing identity:** Kaggle rows have no listing id/url; both Kaggle's
  and Inside Airbnb's public coordinates are Airbnb-anonymized (~150 m).
  `ia_context_nearest_listing_m` (median 12–39 m per city) reflects listing
  density plus coordinate noise — it is a transparency metric, **never**
  evidence that the same listing was located. No nearest-listing attribute
  copy exists anywhere; the column is hidden in the Power BI report surface.
- **Local currency:** `ia_context_median_price_local_current` follows A-011
  (EUR ×7 / GBP london / HUF budapest — Budapest medians ≈ 33k are correct
  HUF) and is paired with `ia_context_price_currency` (present iff the price
  is present); **Paris is NULL** because the upstream export has no prices
  (A-013) — propagated, not filled. Because it mixes currencies across
  cities it is hidden from Power BI visuals; the **unitless** price index is
  the visual-safe signal (no FX conversion exists or is implied — A-015).
- **Scale guard:** review scores are validated as 0–5 at build time; a
  0–100-scaled upstream export would NULL that city's score column, never
  be rescaled or mixed.
- **Honest gaps:** 172 rows (0.33%) short of 5 neighbors even at 1000 m keep
  NULL aggregates; unrated/unpriced neighbor pockets stay NULL; no
  imputation anywhere.
- **Relationship to A-008:** the "no row-level join" rule for Inside Airbnb
  targeted *identity* joins, which remain impossible and unclaimed. Phase 4G
  is **coordinate-level spatial aggregation** — the same merge level as OSM
  — and does not alter A-008's identity prohibition. The historical-vs-
  current price comparison remains city-level directional (A-014/A-017).
- **Invariants:** row count 51,707 and `real_sum` 34.78/18,545.45 are
  re-validated on every enrichment build; Silver master is never modified.

---
