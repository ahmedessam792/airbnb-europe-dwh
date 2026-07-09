/* ============================================================================
   44_listing_context_views.sql  —  Phase 4G-b
   Power BI / audit surface for the historical location context. CREATE OR
   ALTER = idempotent.

   HONESTY: values are CURRENT Inside Airbnb aggregates around the 2021
   listing's location (A-022) — never attributes of the historical listing.
   The COALESCE display column below is the documented NULL-display rule:
   a label for dashboards, never written back to the data. Numeric NULLs
   pass through untouched.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

/* Denormalised context + the historical prices it will be analysed against. */
CREATE OR ALTER VIEW gold.vw_listing_location_context
AS
SELECT
    ctx.listing_sk,
    c.city, c.country,
    f.price_per_night_eur, f.real_sum,           -- historical 2021 EUR (A-001)
    ctx.ia_context_listing_count,
    ctx.ia_context_radius_m,
    ctx.ia_context_coverage_status,
    ctx.ia_context_median_rating_current,
    ctx.ia_context_median_review_count_current,
    ctx.ia_context_superhost_share_current,
    ctx.ia_context_entire_home_share_current,
    ctx.ia_context_price_index_city_current,     -- unitless; the dashboard price signal
    ctx.ia_context_median_price_local_current,   -- LOCAL currency — read with the next column
    ctx.ia_context_price_currency,
    ctx.ia_context_median_availability_365_current,
    ctx.ia_context_median_min_nights_current,
    ctx.ia_context_median_amenity_count_current,
    ctx.ia_context_neighbourhood,
    COALESCE(ctx.ia_context_neighbourhood, N'unavailable')
        AS context_neighbourhood_display,        -- display-only NULL label
    ctx.ia_context_nearest_listing_m             -- transparency metric; PBI-hidden
FROM gold.ListingLocationContext ctx
JOIN gold.FactListing f ON f.listing_sk = ctx.listing_sk
JOIN gold.DimCity     c ON c.city_sk    = f.city_sk;
GO

/* City × coverage-status counts for the Data Quality / Audit page. */
CREATE OR ALTER VIEW gold.vw_context_coverage_audit
AS
SELECT
    c.city,
    ctx.ia_context_coverage_status,
    COUNT(*) AS row_count
FROM gold.ListingLocationContext ctx
JOIN gold.FactListing f ON f.listing_sk = ctx.listing_sk
JOIN gold.DimCity     c ON c.city_sk    = f.city_sk
GROUP BY c.city, ctx.ia_context_coverage_status;
GO

PRINT 'Listing location-context views ready.';
GO
