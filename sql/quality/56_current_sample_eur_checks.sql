/* ============================================================================
   56_current_sample_eur_checks.sql  —  Phase 5-EUR / Phase 4D quality
   Checks for gold.FactCurrentMarketSampleEur, plus re-assertion of the EGP and
   historical invariants so an additive EUR load provably left them untouched.
   Read-only. Each row prints PASS/FAIL.

   Row count is documented-expected (2,752) but WARN-not-fail: a future re-scrape
   can legitimately differ. The hard invariants are the EGP fact (2,685) and
   FactListing (51,707) staying unchanged.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN ok = 1 THEN 'PASS' ELSE severity END AS result,
       detail
FROM (
    SELECT 'EUR fact row count > 0' AS check_name,
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur) > 0 THEN 1 ELSE 0 END AS ok,
           'FAIL' AS severity,
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur)) AS detail
    UNION ALL
    SELECT 'EUR fact ~ 2752 (documented expected)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur) = 2752 THEN 1 ELSE 0 END,
           'WARN',
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur),
                  ' (WARN only — re-scrape may differ)')
    UNION ALL
    SELECT 'EUR fact = silver.airbnb_current_sample_eur',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur)
                   = (SELECT COUNT(*) FROM silver.airbnb_current_sample_eur) THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('fact=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur),
                  ' silver=', (SELECT COUNT(*) FROM silver.airbnb_current_sample_eur))
    UNION ALL
    SELECT 'EUR fact has 10 distinct cities',
           CASE WHEN (SELECT COUNT(DISTINCT city_sk) FROM gold.FactCurrentMarketSampleEur) = 10 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('cities=', (SELECT COUNT(DISTINCT city_sk) FROM gold.FactCurrentMarketSampleEur))
    UNION ALL
    SELECT 'EUR currency for all rows',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur WHERE currency <> 'EUR') = 0 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('non_eur=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur WHERE currency <> 'EUR'))
    UNION ALL
    SELECT 'EUR current_price all not null',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur WHERE current_price IS NULL) = 0 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('nulls=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur WHERE current_price IS NULL))
    UNION ALL
    SELECT 'EUR no orphan FKs (city/room/snapshot)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur f
                      LEFT JOIN gold.DimCity c ON c.city_sk=f.city_sk
                      LEFT JOIN gold.DimRoomType rt ON rt.room_type_sk=f.room_type_sk
                      LEFT JOIN gold.DimCurrentSampleSnapshot s ON s.current_sample_snapshot_sk=f.current_sample_snapshot_sk
                      WHERE c.city_sk IS NULL OR rt.room_type_sk IS NULL OR s.current_sample_snapshot_sk IS NULL) = 0
                THEN 1 ELSE 0 END,
           'FAIL', 'orphans across DimCity/DimRoomType/DimCurrentSampleSnapshot'
    UNION ALL
    SELECT 'EUR no dup url_hash within city',
           CASE WHEN (SELECT COUNT(*) FROM (
                        SELECT city_sk, source_url_hash FROM gold.FactCurrentMarketSampleEur
                        WHERE source_url_hash IS NOT NULL
                        GROUP BY city_sk, source_url_hash HAVING COUNT(*)>1) d) = 0 THEN 1 ELSE 0 END,
           'FAIL', 'see 53_duplicate_check pattern'
    UNION ALL
    SELECT 'snapshot dim has EGP(1) + EUR(2) rows',
           CASE WHEN EXISTS (SELECT 1 FROM gold.DimCurrentSampleSnapshot WHERE current_sample_snapshot_sk=1 AND currency='EGP')
                 AND EXISTS (SELECT 1 FROM gold.DimCurrentSampleSnapshot WHERE current_sample_snapshot_sk=2 AND currency='EUR')
                THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('snapshot_rows=', (SELECT COUNT(*) FROM gold.DimCurrentSampleSnapshot))
    -- Additive-safety: EGP + historical invariants must be UNCHANGED
    UNION ALL
    SELECT 'EGP fact still exactly 2685 (unchanged)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample) = 2685 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample))
    UNION ALL
    SELECT 'EGP fact currency still EGP only',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency <> 'EGP') = 0 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('non_egp=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample WHERE currency <> 'EGP'))
    UNION ALL
    SELECT 'FactListing still 51707 (unchanged)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing) = 51707 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('actual=', (SELECT COUNT(*) FROM gold.FactListing))
    UNION ALL
    SELECT 'historical real_sum min/max unchanged',
           CASE WHEN (SELECT MIN(real_sum) FROM gold.FactListing) = 34.78
                 AND (SELECT MAX(real_sum) FROM gold.FactListing) = 18545.45 THEN 1 ELSE 0 END,
           'FAIL',
           CONCAT('min=', (SELECT MIN(real_sum) FROM gold.FactListing),
                  ' max=', (SELECT MAX(real_sum) FROM gold.FactListing))
) q
ORDER BY check_name;
GO
