/* ============================================================================
   50_row_count_reconciliation.sql  —  Phase 5 quality
   Silver -> Gold row-count reconciliation for BOTH facts. Read-only.
   Each row prints CHECK | PASS/FAIL | detail. Scan for any FAIL.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name, result, detail FROM (
    SELECT 'FactListing = 51707' AS check_name,
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing) = 51707 THEN 'PASS' ELSE 'FAIL' END AS result,
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactListing)) AS detail, 1 AS ord
    UNION ALL
    SELECT 'FactListing = silver.listings_enriched',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing)
                   = (SELECT COUNT(*) FROM silver.listings_enriched) THEN 'PASS' ELSE 'FAIL' END,
           CONCAT('fact=', (SELECT COUNT(*) FROM gold.FactListing),
                  ' silver=', (SELECT COUNT(*) FROM silver.listings_enriched)), 2
    UNION ALL
    SELECT 'FactCurrentMarketSample = 2685',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample) = 2685 THEN 'PASS' ELSE 'FAIL' END,
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample)), 3
    UNION ALL
    SELECT 'FactCurrentMarketSample = silver.airbnb_current_sample',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample)
                   = (SELECT COUNT(*) FROM silver.airbnb_current_sample) THEN 'PASS' ELSE 'FAIL' END,
           CONCAT('fact=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample),
                  ' silver=', (SELECT COUNT(*) FROM silver.airbnb_current_sample)), 4
) q
ORDER BY ord;
GO
