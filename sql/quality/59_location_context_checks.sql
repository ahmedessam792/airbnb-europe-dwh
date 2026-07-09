/* ============================================================================
   59_location_context_checks.sql  —  Phase 4G-b quality
   Verifies gold.ListingLocationContext (current IA location-context aggregates,
   1:1 with FactListing — A-022) AND re-asserts the historical invariants.
   The 172 insufficient-neighbor rows are the documented-expected honest gap
   (docs/ia_location_context.md); Paris price NULLs propagate A-013.
   Read-only. Every row prints PASS or FAIL.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN ok = 1 THEN 'PASS' ELSE 'FAIL' END AS result,
       detail
FROM (
    -- 1. Row count = 51,707
    SELECT 'context rows = 51707' AS check_name,
           CASE WHEN (SELECT COUNT(*) FROM gold.ListingLocationContext) = 51707
                THEN 1 ELSE 0 END AS ok,
           CONCAT('rows=', (SELECT COUNT(*) FROM gold.ListingLocationContext)) AS detail

    -- 2. True 1:1 with FactListing (no missing, no extra keys)
    UNION ALL SELECT '1:1 with FactListing (0 missing, 0 extra)',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.FactListing f
                                 LEFT JOIN gold.ListingLocationContext x
                                        ON x.listing_sk = f.listing_sk
                                 WHERE x.listing_sk IS NULL)
                 AND NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext x
                                 LEFT JOIN gold.FactListing f
                                        ON f.listing_sk = x.listing_sk
                                 WHERE f.listing_sk IS NULL)
                THEN 1 ELSE 0 END,
           'every listing_sk matched in both directions'

    -- 3. Rating within 0-5 where present
    UNION ALL SELECT 'median rating in [0,5]',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_median_rating_current NOT BETWEEN 0 AND 5)
                THEN 1 ELSE 0 END,
           CONCAT('out-of-range=', (SELECT COUNT(*) FROM gold.ListingLocationContext
                                    WHERE ia_context_median_rating_current NOT BETWEEN 0 AND 5))

    -- 4. Shares within 0-1 where present
    UNION ALL SELECT 'superhost/entire-home shares in [0,1]',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_superhost_share_current   NOT BETWEEN 0 AND 1
                                    OR ia_context_entire_home_share_current NOT BETWEEN 0 AND 1)
                THEN 1 ELSE 0 END,
           'no share outside [0,1]'

    -- 5. Radius domain {300,500,1000} where present
    UNION ALL SELECT 'radius domain {300,500,1000}',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_radius_m IS NOT NULL
                                   AND ia_context_radius_m NOT IN (300, 500, 1000))
                THEN 1 ELSE 0 END,
           'no unexpected radius tier'

    -- 6. Radius NULL exactly where status = insufficient_neighbors (documented: 172)
    UNION ALL SELECT 'radius NULL <=> status insufficient (expected 172)',
           CASE WHEN NOT EXISTS (
                    SELECT 1 FROM gold.ListingLocationContext
                    WHERE (CASE WHEN ia_context_radius_m IS NULL THEN 1 ELSE 0 END)
                       <> (CASE WHEN ia_context_coverage_status = 'insufficient_neighbors'
                                THEN 1 ELSE 0 END)
                )
                 AND (SELECT COUNT(*) FROM gold.ListingLocationContext
                      WHERE ia_context_coverage_status = 'insufficient_neighbors') = 172
                THEN 1 ELSE 0 END,
           CONCAT('insufficient rows=',
                  (SELECT COUNT(*) FROM gold.ListingLocationContext
                   WHERE ia_context_coverage_status = 'insufficient_neighbors'))

    -- 7. Coverage-status domain (4 allowed values)
    UNION ALL SELECT 'coverage status domain',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_coverage_status NOT IN
                                       ('ok_300m','ok_500m','ok_1000m','insufficient_neighbors'))
                THEN 1 ELSE 0 END,
           'only ok_300m/ok_500m/ok_1000m/insufficient_neighbors'

    -- 8. Currency domain + currency present iff price present (A-011 companion)
    UNION ALL SELECT 'currency {EUR,GBP,HUF} and currency <=> price',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_price_currency IS NOT NULL
                                   AND ia_context_price_currency NOT IN ('EUR','GBP','HUF'))
                 AND NOT EXISTS (
                    SELECT 1 FROM gold.ListingLocationContext
                    WHERE (CASE WHEN ia_context_price_currency IS NULL THEN 1 ELSE 0 END)
                       <> (CASE WHEN ia_context_median_price_local_current IS NULL
                                THEN 1 ELSE 0 END)
                )
                THEN 1 ELSE 0 END,
           'currency is a row-consistent companion of the local price'

    -- 9. Paris: price, currency, and index all NULL (A-013 propagated, never filled)
    UNION ALL SELECT 'paris price/currency/index all NULL (A-013)',
           CASE WHEN NOT EXISTS (SELECT 1
                                 FROM gold.ListingLocationContext x
                                 JOIN gold.FactListing f ON f.listing_sk = x.listing_sk
                                 JOIN gold.DimCity c     ON c.city_sk    = f.city_sk
                                 WHERE c.city = 'paris'
                                   AND (x.ia_context_median_price_local_current IS NOT NULL
                                        OR x.ia_context_price_currency          IS NOT NULL
                                        OR x.ia_context_price_index_city_current IS NOT NULL))
                THEN 1 ELSE 0 END,
           'no cross-source fill of the Paris price gap'

    -- 10. Price index positive where present
    UNION ALL SELECT 'price index > 0 where present',
           CASE WHEN NOT EXISTS (SELECT 1 FROM gold.ListingLocationContext
                                 WHERE ia_context_price_index_city_current <= 0)
                THEN 1 ELSE 0 END,
           CONCAT('non-positive=', (SELECT COUNT(*) FROM gold.ListingLocationContext
                                    WHERE ia_context_price_index_city_current <= 0))

    -- 11. Historical invariants untouched (FactListing + real_sum)
    UNION ALL SELECT 'FactListing = 51707 with real_sum 34.78 / 18545.45',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing) = 51707
                 AND (SELECT MIN(real_sum) FROM gold.FactListing) = 34.78
                 AND (SELECT MAX(real_sum) FROM gold.FactListing) = 18545.45
                THEN 1 ELSE 0 END,
           CONCAT('rows=', (SELECT COUNT(*) FROM gold.FactListing),
                  ' min=', (SELECT MIN(real_sum) FROM gold.FactListing),
                  ' max=', (SELECT MAX(real_sum) FROM gold.FactListing))

    -- 12. Current-sample facts unchanged (EGP audit + EUR canonical)
    UNION ALL SELECT 'current samples unchanged (EGP 2685, EUR 10 cities EUR-only)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample) = 2685
                 AND (SELECT COUNT(DISTINCT city_sk) FROM gold.FactCurrentMarketSampleEur) = 10
                 AND NOT EXISTS (SELECT 1 FROM gold.FactCurrentMarketSampleEur
                                 WHERE currency <> 'EUR')
                THEN 1 ELSE 0 END,
           CONCAT('egp=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample),
                  ' eur=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSampleEur))
) AS checks
ORDER BY check_name;
GO
