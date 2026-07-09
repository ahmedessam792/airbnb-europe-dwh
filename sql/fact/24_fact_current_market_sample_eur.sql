/* ============================================================================
   24_fact_current_market_sample_eur.sql  —  Phase 5-EUR / Phase 4D
   CURRENT-MARKET fact, EUR: one row per current Airbnb search-result observation
   collected with Airbnb display currency = EUR (Playwright EUR full sample).

   ADDITIVE and SEPARATE from gold.FactCurrentMarketSample (EGP): that table and
   its 2,685-row invariant are never touched. This EUR fact is the CANONICAL
   current-price source for the Power BI historical-vs-current comparison
   (currency-consistent with the Kaggle EUR historical prices).

   Shares ONLY DimCity + DimRoomType + DimCurrentSampleSnapshot. There is NO
   foreign key and NO join path to FactListing — city-level, directional only,
   no listing-level match (A-014/A-017). CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.FactCurrentMarketSampleEur', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactCurrentMarketSampleEur (
        current_sample_sk           INT           NOT NULL,
        -- foreign keys (conformed dims only)
        city_sk                     INT           NOT NULL,
        room_type_sk                INT           NOT NULL,
        current_sample_snapshot_sk  INT           NOT NULL,
        -- sample attributes
        sample_rank                 SMALLINT      NULL,
        page_number                 SMALLINT      NULL,   -- optional lineage/audit; may be NULL
        scrape_date                 DATE          NOT NULL,
        check_in_date               DATE          NOT NULL,
        check_out_date              DATE          NOT NULL,
        guests                      TINYINT       NOT NULL,
        nights                      TINYINT       NOT NULL,
        -- prices (EUR)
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
        CONSTRAINT PK_FactCurrentMarketSampleEur PRIMARY KEY (current_sample_sk),
        CONSTRAINT FK_FactCurrentEur_City
            FOREIGN KEY (city_sk)      REFERENCES gold.DimCity(city_sk),
        CONSTRAINT FK_FactCurrentEur_RoomType
            FOREIGN KEY (room_type_sk) REFERENCES gold.DimRoomType(room_type_sk),
        CONSTRAINT FK_FactCurrentEur_Snapshot
            FOREIGN KEY (current_sample_snapshot_sk)
                REFERENCES gold.DimCurrentSampleSnapshot(current_sample_snapshot_sk)
    );
    PRINT 'Created gold.FactCurrentMarketSampleEur.';
END
ELSE
    PRINT 'gold.FactCurrentMarketSampleEur already exists — no action.';
GO

IF OBJECT_ID(N'gold.FactCurrentMarketSampleEur', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_FactCurrentEur_city')
BEGIN
    CREATE NONCLUSTERED INDEX IX_FactCurrentEur_city      ON gold.FactCurrentMarketSampleEur(city_sk);
    CREATE NONCLUSTERED INDEX IX_FactCurrentEur_room_type ON gold.FactCurrentMarketSampleEur(room_type_sk);
    CREATE NONCLUSTERED INDEX IX_FactCurrentEur_price     ON gold.FactCurrentMarketSampleEur(price_per_night);
    PRINT 'Created gold.FactCurrentMarketSampleEur indexes.';
END
GO
