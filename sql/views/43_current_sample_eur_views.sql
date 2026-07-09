/* ============================================================================
   43_current_sample_eur_views.sql  —  Phase 5-EUR / Phase 4D
   Power BI connection layer for the EUR current sample and the CURRENCY-CONSISTENT
   historical-vs-current comparison (both sides EUR). CREATE OR ALTER = idempotent.

   The EUR sample is the CANONICAL current-price source for the dashboard
   comparison because its currency matches the Kaggle EUR historical prices.
   The EGP views (41_current_sample_views.sql) remain for audit.

   HONESTY: EUR-vs-EUR removes the currency problem but NOT the time gap
   (2021 Kaggle vs current) or the lack of listing-level match. This view is
   city-level and DIRECTIONAL. It exposes NO % delta by default; a real
   percentage would require inflation/market adjustment and same-listing
   matching, neither of which exists. See A-017.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

/* Denormalised EUR current-sample rows for PBI. */
CREATE OR ALTER VIEW gold.vw_current_market_sample_eur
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
FROM gold.FactCurrentMarketSampleEur f
JOIN gold.DimCity                  c  ON c.city_sk = f.city_sk
JOIN gold.DimRoomType              rt ON rt.room_type_sk = f.room_type_sk
JOIN gold.DimCurrentSampleSnapshot s  ON s.current_sample_snapshot_sk = f.current_sample_snapshot_sk;
GO

/* City-level directional comparison — BOTH SIDES EUR. No % delta column. */
CREATE OR ALTER VIEW gold.vw_historical_vs_current_city_price_eur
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
           CAST(AVG(f.price_per_night) AS DECIMAL(12,2)) AS current_mean_price_per_night_eur,
           COUNT(*)                                      AS current_sample_size,
           MAX(f.scrape_date)                            AS scrape_date,
           MAX(f.coverage_status)                        AS coverage_status,
           MAX(f.currency)                               AS current_currency
    FROM gold.FactCurrentMarketSampleEur f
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
    c.current_mean_price_per_night_eur,
    c.current_currency,
    c.scrape_date,
    c.coverage_status,
    N'Directional only. Same currency (EUR) but different years (2021 vs current), '
    + N'different listings, not inflation-adjusted; no listing-level match.'
                                        AS comparison_note
FROM hist h
JOIN cur  c ON c.city = h.city;
GO

PRINT 'EUR current-sample Gold views ready.';
GO
