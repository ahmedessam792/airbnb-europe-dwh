/* ============================================================================
   22_fact_current_market_sample.sql  —  Phase 5 Gold / Phase 4C
   CURRENT-MARKET fact: one row per current Airbnb search-result observation
   (2,685 rows, Playwright full sample). Prices are EGP (locale-served).

   This fact shares ONLY DimCity and DimRoomType with FactListing. There is NO
   foreign key and NO join path to FactListing — the two facts are conformed-
   dimension siblings, never row-matched (A-014). CREATE only. Idempotent.

   page_number is nullable: the canonical aggregated parquet does not retain a
   per-row page attribution (the raw snapshots do, but the frozen 2,685-row
   parquet is not modified). Loaded as NULL and documented.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.FactCurrentMarketSample', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactCurrentMarketSample (
        current_sample_sk           INT           NOT NULL,
        -- foreign keys (conformed dims only)
        city_sk                     INT           NOT NULL,
        room_type_sk                INT           NOT NULL,
        current_sample_snapshot_sk  INT           NOT NULL,
        -- sample attributes
        sample_rank                 SMALLINT      NULL,
        page_number                 SMALLINT      NULL,   -- optional lineage/audit; may be NULL (not required by the model)
        scrape_date                 DATE          NOT NULL,
        check_in_date               DATE          NOT NULL,
        check_out_date              DATE          NOT NULL,
        guests                      TINYINT       NOT NULL,
        nights                      TINYINT       NOT NULL,
        -- prices (EGP)
        current_price               DECIMAL(12,2) NULL,
        currency                    CHAR(3)       NULL,
        price_per_night             DECIMAL(12,2) NULL,
        -- provenance / privacy
        source_name                 NVARCHAR(50)  NOT NULL,
        source_url_hash             CHAR(64)      NULL,
        listing_title_hash          CHAR(64)      NULL,
        scrape_method               NVARCHAR(60)  NOT NULL,
        coverage_status             NVARCHAR(30)  NOT NULL,
        notes                       NVARCHAR(200) NULL,
        CONSTRAINT PK_FactCurrentMarketSample PRIMARY KEY (current_sample_sk),
        CONSTRAINT FK_FactCurrent_City
            FOREIGN KEY (city_sk)      REFERENCES gold.DimCity(city_sk),
        CONSTRAINT FK_FactCurrent_RoomType
            FOREIGN KEY (room_type_sk) REFERENCES gold.DimRoomType(room_type_sk),
        CONSTRAINT FK_FactCurrent_Snapshot
            FOREIGN KEY (current_sample_snapshot_sk)
                REFERENCES gold.DimCurrentSampleSnapshot(current_sample_snapshot_sk)
    );
    PRINT 'Created gold.FactCurrentMarketSample.';
END
ELSE
    PRINT 'gold.FactCurrentMarketSample already exists — no action.';
GO

IF OBJECT_ID(N'gold.FactCurrentMarketSample', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_FactCurrent_city')
BEGIN
    CREATE NONCLUSTERED INDEX IX_FactCurrent_city      ON gold.FactCurrentMarketSample(city_sk);
    CREATE NONCLUSTERED INDEX IX_FactCurrent_room_type ON gold.FactCurrentMarketSample(room_type_sk);
    CREATE NONCLUSTERED INDEX IX_FactCurrent_price     ON gold.FactCurrentMarketSample(price_per_night);
    PRINT 'Created FactCurrentMarketSample indexes.';
END
GO
