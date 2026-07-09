/* ============================================================================
   53_duplicate_check.sql  —  Phase 5 quality
   Duplicate-row guarantees for both facts. Read-only.
     FactListing            : no duplicate (source_file, source_row_id) lineage pair.
     FactCurrentMarketSample: no duplicate source_url_hash WITHIN a city
                              (mirrors the Python dedup invariant).
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN dup_groups = 0 THEN 'PASS' ELSE 'FAIL' END AS result,
       CONCAT('duplicate_groups=', dup_groups) AS detail
FROM (
    SELECT 'FactListing lineage unique' AS check_name,
           (SELECT COUNT(*) FROM (
                SELECT source_file, source_row_id
                FROM gold.FactListing
                GROUP BY source_file, source_row_id
                HAVING COUNT(*) > 1) d) AS dup_groups
    UNION ALL
    SELECT 'FactCurrentMarketSample url_hash unique within city',
           (SELECT COUNT(*) FROM (
                SELECT city_sk, source_url_hash
                FROM gold.FactCurrentMarketSample
                WHERE source_url_hash IS NOT NULL
                GROUP BY city_sk, source_url_hash
                HAVING COUNT(*) > 1) d)
) q
ORDER BY check_name;
GO
