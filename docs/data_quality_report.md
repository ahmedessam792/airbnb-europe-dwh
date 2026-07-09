---
title: Silver Data Quality Report
tags:
  - documentation
  - data-quality
  - phase-3
generated_at: "2026-07-02 23:14 UTC"
---

# Silver Data Quality Report

> [!note] Auto-generated
> This report is regenerated every time `python -m airbnb_dwh.silver.build` runs.
> Do not edit manually — changes will be overwritten.

Generated: **2026-07-02 23:14 UTC**

## 1. Row Count Reconciliation

| Layer | Expected | Actual | Status |
|-------|----------|--------|--------|
| Bronze | 51,707 | 51,707 | PASS |
| Silver | 51,707 | 51,707 | PASS |

> [!success]
> Row count invariant preserved — no rows were removed or added.

## 2. Column Inventory

| Group | Expected | Present | Missing |
|-------|----------|---------|---------|
| Original (renamed) | 19 | 19 | none |
| Bronze lineage | 6 | 6 | none |
| Derived — price | 3 | 3 | none |
| Derived — outlier flags | 2 | 2 | none |
| Derived — bands | 3 | 3 | none |

**Total columns: 33 / 33 expected — PASS**

> [!note] Dropped from Bronze
> `Unnamed: 0` was dropped in Silver because its values are fully preserved
> as `source_row_id` (a Bronze lineage column). Traceability back to the
> original per-file CSV row index is intact via `source_file` + `source_row_id`.

## 3. Null Count Per Column

> [!success]
> Zero nulls in all 33 columns.

## 4. Dtype Summary

| Column | Silver dtype |
|--------|-------------|
| `real_sum` | `float64` |
| `room_type` | `str` |
| `room_shared` | `bool` |
| `room_private` | `bool` |
| `person_capacity` | `Int64` |
| `host_is_superhost` | `bool` |
| `multi` | `bool` |
| `biz` | `bool` |
| `cleanliness_rating` | `float64` |
| `guest_satisfaction_overall` | `float64` |
| `bedrooms` | `int64` |
| `dist_km` | `float64` |
| `metro_dist_km` | `float64` |
| `attr_index` | `float64` |
| `attr_index_norm` | `float64` |
| `rest_index` | `float64` |
| `rest_index_norm` | `float64` |
| `lng` | `float64` |
| `lat` | `float64` |
| `source_file` | `str` |
| `source_row_id` | `int64` |
| `city` | `str` |
| `day_type` | `str` |
| `snapshot_year` | `int64` |
| `ingestion_timestamp_utc` | `datetime64[us, UTC]` |
| `price_per_night_eur` | `float64` |
| `price_per_guest` | `float64` |
| `price_per_guest_per_night` | `float64` |
| `is_price_outlier_global` | `bool` |
| `is_price_outlier_city` | `bool` |
| `price_band` | `category` |
| `dist_band` | `category` |
| `metro_band` | `category` |

## 5. Consistency Checks

| Check | Status | Notes |
|-------|--------|-------|
| room_shared ↔ room_type | ✓ PASS |  |
| room_private ↔ room_type | ✓ PASS |  |
| person_capacity ∈ {2,3,4,5,6} | ✓ PASS |  |
| cleanliness_rating ∈ [2,10] | ✓ PASS |  |
| guest_satisfaction_overall ∈ [20,100] | ✓ PASS |  |

> [!success]
> All consistency checks passed.

## 6. Outlier Flag Summary

> [!important] Flag-only strategy
> Outlier rows are **flagged, never removed**. Both flags are boolean columns
> Power BI consumers can filter on. The 51,707 row count is always preserved.

| Flag | Total flagged | % of dataset |
|------|--------------|-------------|
| `is_price_outlier_global` (> p99) | 518 | 1.0% |
| `is_price_outlier_city` (> Q3+3×IQR) | 827 | 1.6% |

### Per-city breakdown

| City | Rows | Global flag | City flag | Max real_sum |
|------|------|-------------|-----------|-------------|
| london | 9,993 | 200 (2.0%) | 172 (1.7%) | €15,499.89 |
| rome | 9,027 | 17 (0.2%) | 98 (1.1%) | €2,418.35 |
| paris | 6,688 | 117 (1.7%) | 130 (1.9%) | €16,445.61 |
| lisbon | 5,763 | 3 (0.1%) | 36 (0.6%) | €1,681.05 |
| athens | 5,280 | 1 (0.0%) | 102 (1.9%) | €18,545.45 |
| budapest | 4,022 | 6 (0.1%) | 90 (2.2%) | €3,751.23 |
| vienna | 3,537 | 3 (0.1%) | 43 (1.2%) | €13,664.31 |
| barcelona | 2,833 | 21 (0.7%) | 67 (2.4%) | €6,943.70 |
| berlin | 2,484 | 14 (0.6%) | 56 (2.3%) | €5,857.48 |
| amsterdam | 2,080 | 136 (6.5%) | 33 (1.6%) | €8,130.67 |

## 7. Derived Price Columns

> [!important] realSum rule
> `real_sum` is the EUR total for **2 guests / 2 nights**.
> It is not a nightly rate. All four price definitions are derived from it.

| Column | Min | Median | Mean | Max |
|--------|-----|--------|------|-----|
| `real_sum` | €34.78 | €211.34 | €279.88 | €18545.45 |
| `price_per_night_eur` | €17.39 | €105.67 | €139.94 | €9272.73 |
| `price_per_guest` | €8.85 | €75.29 | €95.04 | €9272.73 |
| `price_per_guest_per_night` | €4.43 | €37.65 | €47.52 | €4636.36 |

✓ price_per_night_eur == real_sum / 2 verified on first row.

## 8. Band Distributions

> [!note]
> All band edges are read from `config.yaml`.
> Zero rows should have a null band value; every listing falls into exactly one bin.

### price_band — real_sum price band

| Band | Count | % |
|------|-------|---|
| <€100 | 3,092 | 6.0% |
| €100–€200 | 20,740 | 40.1% |
| €200–€350 | 17,006 | 32.9% |
| €350–€600 | 7,544 | 14.6% |
| €600–€1000 | 2,554 | 4.9% |
| €1000+ | 771 | 1.5% |

### dist_band — distance to city centre

| Band | Count | % |
|------|-------|---|
| <1km | 7,279 | 14.1% |
| 1km–2.5km | 17,365 | 33.6% |
| 2.5km–5km | 18,025 | 34.9% |
| 5km–10km | 8,174 | 15.8% |
| 10km+ | 864 | 1.7% |

### metro_band — distance to metro

| Band | Count | % |
|------|-------|---|
| <0.25km | 13,060 | 25.3% |
| 0.25km–0.5km | 17,870 | 34.6% |
| 0.5km–1km | 11,867 | 23.0% |
| 1km–2km | 6,091 | 11.8% |
| 2km+ | 2,819 | 5.5% |
