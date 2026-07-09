/* ============================================================================
   55_current_sample_checks.sql  —  Phase 5 / Phase 4C quality
   Dedicated checks for FactCurrentMarketSample, plus a re-assertion of the
   historical invariants so a Gold rebuild proves BOTH facts independently.
   Read-only.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN ok = 1 THEN 'PASS' ELSE 'FAIL' END AS result,
       detail
FROM (
    SELECT 'current sample row count = 2685' AS check_name,
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample) = 2685 THEN 1 ELSE 0 END AS ok,
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample)) AS detail
    UNION ALL
    SELECT 'current sample has 10 distinct cities',
           CASE WHEN (SELECT COUNT(DISTINCT city_sk) FROM gold.FactCurrentMarketSample) = 10 THEN 1 ELSE 0 END,
           CONCAT('cities=', (SELECT COUNT(DISTINCT city_sk) FROM gold.FactCurrentMarketSample))
    UNION ALL
    SELECT 'current_price all not null',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE current_price IS NULL) = 0 THEN 1 ELSE 0 END,
           CONCAT('nulls=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE current_price IS NULL))
    UNION ALL
    SELECT 'currency all not null',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency IS NULL) = 0 THEN 1 ELSE 0 END,
           CONCAT('nulls=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency IS NULL))
    UNION ALL
    SELECT 'currency is EGP for all rows',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency <> 'EGP') = 0 THEN 1 ELSE 0 END,
           CONCAT('non_egp=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency <> 'EGP'))
    UNION ALL
    SELECT 'room_type unknown member exists and is used',
           CASE WHEN EXISTS (SELECT 1 FROM gold.DimRoomType WHERE room_type='unknown')
                 AND (SELECT COUNT(*) FROM gold.FactCurrentMarketSample f
                      JOIN gold.DimRoomType rt ON rt.room_type_sk=f.room_type_sk
                      WHERE rt.room_type='unknown') > 0 THEN 1 ELSE 0 END,
           CONCAT('unknown_rows=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample f
                      JOIN gold.DimRoomType rt ON rt.room_type_sk=f.room_type_sk
                      WHERE rt.room_type='unknown'))
    UNION ALL
    SELECT 'no duplicate url_hash within city',
           CASE WHEN (SELECT COUNT(*) FROM (
                        SELECT city_sk, source_url_hash FROM gold.FactCurrentMarketSample
                        WHERE source_url_hash IS NOT NULL
                        GROUP BY city_sk, source_url_hash HAVING COUNT(*)>1) d) = 0 THEN 1 ELSE 0 END,
           'see 53_duplicate_check for group detail'
    -- Historical invariants re-asserted alongside the current-sample checks
    UNION ALL
    SELECT 'historical FactListing still 51707',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing) = 51707 THEN 1 ELSE 0 END,
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactListing))
    UNION ALL
    SELECT 'historical real_sum min/max unchanged',
           CASE WHEN (SELECT MIN(real_sum) FROM gold.FactListing) = 34.78
                 AND (SELECT MAX(real_sum) FROM gold.FactListing) = 18545.45 THEN 1 ELSE 0 END,
           CONCAT('min=', (SELECT MIN(real_sum) FROM gold.FactListing),
                  ' max=', (SELECT MAX(real_sum) FROM gold.FactListing))
) q
ORDER BY check_name;
GO
