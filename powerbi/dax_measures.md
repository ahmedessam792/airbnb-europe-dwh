---
title: Power BI DAX Measures — AirbnbEuropeDWH
tags:
  - phase-6
  - power-bi
  - dax
date: 2026-07-05
---

# DAX Measures

All measures live in the disconnected **`_Measures`** table (see
[[powerbi/model_relationships|model_relationships]]). Create them **in the order
listed** — later measures reference earlier ones. For each measure: paste the
DAX, then set *Format string*, *Display folder*, and *Description* in the
Properties pane (Model view). Descriptions are part of the data-honesty contract
— copy them verbatim.

> [!important] The four price definitions are sacred ([[docs/assumptions_and_limitations#A-001|A-001]])
> `real_sum` = EUR **total for 2 guests / 2 nights** (never modified) ·
> `price_per_night_eur` = real_sum / 2 · `price_per_guest` =
> real_sum / person_capacity · `price_per_guest_per_night` =
> real_sum / (2 × person_capacity). Headline KPIs use **MEDIAN** — max real_sum
> is €18,545.45, so averages mislead; wherever an average is shown, pair it with
> the outlier rate.

## Folder: Historical Pricing

### 1 · Historical Listing Count

```dax
Historical Listing Count = COUNTROWS ( FactListing )
```

- Format: `#,0` · Description: *Number of Kaggle 2021 listing observations (expected 51,707 unfiltered).*

### 2 · Historical City Count

```dax
Historical City Count = DISTINCTCOUNT ( FactListing[city_sk] )
```

- Format: `0` · Description: *Cities represented in the historical data (10 unfiltered).*

### 3 · Historical Median Total Price €

```dax
Historical Median Total Price € = MEDIAN ( FactListing[real_sum] )
```

- Format: `€#,0.00` · Description: *Median realSum — EUR TOTAL for 2 guests / 2 nights, Kaggle 2021 (A-001). Not a nightly rate.*

### 4 · Historical Median Price/Night €

```dax
Historical Median Price/Night € = MEDIAN ( FactListing[price_per_night_eur] )
```

- Format: `€#,0.00` · Description: *Median price per night (realSum / 2, still for 2 guests), EUR, Kaggle 2021.*

### 5 · Historical Median Price/Guest €

```dax
Historical Median Price/Guest € = MEDIAN ( FactListing[price_per_guest] )
```

- Format: `€#,0.00` · Description: *Median price per guest for the full 2-night stay (realSum / person_capacity), EUR, Kaggle 2021.*

### 6 · Historical Median Price/Guest/Night €

```dax
Historical Median Price/Guest/Night € = MEDIAN ( FactListing[price_per_guest_per_night] )
```

- Format: `€#,0.00` · Description: *Median price per guest per night (realSum / (2 × person_capacity)), EUR, Kaggle 2021.*

### 7 · Historical Avg Price/Night €

```dax
Historical Avg Price/Night € = AVERAGE ( FactListing[price_per_night_eur] )
```

- Format: `€#,0.00` · Description: *MEAN price per night, EUR, Kaggle 2021. Outlier-sensitive (max realSum €18,545) — always show with [Historical Outlier Rate].*

## Folder: Historical Quality

### 8 · Historical Avg Satisfaction

```dax
Historical Avg Satisfaction = AVERAGE ( FactListing[guest_satisfaction_overall] )
```

- Format: `0.0` · Description: *Average guest satisfaction (0–100 scale), Kaggle 2021.*

### 9 · Historical Avg Cleanliness

```dax
Historical Avg Cleanliness = AVERAGE ( FactListing[cleanliness_rating] )
```

- Format: `0.0` · Description: *Average cleanliness rating (0–10 scale), Kaggle 2021.*

### 10 · Historical Outlier Count

```dax
Historical Outlier Count =
CALCULATE ( [Historical Listing Count], FactListing[is_price_outlier_global] = TRUE () )
```

- Format: `#,0` · Description: *Rows flagged realSum > global 99th percentile (€1,161) — heuristic flag, rows never removed (A-006). Expected 771 unfiltered.*

### 11 · Historical Outlier Rate

```dax
Historical Outlier Rate =
DIVIDE ( [Historical Outlier Count], [Historical Listing Count] )
```

- Format: `0.0%` · Description: *Share of listings flagged as global price outliers (A-006). Pair with any average-based KPI.*

## Folder: Weekday vs Weekend

### 12 · Median Price/Night Weekday €

```dax
Median Price/Night Weekday € =
CALCULATE ( MEDIAN ( FactListing[price_per_night_eur] ), DimDayType[day_type] = "weekday" )
```

- Format: `€#,0.00` · Description: *Median EUR price/night for weekday-offer rows, Kaggle 2021.*

### 13 · Median Price/Night Weekend €

```dax
Median Price/Night Weekend € =
CALCULATE ( MEDIAN ( FactListing[price_per_night_eur] ), DimDayType[day_type] = "weekend" )
```

- Format: `€#,0.00` · Description: *Median EUR price/night for weekend-offer rows, Kaggle 2021.*

### 14 · Weekend Premium %

```dax
Weekend Premium % =
DIVIDE (
    [Median Price/Night Weekend €] - [Median Price/Night Weekday €],
    [Median Price/Night Weekday €]
)
```

- Format: `+0.0%;-0.0%;0.0%` · Description: *Weekend vs weekday median price/night, within Kaggle 2021 only. Weekday/weekend is the dataset's only time-like axis (A-003).*

## Folder: Current Sample (EUR)

### 15 · Current EUR Sample Count

```dax
Current EUR Sample Count = COUNTROWS ( FactCurrentMarketSampleEur )
```

- Format: `#,0` · Description: *Rows in the canonical Playwright EUR sample, scraped 2026-07-04 with display currency EUR (expected 2,752 unfiltered — soft; a re-scrape may differ).*

### 16 · Current EUR Median Price/Night

```dax
Current EUR Median Price/Night = MEDIAN ( FactCurrentMarketSampleEur[price_per_night] )
```

- Format: `€#,0.00` · Description: *Median displayed EUR price/night in the current Airbnb sample (2 guests, 2 nights, stay 2026-08-03→05, ≤15 result pages/city). Sample-based, first-page-ranking biased (A-014).*

### 17 · Current EUR Avg Price/Night

```dax
Current EUR Avg Price/Night = AVERAGE ( FactCurrentMarketSampleEur[price_per_night] )
```

- Format: `€#,0.00` · Description: *Mean displayed EUR price/night in the current sample. Prefer the median for headlines.*

### 18 · Current EUR City Count

```dax
Current EUR City Count = DISTINCTCOUNT ( FactCurrentMarketSampleEur[city_sk] )
```

- Format: `0` · Description: *Cities covered by the EUR sample (10 unfiltered, all coverage_status = ok).*

### 19 · Current EUR Scrape Date

```dax
Current EUR Scrape Date = MAX ( FactCurrentMarketSampleEur[scrape_date] )
```

- Format: `yyyy-mm-dd` · Description: *Scrape date of the canonical EUR sample (2026-07-04).*

## Folder: Comparison (Directional)

> [!warning] Labeling is mandatory
> These measures may appear **only** on the Comparison page (Page 5) and the
> City Detail drill-through (Page 7), always beside the caveat banner
> ([Comparison Caveat]). The SQL views intentionally expose **no delta**
> (A-015/A-017); these DAX deltas exist solely because they are clearly labeled
> as city-level directional. See [[docs/assumptions_and_limitations#A-020|A-020]].

### 20 · Comparison Caveat

```dax
Comparison Caveat =
"City-level directional only. Kaggle 2021 EUR vs Airbnb EUR sample scraped 2026-07-04 — different listings, not inflation-adjusted, no same-listing matching (Kaggle has no listing id/url). See A-017."
```

- Format: (text) · Description: *Fixed caveat text — bind to a card/text element on every page that shows a comparison measure.*

### 21 · Current vs Hist Median Diff €

```dax
Current vs Hist Median Diff € =
[Current EUR Median Price/Night] - [Historical Median Price/Night €]
```

- Format: `+€#,0.00;-€#,0.00;€0.00` · Description: *Current EUR sample median price/night minus historical 2021 median price/night. City-level DIRECTIONAL signal only — not a like-for-like price change (A-017, A-020).*

### 22 · Current vs Hist Median Diff %

```dax
Current vs Hist Median Diff % =
DIVIDE ( [Current vs Hist Median Diff €], [Historical Median Price/Night €] )
```

- Format: `+0.0%;-0.0%;0.0%` · Description: *Directional % gap between current-sample and 2021 medians, per city. NOT inflation-adjusted, NOT same-listing. Display only with [Comparison Caveat] (A-020).*

## Folder: Data Quality & Audit

### 23 · Real Sum Min €

```dax
Real Sum Min € = MIN ( FactListing[real_sum] )
```

- Format: `€#,0.00` · Description: *Invariant: 34.78 expected — proves real_sum untouched.*

### 24 · Real Sum Max €

```dax
Real Sum Max € = MAX ( FactListing[real_sum] )
```

- Format: `€#,0.00` · Description: *Invariant: 18,545.45 expected — proves real_sum untouched.*

### 25 · Fact Listing Rows OK

```dax
Fact Listing Rows OK =
IF ( [Historical Listing Count] = 51707, "PASS", "FAIL" )
```

- Format: (text) · Description: *Hard invariant — FactListing must be 51,707. Evaluate on an unfiltered card.*

### 26 · Current EUR Rows OK

```dax
Current EUR Rows OK =
IF ( [Current EUR Sample Count] = 2752, "PASS", "CHECK" )
```

- Format: (text) · Description: *Soft expectation — 2,752 documented for the 2026-07-04 run; a legitimate re-scrape may differ (returns CHECK, not FAIL).*

### 27 · Current Cities OK

```dax
Current Cities OK =
IF ( [Current EUR City Count] = 10, "PASS", "FAIL" )
```

- Format: (text) · Description: *All 10 cities must be present in the EUR sample.*

### 28 · Audit Row Delta

```dax
Audit Row Delta =
SUMX ( vw_row_count_audit, vw_row_count_audit[row_count] - vw_row_count_audit[expected_row_count] )
```

- Format: `#,0` · Description: *Sum of (actual − expected) across gold.vw_row_count_audit; 0 = all layers reconcile. Note: the view predates the EUR fact — EUR reconciliation is [Current EUR Rows OK].*

### 29 · Audit Status

```dax
Audit Status = IF ( [Audit Row Delta] = 0, "PASS", "FAIL" )
```

- Format: (text) · Description: *Overall Silver↔Gold reconciliation verdict from vw_row_count_audit.*

## Folder: Location Context (Current IA) — Phase 4G

> [!warning] Median-of-medians semantics + mandatory labeling (A-022)
> Every measure below aggregates **per-listing neighborhood aggregates**
> (each row already holds the median/share of current Inside Airbnb listings
> within its recorded 300/500/1000 m tier around the 2021 coordinates). They
> describe today's market around historical locations — never attributes of
> the 2021 listings, never a same-listing match. Context visuals always sit
> beside `[IA Context Caveat]`. The mixed-currency local price is loaded but
> **never** used in a measure or visual — the unitless price index is the
> only price signal here.

### 30 · IA Context Caveat

```dax
IA Context Caveat =
"Location context: current Inside Airbnb listings within 300m of each 2021 listing's coordinates (widened to 500/1000m where fewer than 5 exist; tier recorded per row). Describes today's market around the location — not attributes of the 2021 listing, and no same-listing match exists (A-022)."
```

- Format: (text) · Description: *Fixed caveat — bind to the footer/note element of every context visual group.*

### 31 · IA Context Coverage %

```dax
IA Context Coverage % =
DIVIDE (
    CALCULATE (
        COUNTROWS ( ListingLocationContext ),
        ListingLocationContext[ia_context_coverage_status] <> "insufficient_neighbors"
    ),
    COUNTROWS ( ListingLocationContext )
)
```

- Format: `0.0%` · Description: *Share of historical rows with ≥5 current IA listings within ≤1000 m (expected ≈99.7% unfiltered). Median-of-medians layer, A-022.*

### 32 · IA Context Insufficient Rows

```dax
IA Context Insufficient Rows =
CALCULATE (
    COUNTROWS ( ListingLocationContext ),
    ListingLocationContext[ia_context_coverage_status] = "insufficient_neighbors"
)
```

- Format: `#,0` · Description: *Rows with <5 current listings even at 1000 m — honest gaps, blank aggregates, never filled (expected 172 unfiltered).*

### 33 · IA Context Median Rating

```dax
IA Context Median Rating =
MEDIAN ( ListingLocationContext[ia_context_median_rating_current] )
```

- Format: `0.00` · Description: *Median of per-row neighborhood median ratings (0–5), current Inside Airbnb, around 2021 coordinates (A-022).*

### 34 · IA Context Median Review Count

```dax
IA Context Median Review Count =
MEDIAN ( ListingLocationContext[ia_context_median_review_count_current] )
```

- Format: `#,0` · Description: *Median of per-row neighborhood median review counts, current IA (A-022).*

### 35 · IA Context Avg Superhost Share

```dax
IA Context Avg Superhost Share =
AVERAGE ( ListingLocationContext[ia_context_superhost_share_current] )
```

- Format: `0.0%` · Description: *Average neighborhood superhost share, current IA (A-022).*

### 36 · IA Context Avg Entire Home Share

```dax
IA Context Avg Entire Home Share =
AVERAGE ( ListingLocationContext[ia_context_entire_home_share_current] )
```

- Format: `0.0%` · Description: *Average neighborhood "Entire home/apt" share, current IA (A-022).*

### 37 · IA Context Median Price Index

```dax
IA Context Median Price Index =
MEDIAN ( ListingLocationContext[ia_context_price_index_city_current] )
```

- Format: `0.00` · Description: *Median neighborhood price index — UNITLESS (neighborhood median ÷ citywide IA median, same currency). Not a EUR price, not comparable to real_sum. Paris blank (A-013).*

### 38 · IA Context Above-City-Price Share

```dax
IA Context Above-City-Price Share =
DIVIDE (
    CALCULATE (
        COUNTROWS ( ListingLocationContext ),
        ListingLocationContext[ia_context_price_index_city_current] > 1
    ),
    CALCULATE (
        COUNTROWS ( ListingLocationContext ),
        NOT ISBLANK ( ListingLocationContext[ia_context_price_index_city_current] )
    )
)
```

- Format: `0.0%` · Description: *Share of covered rows whose surroundings currently price above their city median (index > 1). Unitless; Paris excluded (no index).*

### 39 · IA Context Median Amenity Count

```dax
IA Context Median Amenity Count =
MEDIAN ( ListingLocationContext[ia_context_median_amenity_count_current] )
```

- Format: `0.0` · Description: *Median neighborhood amenity count, current IA (counts only — no amenity lists exist in the model).*

### 40 · IA Context Rows OK

```dax
IA Context Rows OK =
IF ( COUNTROWS ( ListingLocationContext ) = 51707, "PASS", "FAIL" )
```

- Format: (text) · Description: *Hard invariant — the 1:1 context extension must hold exactly 51,707 rows. Evaluate on an unfiltered card (audit page).*

## Field parameter: "Price metric" (Page 2 switcher)

Create via **Modeling → New parameter → Fields** (not pasted as a measure).
Select, in this order: measures 3, 4, 5, 6, 8. Power BI generates:

```dax
Price metric = {
    ( "Median total (realSum) €", NAMEOF ( '_Measures'[Historical Median Total Price €] ), 0 ),
    ( "Median €/night", NAMEOF ( '_Measures'[Historical Median Price/Night €] ), 1 ),
    ( "Median €/guest", NAMEOF ( '_Measures'[Historical Median Price/Guest €] ), 2 ),
    ( "Median €/guest/night", NAMEOF ( '_Measures'[Historical Median Price/Guest/Night €] ), 3 ),
    ( "Avg satisfaction", NAMEOF ( '_Measures'[Historical Avg Satisfaction] ), 4 )
}
```

Tick *Add slicer to this page* while on Page 2.

> [!note] No time intelligence
> There are no dates in the historical data (A-003) — no DATESYTD or Date table
> anywhere. The only time-like axis is `DimDayType` plus the snapshot dims.
