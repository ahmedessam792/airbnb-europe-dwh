/* ============================================================================
   42_city_context_view.sql  —  Phase 5 Gold (revised in Phase 4E)
   Additive, read-only view over gold.DimCity. It NEVER changes DimCity data or
   DDL and NEVER cross-fills a source-specific column with another source's
   value (A-016). It only exposes gap-friendly *display* fields whose source and
   currency are always stated, so dashboards don't break on honest NULLs.
   CREATE OR ALTER = idempotent.

   GDP display fallback : Eurostat regional (EUR/inhabitant, NUTS-2) preferred;
                          else World Bank country (USD). Units differ — the
                          *_currency column must always be read alongside.
   Current price signal : Inside Airbnb median preferred — in the city's LOCAL
                          currency (A-011), read ia_price_currency. Where IA has
                          no price (Paris, A-013), falls back to OUR OWN Phase 4D
                          Airbnb EUR sample (per-city median price/night, EUR) —
                          a second, fully labeled source, never written back to
                          any ia_* column. Approved 2026-07-05.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

CREATE OR ALTER VIEW gold.vw_city_context
AS
WITH eur_sample AS (
    -- Per-city median EUR price/night from the canonical Phase 4D sample
    SELECT DISTINCT
        f.city_sk,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price_per_night)
            OVER (PARTITION BY f.city_sk) AS median_price_per_night_eur,
        COUNT(*) OVER (PARTITION BY f.city_sk) AS sample_size
    FROM gold.FactCurrentMarketSampleEur f
)
SELECT
    c.city,
    c.country,

    -- GDP per capita, best available with disclosed source + currency
    COALESCE(c.eurostat_gdp_per_capita_2021, c.wb_gdp_per_capita_usd_2021)
        AS gdp_per_capita_display_value,
    CASE
        WHEN c.eurostat_gdp_per_capita_2021 IS NOT NULL THEN N'Eurostat NUTS2 2021'
        WHEN c.wb_gdp_per_capita_usd_2021  IS NOT NULL THEN N'World Bank country 2021'
        ELSE N'unavailable'
    END AS gdp_per_capita_display_source,
    CASE
        WHEN c.eurostat_gdp_per_capita_2021 IS NOT NULL THEN N'EUR'   -- per inhabitant, NUTS-2
        WHEN c.wb_gdp_per_capita_usd_2021  IS NOT NULL THEN N'USD'    -- per capita, country
        ELSE NULL
    END AS gdp_per_capita_display_currency,

    -- Current price signal: IA local-currency median preferred, else our own
    -- Phase 4D EUR sample median — source + currency always disclosed
    COALESCE(c.ia_median_price_current_local, e.median_price_per_night_eur)
        AS current_price_signal_value,
    CASE
        WHEN c.ia_median_price_current_local IS NOT NULL THEN N'Inside Airbnb current'
        WHEN e.median_price_per_night_eur    IS NOT NULL THEN N'airbnb_playwright_eur_2026-07-04'
        ELSE N'unavailable'
    END AS current_price_signal_source,
    CASE
        WHEN c.ia_median_price_current_local IS NOT NULL THEN c.ia_price_currency
        WHEN e.median_price_per_night_eur    IS NOT NULL THEN N'EUR'
        ELSE NULL
    END AS current_price_signal_currency,

    -- Wikidata city context (A-018): fetched "today", not 2021
    c.wiki_city_population,
    c.wiki_city_area_km2,
    c.wiki_population_density,
    c.wiki_data_qid,
    c.wiki_fetch_date
FROM gold.DimCity c
LEFT JOIN eur_sample e ON e.city_sk = c.city_sk;
GO

PRINT 'gold.vw_city_context ready.';
GO
