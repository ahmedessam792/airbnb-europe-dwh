# Airbnb Europe DWH — Data Profiling Report
**Generated:** 2026-07-02 22:33 UTC  
**Dataset:** Gyódi & Nawaro 2021 (Kaggle) — static 2021 snapshot  
**Scope:** Phase 1 — observation only; no cleaning applied

> [!important] realSum definition
> `realSum` = total EUR price for **2 guests / 2 nights**. Not a nightly rate.
> Derived columns (added in Silver): `price_per_night_eur = realSum/2`,
> `price_per_guest = realSum/person_capacity`,
> `price_per_guest_per_night = realSum/(2 × person_capacity)`.

## File Inventory
- **Total files:** 20
- **Total rows:** 51,707
- **Expected total:** 51,707
- **All files readable:** Yes

| File | City | Day type | Rows |
|---|---|---|---:|
| amsterdam_weekdays.csv | amsterdam | weekday | 1,103 |
| amsterdam_weekends.csv | amsterdam | weekend | 977 |
| athens_weekdays.csv | athens | weekday | 2,653 |
| athens_weekends.csv | athens | weekend | 2,627 |
| barcelona_weekdays.csv | barcelona | weekday | 1,555 |
| barcelona_weekends.csv | barcelona | weekend | 1,278 |
| berlin_weekdays.csv | berlin | weekday | 1,284 |
| berlin_weekends.csv | berlin | weekend | 1,200 |
| budapest_weekdays.csv | budapest | weekday | 2,074 |
| budapest_weekends.csv | budapest | weekend | 1,948 |
| lisbon_weekdays.csv | lisbon | weekday | 2,857 |
| lisbon_weekends.csv | lisbon | weekend | 2,906 |
| london_weekdays.csv | london | weekday | 4,614 |
| london_weekends.csv | london | weekend | 5,379 |
| paris_weekdays.csv | paris | weekday | 3,130 |
| paris_weekends.csv | paris | weekend | 3,558 |
| rome_weekdays.csv | rome | weekday | 4,492 |
| rome_weekends.csv | rome | weekend | 4,535 |
| vienna_weekdays.csv | vienna | weekday | 1,738 |
| vienna_weekends.csv | vienna | weekend | 1,799 |

## Quality Summary
- **Total nulls (all files, all cols):** 0 — CLEAN ✓
- **Duplicate rows:** 0 — CLEAN ✓
- **Column schema:** consistent across all 20 files ✓

## realSum Distribution
> realSum = EUR total for 2 guests / 2 nights

| Stat | Value (EUR) |
|---|---:|
| Min | 34.78 |
| Median | 211.34 |
| Mean | 279.88 |
| 95th pct | 661.99 |
| 99th pct | 3,000.55 |
| Max | 18,545.45 |
| Rows > €1,000 | 771 |
| Rows > €5,000 | 26 |

**Skewness:** 21.42 (right-skewed — median is the appropriate headline KPI)

## Median realSum by City
| city      |   count |   min |   median |   mean |    p95 |     max |
|:----------|--------:|------:|---------:|-------:|-------:|--------:|
| amsterdam |    2080 | 128.9 |    460.2 |  573.1 | 1228.9 |  8130.7 |
| paris     |    6688 |  92.7 |    317.6 |  392.5 |  822.9 | 16445.6 |
| london    |    9993 |  54.3 |    261.3 |  362.5 |  860.3 | 15499.9 |
| lisbon    |    5763 |  70.6 |    225.4 |  238.2 |  436.2 |  1681.1 |
| vienna    |    3537 |  63.6 |    208.5 |  241.6 |  417.5 | 13664.3 |
| barcelona |    2833 |  69.6 |    208.3 |  293.8 |  678.2 |  6943.7 |
| berlin    |    2484 |  65   |    191.2 |  244.6 |  521.9 |  5857.5 |
| rome      |    9027 |  46.1 |    182.6 |  205.4 |  392   |  2418.3 |
| budapest  |    4022 |  34.8 |    153   |  176.5 |  317.2 |  3751.2 |
| athens    |    5280 |  42.9 |    127.7 |  151.7 |  289.8 | 18545.5 |

## Weekday vs Weekend
| city      |   count_weekday |   count_weekend |   median_weekday |   median_weekend |   mean_weekday |   mean_weekend |   weekend_uplift_pct |
|:----------|----------------:|----------------:|-----------------:|-----------------:|---------------:|---------------:|---------------------:|
| amsterdam |            1103 |             977 |            430.2 |            491.6 |          545   |          604.8 |                 14.3 |
| athens    |            2653 |            2627 |            127.7 |            127.7 |          155.9 |          147.6 |                  0   |
| barcelona |            1555 |            1278 |            208.5 |            204.7 |          288.4 |          300.3 |                 -1.8 |
| berlin    |            1284 |            1200 |            187.8 |            192.5 |          240.2 |          249.3 |                  2.5 |
| budapest  |            2074 |            1948 |            147.5 |            160   |          168.4 |          185.1 |                  8.5 |
| lisbon    |            2857 |            2906 |            223   |            227.7 |          236.3 |          240   |                  2.1 |
| london    |            4614 |            5379 |            256.4 |            268.1 |          360.2 |          364.4 |                  4.6 |
| paris     |            3130 |            3558 |            318.5 |            316.2 |          398.8 |          387   |                 -0.7 |
| rome      |            4492 |            4535 |            179.8 |            184.5 |          201.6 |          209.1 |                  2.6 |
| vienna    |            1738 |            1799 |            204.5 |            212   |          240.4 |          242.7 |                  3.7 |

## realSum by Room Type
| room_type       |   count |   median |   mean |   p95 |
|:----------------|--------:|---------:|-------:|------:|
| Entire home/apt |   32648 |    248.5 |  324.3 | 758   |
| Private room    |   18693 |    166.4 |  204.9 | 412   |
| Shared room     |     366 |    124.5 |  143.6 | 278.2 |

## Outlier Flags
> **Strategy:** flag, never delete. Silver layer adds `is_price_outlier_global` and `is_price_outlier_city`.

| city      |   total |   outlier_global |   outlier_city |   max_realSum |   pct_global |   pct_city |
|:----------|--------:|-----------------:|---------------:|--------------:|-------------:|-----------:|
| london    |    9993 |              200 |            172 |      15499.9  |          2   |        1.7 |
| rome      |    9027 |               17 |             98 |       2418.35 |          0.2 |        1.1 |
| paris     |    6688 |              117 |            130 |      16445.6  |          1.7 |        1.9 |
| lisbon    |    5763 |                3 |             36 |       1681.05 |          0.1 |        0.6 |
| athens    |    5280 |                1 |            102 |      18545.5  |          0   |        1.9 |
| budapest  |    4022 |                6 |             90 |       3751.23 |          0.1 |        2.2 |
| vienna    |    3537 |                3 |             43 |      13664.3  |          0.1 |        1.2 |
| barcelona |    2833 |               21 |             67 |       6943.7  |          0.7 |        2.4 |
| berlin    |    2484 |               14 |             56 |       5857.48 |          0.6 |        2.3 |
| amsterdam |    2080 |              136 |             33 |       8130.67 |          6.5 |        1.6 |

## Price Band Distribution
| price_band   |   count |   pct |
|:-------------|--------:|------:|
| €0–€100      |    3092 |   6   |
| €100–€200    |   20740 |  40.1 |
| €200–€350    |   17006 |  32.9 |
| €350–€600    |    7544 |  14.6 |
| €600–€1000   |    2554 |   4.9 |
| €1000–€∞     |     771 |   1.5 |

## Feature Correlations with realSum
| feature                    |   pearson_r | strength   |
|:---------------------------|------------:|:-----------|
| attr_index_norm            |      0.2924 | moderate   |
| bedrooms                   |      0.2217 | moderate   |
| person_capacity            |      0.2031 | moderate   |
| attr_index                 |      0.1782 | weak       |
| rest_index_norm            |      0.1441 | weak       |
| rest_index                 |      0.1347 | weak       |
| metro_dist                 |     -0.061  | weak       |
| dist                       |     -0.0447 | weak       |
| cleanliness_rating         |     -0.0061 | weak       |
| guest_satisfaction_overall |     -0.0019 | weak       |

### External Enrichment Assessment

**External enrichment is needed because no existing internal feature shows strong correlation with realSum; the strongest internal predictor is `attr_index_norm` with only moderate correlation (r=+0.292).**

Top global correlations with `realSum`: attr_index_norm (r=+0.292), bedrooms (r=+0.222), person_capacity (r=+0.203).

- **Strong** (|r| ≥ 0.4): none
- **Moderate** (|r| ≥ 0.2): ['attr_index_norm', 'bedrooms', 'person_capacity']
- **Weak** (|r| < 0.2): ['attr_index', 'rest_index_norm', 'rest_index', 'metro_dist', 'dist', 'cleanliness_rating', 'guest_satisfaction_overall']

**External enrichment is valuable.** The strongest existing predictors (attr_index_norm (r=+0.292), bedrooms (r=+0.222), person_capacity (r=+0.203)) are moderate — useful but not sufficient. OSM POIs (restaurants, transit, attractions) will add independent location signal beyond what attr_index/rest_index already capture. Eurostat tourism intensity and World Bank GDP add city/country context that has no proxy in the raw data.

**Note on attr_index and rest_index:** these are pre-computed indices from
the original dataset — likely derived from POI counts. OSM enrichment does
not duplicate them; it adds raw feature-level counts (restaurants within 500m,
transit stops, etc.) that Power BI's decomposition tree can interrogate directly.

## Recommendations for Phase 2 (Bronze)
1. Load all 20 CSVs as-is with 5 lineage columns (source_file, source_row_id, city, day_type, snapshot_year).
2. No type coercion in Bronze — preserve raw dtypes for auditability.
3. Row count validation is the Bronze gate: must equal 51,707 total and match per-file counts above.
4. Outlier thresholds from this report (global p99 and per-city IQR×3) feed Silver's flag logic in Phase 3.
5. The `attr_index_norm` (r≈0.29) and `bedrooms` (r≈0.22) are the strongest internal predictors; OSM POI enrichment in Phase 4 targets the unexplained location variance.
