/* ============================================================================
   40_gold_views.sql  —  Phase 5 Gold
   Power BI connection layer for the HISTORICAL star. Power BI connects to these
   views, never to the base tables directly. CREATE OR ALTER = idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

/* Wide, denormalised fact for flexible PBI modelling. */
CREATE OR ALTER VIEW gold.vw_fact_listing_full
AS
SELECT
    f.listing_sk,
    c.city, c.country, c.country_code, c.nuts_region_code,
    rt.room_type,
    hp.is_superhost, hp.is_multi_listing, hp.is_business, hp.profile_label,
    dt.day_type,
    lb.dist_band, lb.metro_band, lb.combined_label AS location_band,
    ds.snapshot_year,
    f.source_file, f.source_row_id,
    f.real_sum, f.price_per_night_eur, f.price_per_guest,
    f.price_per_guest_per_night, f.price_band,
    f.person_capacity, f.bedrooms, f.cleanliness_rating, f.guest_satisfaction_overall,
    f.dist_km, f.metro_dist_km,
    f.attr_index_norm, f.rest_index_norm, f.lat, f.lng,
    f.is_price_outlier_global, f.is_price_outlier_city,
    f.poi_restaurants_500m, f.poi_cafes_500m, f.poi_bars_500m,
    f.poi_transit_stops_500m, f.poi_attractions_1km, f.poi_museums_1km,
    f.poi_parks_1km, f.poi_density_score
FROM gold.FactListing f
JOIN gold.DimCity            c  ON c.city_sk          = f.city_sk
JOIN gold.DimRoomType        rt ON rt.room_type_sk    = f.room_type_sk
JOIN gold.DimHostProfile     hp ON hp.host_profile_sk = f.host_profile_sk
JOIN gold.DimDayType         dt ON dt.day_type_sk     = f.day_type_sk
JOIN gold.DimLocationBand    lb ON lb.location_band_sk= f.location_band_sk
JOIN gold.DimDatasetSnapshot ds ON ds.snapshot_sk     = f.snapshot_sk;
GO

/* Per-city historical summary (EUR). */
CREATE OR ALTER VIEW gold.vw_city_summary
AS
SELECT
    c.city, c.country,
    COUNT(*)                                        AS listing_count,
    CAST(AVG(f.real_sum)             AS DECIMAL(10,2)) AS avg_real_sum_eur,
    CAST(AVG(f.price_per_night_eur)  AS DECIMAL(10,2)) AS avg_price_per_night_eur,
    CAST(AVG(CAST(f.guest_satisfaction_overall AS FLOAT)) AS DECIMAL(6,2)) AS avg_satisfaction,
    CAST(AVG(f.poi_density_score)    AS DECIMAL(6,4))  AS avg_poi_density_score,
    SUM(CAST(f.is_price_outlier_global AS INT))     AS outlier_count_global,
    c.eurostat_gdp_per_capita_2021,
    c.wb_gdp_per_capita_usd_2021
FROM gold.FactListing f
JOIN gold.DimCity c ON c.city_sk = f.city_sk
GROUP BY c.city, c.country, c.eurostat_gdp_per_capita_2021, c.wb_gdp_per_capita_usd_2021;
GO

/* Bronze->Silver->Gold row-count reconciliation surface for the pipeline page. */
CREATE OR ALTER VIEW gold.vw_row_count_audit
AS
SELECT 'silver.listings_enriched'  AS layer_object,
       (SELECT COUNT(*) FROM silver.listings_enriched)        AS row_count,
       51707                                                  AS expected_row_count
UNION ALL
SELECT 'gold.FactListing',
       (SELECT COUNT(*) FROM gold.FactListing),               51707
UNION ALL
SELECT 'silver.airbnb_current_sample',
       (SELECT COUNT(*) FROM silver.airbnb_current_sample),   2685
UNION ALL
SELECT 'gold.FactCurrentMarketSample',
       (SELECT COUNT(*) FROM gold.FactCurrentMarketSample),   2685;
GO

PRINT 'Historical Gold views ready.';
GO
