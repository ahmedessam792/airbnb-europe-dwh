/* ============================================================================
   30_silver_listings_staging.sql  —  Phase 5 (extended by Phase 4E and 4G-b)
   Staging table mirroring data/silver/listings_enriched.parquet (71 columns
   since Phase 4G-a2). Loaded verbatim by src/airbnb_dwh/gold/load_sqlserver.py
   so that Gold can be reconciled against the Silver row count (must stay 51,707).
   Idempotent: CREATE if missing, then column-level upgrades for older installs.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'silver.listings_enriched', N'U') IS NULL
BEGIN
    CREATE TABLE silver.listings_enriched (
        real_sum                                DECIMAL(10,2)  NOT NULL,
        room_type                               NVARCHAR(50)   NOT NULL,
        room_shared                             BIT            NOT NULL,
        room_private                            BIT            NOT NULL,
        person_capacity                         TINYINT        NOT NULL,
        host_is_superhost                       BIT            NOT NULL,
        multi                                   BIT            NOT NULL,
        biz                                     BIT            NOT NULL,
        cleanliness_rating                      DECIMAL(4,1)   NULL,
        guest_satisfaction_overall              SMALLINT       NULL,
        bedrooms                                TINYINT        NOT NULL,
        dist_km                                 DECIMAL(7,4)   NOT NULL,
        metro_dist_km                           DECIMAL(7,4)   NOT NULL,
        attr_index                              DECIMAL(12,4)  NULL,
        attr_index_norm                         DECIMAL(9,4)   NULL,
        rest_index                              DECIMAL(12,4)  NULL,
        rest_index_norm                         DECIMAL(9,4)   NULL,
        lng                                     DECIMAL(11,6)  NOT NULL,
        lat                                     DECIMAL(11,6)  NOT NULL,
        source_file                             NVARCHAR(150)  NOT NULL,
        source_row_id                           INT            NOT NULL,
        city                                    NVARCHAR(50)   NOT NULL,
        day_type                                NVARCHAR(20)   NOT NULL,
        snapshot_year                           SMALLINT       NOT NULL,
        -- tz-aware in the parquet (UTC); loaded as naive UTC so pyodbc binds it
        -- as a real datetime, not a truncated string. See load_sqlserver.py.
        ingestion_timestamp_utc                 DATETIME2(6)   NOT NULL,
        price_per_night_eur                     DECIMAL(10,2)  NOT NULL,
        price_per_guest                         DECIMAL(10,2)  NOT NULL,
        price_per_guest_per_night               DECIMAL(10,2)  NOT NULL,
        is_price_outlier_global                 BIT            NOT NULL,
        is_price_outlier_city                   BIT            NOT NULL,
        price_band                              NVARCHAR(50)   NOT NULL,
        dist_band                               NVARCHAR(50)   NOT NULL,
        metro_band                              NVARCHAR(50)   NOT NULL,
        poi_restaurants_500m                    INT            NOT NULL,
        poi_cafes_500m                          INT            NOT NULL,
        poi_bars_500m                           INT            NOT NULL,
        poi_transit_stops_500m                  INT            NOT NULL,
        poi_attractions_1km                     INT            NOT NULL,
        poi_museums_1km                         INT            NOT NULL,
        poi_parks_1km                           INT            NOT NULL,
        poi_density_score                       DECIMAL(9,6)   NOT NULL,
        eurostat_tourism_nights_2021            BIGINT         NULL,
        eurostat_gdp_per_capita_2021            INT            NULL,
        wb_gdp_per_capita_usd_2021              DECIMAL(12,2)  NULL,
        wb_tourism_arrivals_2019                BIGINT         NULL,
        wb_cpi_2021                             DECIMAL(9,4)   NULL,
        insideairbnb_listing_count_current      INT            NULL,
        insideairbnb_median_price_current       DECIMAL(10,2)  NULL,
        insideairbnb_entire_home_share_current  DECIMAL(6,4)   NULL,
        insideairbnb_private_room_share_current DECIMAL(6,4)   NULL,
        insideairbnb_shared_room_share_current  DECIMAL(6,4)   NULL,
        -- Phase 4E: Wikidata city context (float64 in the parquet; A-018)
        wiki_city_population                    FLOAT          NULL,
        wiki_city_area_km2                      FLOAT          NULL,
        wiki_population_density                 FLOAT          NULL,
        wiki_data_qid                           NVARCHAR(20)   NULL,
        wiki_fetch_date                         DATE           NULL,
        -- Phase 4G-a2: IA location context — current-market radius aggregates
        -- around the row's coordinates; context, never a listing match (A-022)
        ia_context_listing_count                INT            NULL,
        ia_context_nearest_listing_m            DECIMAL(10,2)  NULL,
        ia_context_radius_m                     SMALLINT       NULL,
        ia_context_coverage_status              NVARCHAR(30)   NULL,
        ia_context_median_rating_current        DECIMAL(4,2)   NULL,
        ia_context_median_review_count_current  DECIMAL(8,1)   NULL,
        ia_context_superhost_share_current      DECIMAL(5,4)   NULL,
        ia_context_entire_home_share_current    DECIMAL(5,4)   NULL,
        ia_context_median_price_local_current   DECIMAL(12,2)  NULL,
        ia_context_price_currency               CHAR(3)        NULL,
        ia_context_price_index_city_current     DECIMAL(8,4)   NULL,
        ia_context_median_availability_365_current DECIMAL(6,1) NULL,
        ia_context_median_min_nights_current    DECIMAL(6,1)   NULL,
        ia_context_median_amenity_count_current DECIMAL(6,1)   NULL,
        ia_context_neighbourhood                NVARCHAR(100)  NULL
    );
    PRINT 'Created silver.listings_enriched.';
END
ELSE
    PRINT 'silver.listings_enriched already exists — checking Phase 4E upgrade.';
GO

/* ---- Phase 4E upgrade for pre-existing installs (idempotent) ------------- */
IF COL_LENGTH(N'silver.listings_enriched', N'wiki_city_population') IS NULL
BEGIN
    ALTER TABLE silver.listings_enriched ADD
        wiki_city_population     FLOAT         NULL,
        wiki_city_area_km2       FLOAT         NULL,
        wiki_population_density  FLOAT         NULL,
        wiki_data_qid            NVARCHAR(20)  NULL,
        wiki_fetch_date          DATE          NULL;
    PRINT 'Added wiki_* columns to silver.listings_enriched.';
END
ELSE
    PRINT 'silver.listings_enriched Phase 4E columns already present — no action.';
GO

/* ---- Phase 4G-b upgrade for pre-existing installs (idempotent) ------------
   15 ia_context_* columns (Phase 4G-a2 Silver schema, 56 -> 71). All NULL-able:
   the loader clears and reloads staging verbatim on every --load run.        */
IF COL_LENGTH(N'silver.listings_enriched', N'ia_context_listing_count') IS NULL
BEGIN
    ALTER TABLE silver.listings_enriched ADD
        ia_context_listing_count                INT            NULL,
        ia_context_nearest_listing_m            DECIMAL(10,2)  NULL,
        ia_context_radius_m                     SMALLINT       NULL,
        ia_context_coverage_status              NVARCHAR(30)   NULL,
        ia_context_median_rating_current        DECIMAL(4,2)   NULL,
        ia_context_median_review_count_current  DECIMAL(8,1)   NULL,
        ia_context_superhost_share_current      DECIMAL(5,4)   NULL,
        ia_context_entire_home_share_current    DECIMAL(5,4)   NULL,
        ia_context_median_price_local_current   DECIMAL(12,2)  NULL,
        ia_context_price_currency               CHAR(3)        NULL,
        ia_context_price_index_city_current     DECIMAL(8,4)   NULL,
        ia_context_median_availability_365_current DECIMAL(6,1) NULL,
        ia_context_median_min_nights_current    DECIMAL(6,1)   NULL,
        ia_context_median_amenity_count_current DECIMAL(6,1)   NULL,
        ia_context_neighbourhood                NVARCHAR(100)  NULL;
    PRINT 'Added ia_context_* columns to silver.listings_enriched (Phase 4G-b).';
END
ELSE
    PRINT 'silver.listings_enriched Phase 4G-b columns already present — no action.';
GO
