/* ============================================================================
   41_current_sample_views.sql  —  Phase 5 Gold / Phase 4C
   Power BI connection layer for the CURRENT-market sample and the directional
   historical-vs-current comparison. CREATE OR ALTER = idempotent.

   CURRENCY SAFETY: historical prices are EUR (2021); current prices are EGP
   (locale-served). vw_historical_vs_current_city_price deliberately exposes NO
   delta/ratio column and keeps the two currencies in separately named,
   unit-suffixed columns so no visual can divide one by the other. A true
   comparison requires a documented FX conversion (future DimFxRate) and is not
   provided. See A-014 / A-015.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

/* Denormalised current-sample rows for PBI. */
CREATE OR ALTER VIEW gold.vw_current_market_sample
AS
SELECT
    f.current_sample_sk,
    c.city, c.country,
    rt.room_type,
    f.sample_rank, f.page_number,
    f.scrape_date, f.check_in_date, f.check_out_date,
    f.guests, f.nights,
    f.current_price, f.currency, f.price_per_night,
    f.source_name, f.scrape_method, f.coverage_status,
    s.sample_version, s.natural_site_page_ceiling
FROM gold.FactCurrentMarketSample f
JOIN gold.DimCity                  c  ON c.city_sk = f.city_sk
JOIN gold.DimRoomType              rt ON rt.room_type_sk = f.room_type_sk
JOIN gold.DimCurrentSampleSnapshot s  ON s.current_sample_snapshot_sk = f.current_sample_snapshot_sk;
GO

/* City-level directional comparison. EUR and EGP kept strictly separate.
   NO percentage/ratio column by design. */
CREATE OR ALTER VIEW gold.vw_historical_vs_current_city_price
AS
WITH hist AS (
    SELECT c.city,
           CAST(AVG(f.real_sum)            AS DECIMAL(10,2)) AS kaggle_mean_real_sum_eur,
           CAST(AVG(f.price_per_night_eur) AS DECIMAL(10,2)) AS kaggle_mean_price_per_night_eur,
           COUNT(*)                                          AS kaggle_row_count
    FROM gold.FactListing f
    JOIN gold.DimCity c ON c.city_sk = f.city_sk
    GROUP BY c.city
),
cur AS (
    SELECT c.city,
           CAST(AVG(f.price_per_night) AS DECIMAL(12,2)) AS current_mean_price_per_night_egp,
           COUNT(*)                                      AS current_sample_size,
           MAX(f.scrape_date)                            AS scrape_date,
           MAX(f.coverage_status)                        AS coverage_status,
           MAX(f.currency)                               AS current_currency
    FROM gold.FactCurrentMarketSample f
    JOIN gold.DimCity c ON c.city_sk = f.city_sk
    GROUP BY c.city
)
SELECT
    h.city,
    h.kaggle_row_count,
    h.kaggle_mean_real_sum_eur,
    h.kaggle_mean_price_per_night_eur,
    N'EUR'                              AS historical_currency,
    c.current_sample_size,
    c.current_mean_price_per_night_egp,
    c.current_currency,
    c.scrape_date,
    c.coverage_status,
    N'Directional only. EUR vs EGP not directly comparable without FX conversion.'
                                        AS comparison_note
FROM hist h
JOIN cur  c ON c.city = h.city;
GO

PRINT 'Current-sample Gold views ready.';
GO
