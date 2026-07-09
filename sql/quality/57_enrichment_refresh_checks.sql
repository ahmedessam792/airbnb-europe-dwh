/* ============================================================================
   57_enrichment_refresh_checks.sql  —  Phase 4E quality
   Verifies the enrichment refresh (Lisbon GDP via NUTS-2024 PT1A, Inside
   Airbnb Budapest coverage, IA local-currency correction, Wikidata context)
   AND re-asserts that the remaining NULLs are exactly the documented honest
   gaps (London Eurostat ×2, Paris IA price) — plus the historical invariants.
   Read-only.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN ok = 1 THEN 'PASS' ELSE 'FAIL' END AS result,
       detail
FROM (
    -- 1. Lisbon GDP fixed via NUTS-2024 PT1A (A-019)
    SELECT 'Lisbon eurostat GDP = 31600 (PT1A, A-019)' AS check_name,
           CASE WHEN (SELECT eurostat_gdp_per_capita_2021 FROM gold.DimCity
                      WHERE city = 'lisbon') = 31600 THEN 1 ELSE 0 END AS ok,
           CONCAT('value=', (SELECT eurostat_gdp_per_capita_2021
                             FROM gold.DimCity WHERE city = 'lisbon')) AS detail

    -- 2. Budapest Inside Airbnb columns now populated (A-008 update)
    UNION ALL SELECT 'Budapest ia_* populated (IA coverage since 2026-06)',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE city = 'budapest'
                        AND ia_listing_count_current      IS NOT NULL
                        AND ia_median_price_current_local IS NOT NULL
                        AND ia_entire_home_share          IS NOT NULL
                        AND ia_private_room_share         IS NOT NULL
                        AND ia_shared_room_share          IS NOT NULL) = 1
                THEN 1 ELSE 0 END,
           'all 5 ia_* columns non-null for budapest'

    -- 3. IA currency labels correct (A-011 correction)
    UNION ALL SELECT 'ia_price_currency: HUF budapest / GBP london / EUR x7 / NULL paris',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE (city = 'budapest' AND ia_price_currency = 'HUF')
                         OR (city = 'london'   AND ia_price_currency = 'GBP')
                         OR (city = 'paris'    AND ia_price_currency IS NULL
                             AND ia_median_price_current_local IS NULL)
                         OR (city NOT IN ('budapest','london','paris')
                             AND ia_price_currency = 'EUR')) = 10
                THEN 1 ELSE 0 END,
           CONCAT('cities matching expectation=',
                  (SELECT COUNT(*) FROM gold.DimCity
                   WHERE (city = 'budapest' AND ia_price_currency = 'HUF')
                      OR (city = 'london'   AND ia_price_currency = 'GBP')
                      OR (city = 'paris'    AND ia_price_currency IS NULL
                          AND ia_median_price_current_local IS NULL)
                      OR (city NOT IN ('budapest','london','paris')
                          AND ia_price_currency = 'EUR')))

    -- 4. Wikidata context populated for all 10 cities (A-018)
    UNION ALL SELECT 'wiki_* populated for all 10 cities',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE wiki_city_population    IS NOT NULL
                        AND wiki_city_area_km2      IS NOT NULL
                        AND wiki_population_density IS NOT NULL
                        AND wiki_data_qid           IS NOT NULL) = 10
                THEN 1 ELSE 0 END,
           CONCAT('cities with full wiki context=',
                  (SELECT COUNT(*) FROM gold.DimCity
                   WHERE wiki_city_population IS NOT NULL
                     AND wiki_city_area_km2 IS NOT NULL))

    -- 5. Honest gaps preserved: London Eurostat stays NULL (A-004)
    UNION ALL SELECT 'London eurostat_* still NULL (honest gap, A-004)',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE city = 'london'
                        AND eurostat_tourism_nights_2021 IS NULL
                        AND eurostat_gdp_per_capita_2021 IS NULL) = 1
                THEN 1 ELSE 0 END,
           'no cross-source fill applied'

    -- 6. Honest gaps preserved: only London misses Eurostat GDP now
    UNION ALL SELECT 'eurostat_gdp NULL only for london',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE eurostat_gdp_per_capita_2021 IS NULL) = 1
                 AND (SELECT city FROM gold.DimCity
                      WHERE eurostat_gdp_per_capita_2021 IS NULL) = 'london'
                THEN 1 ELSE 0 END,
           CONCAT('null cities=', (SELECT COUNT(*) FROM gold.DimCity
                                   WHERE eurostat_gdp_per_capita_2021 IS NULL))

    -- 7. Honest gaps preserved: only Paris misses the IA price now
    UNION ALL SELECT 'ia_median_price NULL only for paris (A-013)',
           CASE WHEN (SELECT COUNT(*) FROM gold.DimCity
                      WHERE ia_median_price_current_local IS NULL) = 1
                 AND (SELECT city FROM gold.DimCity
                      WHERE ia_median_price_current_local IS NULL) = 'paris'
                THEN 1 ELSE 0 END,
           CONCAT('null cities=', (SELECT COUNT(*) FROM gold.DimCity
                                   WHERE ia_median_price_current_local IS NULL))

    -- 8. Display view covers Paris via the labeled EUR-sample fallback
    UNION ALL SELECT 'vw_city_context price signal covers all 10 cities',
           CASE WHEN (SELECT COUNT(*) FROM gold.vw_city_context
                      WHERE current_price_signal_value IS NOT NULL
                        AND current_price_signal_source <> N'unavailable'
                        AND current_price_signal_currency IS NOT NULL) = 10
                THEN 1 ELSE 0 END,
           CONCAT('covered=', (SELECT COUNT(*) FROM gold.vw_city_context
                               WHERE current_price_signal_value IS NOT NULL))

    -- 9. Historical invariants unchanged
    UNION ALL SELECT 'FactListing = 51,707 (unchanged)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactListing) = 51707
                THEN 1 ELSE 0 END,
           CONCAT('rows=', (SELECT COUNT(*) FROM gold.FactListing))

    UNION ALL SELECT 'real_sum min/max = 34.78 / 18545.45 (unchanged)',
           CASE WHEN (SELECT MIN(real_sum) FROM gold.FactListing) = 34.78
                 AND (SELECT MAX(real_sum) FROM gold.FactListing) = 18545.45
                THEN 1 ELSE 0 END,
           CONCAT('min=', (SELECT MIN(real_sum) FROM gold.FactListing),
                  ' max=', (SELECT MAX(real_sum) FROM gold.FactListing))

    -- 10. Current-sample facts untouched by Phase 4E
    UNION ALL SELECT 'FactCurrentMarketSample (EGP) = 2,685 (unchanged)',
           CASE WHEN (SELECT COUNT(*) FROM gold.FactCurrentMarketSample) = 2685
                THEN 1 ELSE 0 END,
           CONCAT('rows=', (SELECT COUNT(*) FROM gold.FactCurrentMarketSample))
) q
ORDER BY check_name;
GO
