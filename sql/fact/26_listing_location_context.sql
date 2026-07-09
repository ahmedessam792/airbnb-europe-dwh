/* ============================================================================
   26_listing_location_context.sql  —  Phase 4G-b
   1:1 extension of gold.FactListing: CURRENT Inside Airbnb market aggregates
   around each historical (2021) listing's coordinates. listing_sk is both the
   PRIMARY KEY and the FOREIGN KEY to FactListing — true 1:1, enforced.

   HONESTY CONTRACT (A-022):
   - These are LOCATION-CONTEXT aggregates (tiered 300/500/1000 m radius, the
     tier used recorded per row), NOT attributes of the 2021 listing and NOT
     evidence of any same-listing match (Kaggle has no listing id; coordinates
     are Airbnb-approximate on both sides).
   - Numeric NULLs are honest gaps (172 insufficient-neighbor rows; Paris
     prices per A-013) — display labels live in views, never in this table.
   - ia_context_median_price_local_current is in the listing's LOCAL currency
     (A-011) — always read with ia_context_price_currency; dashboards use the
     unitless ia_context_price_index_city_current instead.
   - No relationship to the current-sample facts exists or is implied.

   FactListing itself is untouched — its validated 36-column shape and every
   quality check (50–57) remain byte-identical. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.ListingLocationContext', N'U') IS NULL
BEGIN
    CREATE TABLE gold.ListingLocationContext (
        listing_sk                                 INT           NOT NULL,
        ia_context_listing_count                   INT           NOT NULL,
        ia_context_nearest_listing_m               DECIMAL(10,2) NULL,
        ia_context_radius_m                        SMALLINT      NULL,   -- 300/500/1000; NULL = insufficient
        ia_context_coverage_status                 NVARCHAR(30)  NOT NULL,
        ia_context_median_rating_current           DECIMAL(4,2)  NULL,   -- 0-5
        ia_context_median_review_count_current     DECIMAL(8,1)  NULL,
        ia_context_superhost_share_current         DECIMAL(5,4)  NULL,   -- 0-1
        ia_context_entire_home_share_current       DECIMAL(5,4)  NULL,   -- 0-1
        ia_context_median_price_local_current      DECIMAL(12,2) NULL,   -- LOCAL currency (A-011); Paris NULL (A-013)
        ia_context_price_currency                  CHAR(3)       NULL,   -- present iff price present
        ia_context_price_index_city_current        DECIMAL(8,4)  NULL,   -- unitless; dashboard-safe price signal
        ia_context_median_availability_365_current DECIMAL(6,1)  NULL,
        ia_context_median_min_nights_current       DECIMAL(6,1)  NULL,
        ia_context_median_amenity_count_current    DECIMAL(6,1)  NULL,
        ia_context_neighbourhood                   NVARCHAR(100) NULL,   -- neighbor-inferred display text
        CONSTRAINT PK_ListingLocationContext PRIMARY KEY (listing_sk),
        CONSTRAINT FK_ListingLocationContext_Listing
            FOREIGN KEY (listing_sk) REFERENCES gold.FactListing(listing_sk)
    );
    PRINT 'Created gold.ListingLocationContext.';
END
ELSE
    PRINT 'gold.ListingLocationContext already exists — no action.';
GO
