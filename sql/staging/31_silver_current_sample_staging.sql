/* ============================================================================
   31_silver_current_sample_staging.sql  —  Phase 5 / Phase 4C
   Staging table mirroring the CANONICAL current sample parquet (16 columns):
     data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_full.parquet
   Loaded verbatim by src/airbnb_dwh/gold/load_current_sample.py.
   This is a SEPARATE current-market sample — never row-matched to the Kaggle
   historical listings. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'silver.airbnb_current_sample', N'U') IS NULL
BEGIN
    CREATE TABLE silver.airbnb_current_sample (
        city                NVARCHAR(50)   NOT NULL,
        room_type           NVARCHAR(50)   NULL,   -- mostly 'unknown'
        scrape_date         DATE           NOT NULL,
        check_in_date       DATE           NOT NULL,
        check_out_date      DATE           NOT NULL,
        guests              TINYINT        NOT NULL,
        current_price       DECIMAL(12,2)  NULL,    -- EGP (locale-served)
        currency            CHAR(3)        NULL,
        price_per_night     DECIMAL(12,2)  NULL,
        source_name         NVARCHAR(50)   NOT NULL,
        source_url_hash     CHAR(64)       NULL,
        listing_title_hash  CHAR(64)       NULL,
        sample_rank         SMALLINT       NULL,
        scrape_method       NVARCHAR(50)   NOT NULL,
        coverage_status     NVARCHAR(30)   NOT NULL,
        notes               NVARCHAR(200)  NULL
    );
    PRINT 'Created silver.airbnb_current_sample.';
END
ELSE
    PRINT 'silver.airbnb_current_sample already exists — no action.';
GO
