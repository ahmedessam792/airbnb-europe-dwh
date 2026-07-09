/* ============================================================================
   16_dim_current_sample_snapshot.sql  —  Phase 5 Gold / Phase 4C
   Honest provenance dimension for the CURRENT Airbnb sample (1 row for the
   Phase 4C full run). Analogous to DimDatasetSnapshot but for the current-market
   side. Used by FactCurrentMarketSample. CREATE only. Idempotent.

   Documents the natural site page ceiling (Airbnb removed 'Next' after page 15
   per city) and that the canonical collector is Playwright + BeautifulSoup,
   with Selenium v2 retained as a fallback.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimCurrentSampleSnapshot', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimCurrentSampleSnapshot (
        current_sample_snapshot_sk  INT           NOT NULL,
        scrape_date                 DATE          NOT NULL,
        check_in_date               DATE          NOT NULL,
        check_out_date              DATE          NOT NULL,
        guests                      TINYINT       NOT NULL,
        nights                      TINYINT       NOT NULL,
        currency                    CHAR(3)       NOT NULL,
        source_name                 NVARCHAR(50)  NOT NULL,
        scrape_method               NVARCHAR(60)  NOT NULL,
        collector_name              NVARCHAR(50)  NOT NULL,
        sample_version              NVARCHAR(50)  NOT NULL,
        pages_per_city_limit        SMALLINT      NOT NULL,
        natural_site_page_ceiling   SMALLINT      NOT NULL,
        notes                       NVARCHAR(400) NULL,
        CONSTRAINT PK_DimCurrentSampleSnapshot PRIMARY KEY (current_sample_snapshot_sk)
    );
    PRINT 'Created gold.DimCurrentSampleSnapshot.';
END
ELSE
    PRINT 'gold.DimCurrentSampleSnapshot already exists — no action.';
GO
