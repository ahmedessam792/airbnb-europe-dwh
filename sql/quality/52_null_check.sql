/* ============================================================================
   52_null_check.sql  —  Phase 5 quality
   Not-null guarantees on key columns of both facts. Read-only.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN bad = 0 THEN 'PASS' ELSE 'FAIL' END AS result,
       CONCAT('nulls=', bad) AS detail
FROM (
    SELECT 'FactListing.real_sum not null' AS check_name,
           (SELECT COUNT(*) FROM gold.FactListing WHERE real_sum IS NULL) AS bad
    UNION ALL SELECT 'FactListing.source_file not null',
           (SELECT COUNT(*) FROM gold.FactListing WHERE source_file IS NULL)
    UNION ALL SELECT 'FactListing all FKs not null',
           (SELECT COUNT(*) FROM gold.FactListing
            WHERE city_sk IS NULL OR room_type_sk IS NULL OR host_profile_sk IS NULL
               OR day_type_sk IS NULL OR location_band_sk IS NULL OR snapshot_sk IS NULL)
    UNION ALL SELECT 'FactCurrentMarketSample.current_price not null',
           (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE current_price IS NULL)
    UNION ALL SELECT 'FactCurrentMarketSample.currency not null',
           (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency IS NULL)
) q
ORDER BY check_name;
GO
