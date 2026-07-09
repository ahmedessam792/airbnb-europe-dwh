/* ============================================================================
   business_queries.sql  —  Phase 5
   Catalogue of representative analytical queries mirroring dashboard pages.
   Read-only; run individually. Each is separated by GO for easy execution.
   All prices in FactListing are EUR (2021); FactCurrentMarketSample is EGP.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

/* BQ-01 City price summary (EUR) — Executive Overview / City Performance. */
SELECT city, listing_count, avg_real_sum_eur, avg_price_per_night_eur, avg_satisfaction
FROM gold.vw_city_summary ORDER BY avg_price_per_night_eur DESC;
GO

/* BQ-02 Room-type mix by city and day type. */
SELECT c.city, rt.room_type, dt.day_type, COUNT(*) AS listings,
       CAST(AVG(f.price_per_night_eur) AS DECIMAL(10,2)) AS avg_price_night_eur
FROM gold.FactListing f
JOIN gold.DimCity c ON c.city_sk=f.city_sk
JOIN gold.DimRoomType rt ON rt.room_type_sk=f.room_type_sk
JOIN gold.DimDayType dt ON dt.day_type_sk=f.day_type_sk
GROUP BY c.city, rt.room_type, dt.day_type
ORDER BY c.city, rt.room_type, dt.day_type;
GO

/* BQ-03 Weekend vs weekday uplift (%) by city. */
WITH p AS (
    SELECT c.city, dt.day_type,
           AVG(f.price_per_night_eur) AS avg_night
    FROM gold.FactListing f
    JOIN gold.DimCity c ON c.city_sk=f.city_sk
    JOIN gold.DimDayType dt ON dt.day_type_sk=f.day_type_sk
    GROUP BY c.city, dt.day_type)
SELECT wd.city,
       CAST(wd.avg_night AS DECIMAL(10,2)) AS weekday_avg_night_eur,
       CAST(we.avg_night AS DECIMAL(10,2)) AS weekend_avg_night_eur,
       CAST((we.avg_night - wd.avg_night) / NULLIF(wd.avg_night,0) * 100 AS DECIMAL(6,2)) AS weekend_uplift_pct
FROM p wd JOIN p we ON we.city=wd.city AND we.day_type='weekend'
WHERE wd.day_type='weekday'
ORDER BY weekend_uplift_pct DESC;
GO

/* BQ-04 Superhost premium (%) by city. */
WITH p AS (
    SELECT c.city, hp.is_superhost, AVG(f.price_per_night_eur) AS avg_night
    FROM gold.FactListing f
    JOIN gold.DimCity c ON c.city_sk=f.city_sk
    JOIN gold.DimHostProfile hp ON hp.host_profile_sk=f.host_profile_sk
    GROUP BY c.city, hp.is_superhost)
SELECT s.city,
       CAST(n.avg_night AS DECIMAL(10,2)) AS non_superhost_night_eur,
       CAST(s.avg_night AS DECIMAL(10,2)) AS superhost_night_eur,
       CAST((s.avg_night - n.avg_night)/NULLIF(n.avg_night,0)*100 AS DECIMAL(6,2)) AS superhost_premium_pct
FROM p s JOIN p n ON n.city=s.city AND n.is_superhost=0
WHERE s.is_superhost=1
ORDER BY superhost_premium_pct DESC;
GO

/* BQ-05 Price by POI density decile (Price Drivers / Location Intelligence). */
SELECT NTILE(10) OVER (ORDER BY poi_density_score) AS poi_decile,
       CAST(AVG(real_sum) AS DECIMAL(10,2)) AS avg_real_sum_eur,
       COUNT(*) AS listings
FROM gold.FactListing
GROUP BY NTILE(10) OVER (ORDER BY poi_density_score);
GO

/* BQ-06 Outlier share by city (flag-don't-delete). */
SELECT c.city, COUNT(*) AS listings,
       SUM(CAST(f.is_price_outlier_global AS INT)) AS global_outliers,
       CAST(100.0*SUM(CAST(f.is_price_outlier_global AS INT))/COUNT(*) AS DECIMAL(6,2)) AS pct_outlier
FROM gold.FactListing f JOIN gold.DimCity c ON c.city_sk=f.city_sk
GROUP BY c.city ORDER BY pct_outlier DESC;
GO

/* BQ-07 Median price by location band. */
SELECT lb.dist_band, lb.metro_band, COUNT(*) AS listings,
       CAST(AVG(f.price_per_night_eur) AS DECIMAL(10,2)) AS avg_price_night_eur
FROM gold.FactListing f JOIN gold.DimLocationBand lb ON lb.location_band_sk=f.location_band_sk
GROUP BY lb.dist_band, lb.metro_band ORDER BY lb.dist_band, lb.metro_band;
GO

/* BQ-08 City GDP vs price (Eurostat; London via World Bank). */
SELECT city, eurostat_gdp_per_capita_2021, wb_gdp_per_capita_usd_2021,
       avg_price_per_night_eur
FROM gold.vw_city_summary ORDER BY avg_price_per_night_eur DESC;
GO

/* BQ-09 Historical vs current directional comparison (EUR vs EGP, no delta). */
SELECT * FROM gold.vw_historical_vs_current_city_price ORDER BY city;
GO

/* BQ-10 Row-count audit (pipeline page). */
SELECT * FROM gold.vw_row_count_audit;
GO
