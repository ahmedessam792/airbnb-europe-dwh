/* ============================================================================
   20_fact_listing.sql  —  Phase 5 Gold
   HISTORICAL fact: one row per Kaggle 2021 listing observation (51,707 rows).
   real_sum is preserved verbatim (EUR total, 2 guests / 2 nights). Current
   Airbnb prices are NEVER merged here. Surrogate + foreign keys are INT,
   assigned deterministically by the Python loader.
   CREATE only (FK constraints included). Idempotent.

   price_band is a degenerate dimension (kept flat on the fact); dist_band and
   metro_band are modelled via DimLocationBand.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.FactListing', N'U') IS NULL
BEGIN
    CREATE TABLE gold.FactListing (
        listing_sk                 INT           NOT NULL,
        -- foreign keys
        city_sk                    INT           NOT NULL,
        room_type_sk               INT           NOT NULL,
        host_profile_sk            INT           NOT NULL,
        day_type_sk                INT           NOT NULL,
        location_band_sk           INT           NOT NULL,
        snapshot_sk                INT           NOT NULL,
        -- lineage
        source_file                NVARCHAR(150) NOT NULL,
        source_row_id              INT           NOT NULL,
        -- prices (EUR); real_sum unchanged from source
        real_sum                   DECIMAL(10,2) NOT NULL,
        price_per_night_eur        DECIMAL(10,2) NOT NULL,
        price_per_guest            DECIMAL(10,2) NOT NULL,
        price_per_guest_per_night  DECIMAL(10,2) NOT NULL,
        price_band                 NVARCHAR(50)  NOT NULL,   -- degenerate dim
        -- listing attributes
        person_capacity            TINYINT       NOT NULL,
        bedrooms                   TINYINT       NOT NULL,
        cleanliness_rating         DECIMAL(4,1)  NULL,
        guest_satisfaction_overall SMALLINT      NULL,
        dist_km                    DECIMAL(7,4)  NOT NULL,
        metro_dist_km              DECIMAL(7,4)  NOT NULL,
        attr_index                 DECIMAL(12,4) NULL,
        attr_index_norm            DECIMAL(9,4)  NULL,
        rest_index                 DECIMAL(12,4) NULL,
        rest_index_norm            DECIMAL(9,4)  NULL,
        lat                        DECIMAL(11,6) NOT NULL,
        lng                        DECIMAL(11,6) NOT NULL,
        is_price_outlier_global    BIT           NOT NULL,
        is_price_outlier_city      BIT           NOT NULL,
        -- OSM POI features
        poi_restaurants_500m       INT           NOT NULL,
        poi_cafes_500m             INT           NOT NULL,
        poi_bars_500m              INT           NOT NULL,
        poi_transit_stops_500m     INT           NOT NULL,
        poi_attractions_1km        INT           NOT NULL,
        poi_museums_1km            INT           NOT NULL,
        poi_parks_1km              INT           NOT NULL,
        poi_density_score          DECIMAL(9,6)  NOT NULL,
        CONSTRAINT PK_FactListing PRIMARY KEY (listing_sk),
        CONSTRAINT FK_FactListing_City
            FOREIGN KEY (city_sk)          REFERENCES gold.DimCity(city_sk),
        CONSTRAINT FK_FactListing_RoomType
            FOREIGN KEY (room_type_sk)     REFERENCES gold.DimRoomType(room_type_sk),
        CONSTRAINT FK_FactListing_HostProfile
            FOREIGN KEY (host_profile_sk)  REFERENCES gold.DimHostProfile(host_profile_sk),
        CONSTRAINT FK_FactListing_DayType
            FOREIGN KEY (day_type_sk)      REFERENCES gold.DimDayType(day_type_sk),
        CONSTRAINT FK_FactListing_LocationBand
            FOREIGN KEY (location_band_sk) REFERENCES gold.DimLocationBand(location_band_sk),
        CONSTRAINT FK_FactListing_Snapshot
            FOREIGN KEY (snapshot_sk)      REFERENCES gold.DimDatasetSnapshot(snapshot_sk)
    );
    PRINT 'Created gold.FactListing.';
END
ELSE
    PRINT 'gold.FactListing already exists — no action.';
GO

/* Non-clustered indexes on the FK and high-filter columns. */
IF OBJECT_ID(N'gold.FactListing', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_FactListing_city')
BEGIN
    CREATE NONCLUSTERED INDEX IX_FactListing_city          ON gold.FactListing(city_sk);
    CREATE NONCLUSTERED INDEX IX_FactListing_room_type     ON gold.FactListing(room_type_sk);
    CREATE NONCLUSTERED INDEX IX_FactListing_day_type      ON gold.FactListing(day_type_sk);
    CREATE NONCLUSTERED INDEX IX_FactListing_location_band ON gold.FactListing(location_band_sk);
    CREATE NONCLUSTERED INDEX IX_FactListing_real_sum      ON gold.FactListing(real_sum);
    PRINT 'Created FactListing indexes.';
END
GO
