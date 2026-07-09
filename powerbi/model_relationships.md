---
title: Power BI Semantic Model — Tables, Relationships, Hiding Rules
tags:
  - phase-6
  - power-bi
  - semantic-model
date: 2026-07-05
---

# Semantic Model — `AirbnbEuropeDWH.pbix`

Import-mode star schema over the Gold warehouse. Companion files:
[[powerbi/dax_measures|dax_measures]] (all measures),
[[powerbi/dashboard_spec|dashboard_spec]] (pages),
[[powerbi/manual_build_steps|manual_build_steps]] (click-path).
Schema source of truth: [[docs/erd/schema.dbml]] and [[docs/data_dictionary]].

## Connection

| Setting | Value |
|---|---|
| Connector | SQL Server database |
| Server | `localhost\SQLEXPRESS` |
| Database | `AirbnbEuropeDWH` |
| Connectivity mode | **Import** |
| Authentication | Windows (current credentials) |

> [!info] Why Import, not DirectQuery
> Total model data is under 60k rows; Import keeps MEDIAN/percentile DAX
> unrestricted, and the saved PBIX opens for portfolio reviewers without a live
> SQL Server.

## Objects to load (14)

| # | Object | Rows | Role |
|---|---|---|---|
| 1 | `gold.FactListing` | 51,707 | historical fact — Kaggle 2021, EUR |
| 2 | `gold.FactCurrentMarketSampleEur` | 2,752 | **canonical** current fact — Playwright EUR, `snapshot_sk=2` |
| 3 | `gold.DimCity` | 10 | conformed dim (both facts) |
| 4 | `gold.DimRoomType` | 4 | conformed dim (both facts) |
| 5 | `gold.DimHostProfile` | 8 | historical only |
| 6 | `gold.DimDayType` | 2 | historical only (weekday/weekend) |
| 7 | `gold.DimLocationBand` | 24 | historical only |
| 8 | `gold.DimDatasetSnapshot` | 1 | historical provenance (cards) |
| 9 | `gold.DimCurrentSampleSnapshot` | 2 | current-sample provenance (cards) |
| 10 | `gold.vw_city_context` | 10 | labeled GDP + price-signal display fields (Page 4) |
| 11 | `gold.vw_historical_vs_current_city_price_eur` | 10 | canonical EUR-vs-EUR comparison reference (Page 5) |
| 12 | `gold.vw_row_count_audit` | 4 | Silver↔Gold reconciliation (Page 6, disconnected) |
| 13 | `gold.ListingLocationContext` | 51,707 | **Phase 4G** — current IA location context, 1:1 extension of FactListing (A-022) |
| 14 | `gold.vw_context_coverage_audit` | ≤40 | city × coverage-status ground truth (Page 6, disconnected) |

Plus one model-only table: **`_Measures`** (empty Enter-Data table that holds
every measure; its single placeholder column is hidden).

## Objects NOT to load

| Object | Why excluded |
|---|---|
| `gold.FactCurrentMarketSample` (EGP, 2,685) | **audit-only** — never the comparison source ([[docs/assumptions_and_limitations#A-017|A-017]]); excluded so EGP cannot leak into any visual |
| `gold.vw_current_market_sample` (EGP) | audit-only EGP view |
| `gold.vw_historical_vs_current_city_price` (EUR-vs-EGP) | audit-only; superseded by the EUR view |
| `gold.vw_current_market_sample_eur` | redundant — the EUR fact + dims already carry every field; loading both would duplicate 2,752 rows |
| `gold.vw_listing_location_context` | redundant — duplicates FactListing prices for 51,707 rows; the 1:1 relationship already provides them |
| `gold.vw_fact_listing_full` | redundant denormalised flat of the star |
| `gold.vw_city_summary` | reproduced exactly by DAX measures over FactListing; loading it invites double-aggregation |
| all `silver.*` staging tables | not part of the analytical model |

> [!note] Documented deviation from the "views-only" rule
> The project convention says Power BI connects to `gold.vw_*` views. No
> per-dimension pass-through views exist and a keyed star is required for
> relationships, so base dims + facts are imported directly (approved in the
> Phase 6 plan). Optional follow-up: `sql/views/44_powerbi_passthrough_views.sql`.

## Relationships (12 — all single filter direction, no bidirectional)

| From (1 side) | To (many side) | Key column(s) | Cardinality | Filter direction |
|---|---|---|---|---|
| DimCity | FactListing | `city_sk` | 1 : * | single (dim → fact) |
| DimRoomType | FactListing | `room_type_sk` | 1 : * | single |
| DimHostProfile | FactListing | `host_profile_sk` | 1 : * | single |
| DimDayType | FactListing | `day_type_sk` | 1 : * | single |
| DimLocationBand | FactListing | `location_band_sk` | 1 : * | single |
| DimDatasetSnapshot | FactListing | `snapshot_sk` | 1 : * | single |
| DimCity | FactCurrentMarketSampleEur | `city_sk` | 1 : * | single |
| DimRoomType | FactCurrentMarketSampleEur | `room_type_sk` | 1 : * | single |
| DimCurrentSampleSnapshot | FactCurrentMarketSampleEur | `current_sample_snapshot_sk` | 1 : * | single |
| DimCity | vw_city_context | `city` | 1 : 1 in data — set **One to one**, cross-filter **Single** (DimCity filters the view) | single |
| DimCity | vw_historical_vs_current_city_price_eur | `city` | same as above | single |
| FactListing | ListingLocationContext | `listing_sk` | **One to one**, cross-filter **Single** (FactListing filters context) — dim slicers flow DimCity → FactListing → context | single |

Disconnected (no relationships): `vw_row_count_audit`, `vw_context_coverage_audit`, `_Measures`.

> [!warning] Four hard modelling rules
> 1. **No path between the two facts.** They meet only through conformed
>    `DimCity` / `DimRoomType`. Filtering a city slicer cross-filters both facts
>    — that shared-dimension mechanism *is* the honest city-level comparison.
>    Never create a relationship between `FactListing` and
>    `FactCurrentMarketSampleEur`, and never claim row-level matching (A-014/A-017).
> 2. **No bidirectional filters anywhere.** Every relationship stays Single.
> 3. **Turn off relationship autodetect before loading** (File → Options →
>    Current file → Data Load) so Power BI cannot invent joins on column names.
> 4. **The 1:1 to `ListingLocationContext` is a KEY relationship** — same
>    historical row, extended with current-market context around its
>    coordinates. It is never a claim about any current listing (A-022), and
>    the context table has no path to the current-sample facts.

## Hiding rules

Hide (right-click → *Hide in report view*):

- **Every `*_sk` column** on every table (both key sides).
- Lineage/hash columns: `FactListing[source_file]`, `FactListing[source_row_id]`;
  `FactCurrentMarketSampleEur[source_url_hash]`, `[listing_title_hash]`.
- Whole tables: `DimDatasetSnapshot`, `DimCurrentSampleSnapshot` (used only by
  provenance cards — hidden fields remain usable by the report author),
  `vw_row_count_audit` and `vw_context_coverage_audit` (audit page only), and
  the `_Measures` placeholder column.
- **ListingLocationContext hidden columns (Phase 4G):** `listing_sk` (key);
  `ia_context_nearest_listing_m` (transparency metric — small values invite
  same-listing misreading); `ia_context_median_price_local_current` +
  `ia_context_price_currency` (mixed EUR/GBP/HUF — audit-only, never on a
  shared axis, never formatted as €); `ia_context_radius_m` (tooltip/audit
  only — the tier story is carried by `ia_context_coverage_status`);
  `ia_context_median_min_nights_current` (City Detail only). The other 10
  context columns stay visible; all numerics set to **Don't summarize**.
- Set **Summarization = Don't summarize** on every numeric fact column
  (`real_sum`, `price_per_night_eur`, `price_per_guest`,
  `price_per_guest_per_night`, `current_price`, `price_per_night`, ratings,
  distances, POI counts) so only the explicit measures in
  [[powerbi/dax_measures|dax_measures]] aggregate.

## Model diagram

```mermaid
graph LR
    subgraph Historical star — Kaggle 2021 EUR
        DHP[DimHostProfile] --> FL[FactListing<br/>51,707]
        DDT[DimDayType] --> FL
        DLB[DimLocationBand] --> FL
        DDS[DimDatasetSnapshot] --> FL
    end
    subgraph Conformed dims
        DC[DimCity 10] --> FL
        DRT[DimRoomType 4] --> FL
        DC --> FE[FactCurrentMarketSampleEur<br/>2,752 — canonical EUR]
        DRT --> FE
    end
    subgraph Current sample — Playwright EUR 2026-07-04
        DCS[DimCurrentSampleSnapshot] --> FE
    end
    DC --> VCC[vw_city_context 10]
    DC --> VHC[vw_historical_vs_current_city_price_eur 10]
    FL --> LLC[ListingLocationContext<br/>51,707 — 1:1 key extension, A-022]
    VRA[vw_row_count_audit 4 — disconnected]
    VCA[vw_context_coverage_audit ≤40 — disconnected]
    MEAS[_Measures — disconnected]
```

All arrows point in the filter direction (dim → fact/view; FactListing →
context). `FactListing` and `FactCurrentMarketSampleEur` have **no direct
edge** — by design — and `ListingLocationContext` connects only to
`FactListing`, never to the current-sample facts.
