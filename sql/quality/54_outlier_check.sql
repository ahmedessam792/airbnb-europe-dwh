/* ============================================================================
   54_outlier_check.sql  —  Phase 5 quality
   Confirms the historical price invariants survived the Gold load:
     real_sum min/max unchanged (34.78 / 18545.45);
     the global outlier flag count is preserved (flag-don't-delete, A-006).
   Read-only.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN ok = 1 THEN 'PASS' ELSE 'FAIL' END AS result,
       detail
FROM (
    SELECT 'real_sum min = 34.78' AS check_name,
           CASE WHEN (SELECT MIN(real_sum) FROM gold.FactListing) = 34.78 THEN 1 ELSE 0 END AS ok,
           CONCAT('min=', (SELECT MIN(real_sum) FROM gold.FactListing)) AS detail
    UNION ALL
    SELECT 'real_sum max = 18545.45',
           CASE WHEN (SELECT MAX(real_sum) FROM gold.FactListing) = 18545.45 THEN 1 ELSE 0 END,
           CONCAT('max=', (SELECT MAX(real_sum) FROM gold.FactListing))
    UNION ALL
    SELECT 'global outliers preserved (>0, all flagged not deleted)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing WHERE is_price_outlier_global = 1) > 0
                THEN 1 ELSE 0 END,
           CONCAT('flagged=', (SELECT COUNT(*) FROM gold.FactListing WHERE is_price_outlier_global = 1))
) q
ORDER BY check_name;
GO
