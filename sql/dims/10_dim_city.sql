/* ============================================================================
   10_dim_city.sql  —  Phase 5 Gold (extended by Phase 4E)
   Conformed city dimension, shared by ALL fact tables. Enriched with the
   Phase 4 city-level external indicators + Phase 4E Wikidata context.
   Surrogate keys are deterministic INT values assigned by the Python loader
   (sorted by city) — no IDENTITY, so reloads are reproducible.
   Idempotent: CREATE if missing, then column-level upgrade for older installs.

   External-column provenance:
     eurostat_* : NUTS-2, 2021  (London NULL — post-Brexit, A-004;
                  Lisbon GDP via NUTS-2024 code PT1A Grande Lisboa, A-019)
     wb_*       : country-level (GDP/CPI 2021; arrivals 2019, A-012)
     ia_*       : Inside Airbnb current market signal, prices in LOCAL currency
                  (see ia_price_currency; A-011). Paris price NULL (A-013).
     wiki_*     : Wikidata city context (QID-pinned, fetched "today", A-018)
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimCity', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimCity (
        city_sk                        INT           NOT NULL,
        city                           NVARCHAR(50)  NOT NULL,
        country                        NVARCHAR(50)  NOT NULL,
        country_code                   CHAR(2)       NOT NULL,
        nuts_region_code               NVARCHAR(10)  NOT NULL,
        city_lat                       DECIMAL(11,6) NOT NULL,
        city_lng                       DECIMAL(11,6) NOT NULL,
        eurostat_tourism_nights_2021   BIGINT        NULL,
        eurostat_gdp_per_capita_2021   INT           NULL,
        wb_gdp_per_capita_usd_2021     DECIMAL(12,2) NULL,
        wb_tourism_arrivals_2019       BIGINT        NULL,
        wb_cpi_2021                    DECIMAL(9,4)  NULL,
        ia_listing_count_current       INT           NULL,
        ia_median_price_current_local  DECIMAL(10,2) NULL,
        ia_price_currency              CHAR(3)       NULL,
        ia_entire_home_share           DECIMAL(6,4)  NULL,
        ia_private_room_share          DECIMAL(6,4)  NULL,
        ia_shared_room_share           DECIMAL(6,4)  NULL,
        wiki_city_population           BIGINT        NULL,
        wiki_city_area_km2             DECIMAL(10,2) NULL,
        wiki_population_density        DECIMAL(10,1) NULL,
        wiki_data_qid                  NVARCHAR(20)  NULL,
        wiki_fetch_date                DATE          NULL,
        CONSTRAINT PK_DimCity PRIMARY KEY (city_sk),
        CONSTRAINT UQ_DimCity_city UNIQUE (city)
    );
    PRINT 'Created gold.DimCity.';
END
ELSE
    PRINT 'gold.DimCity already exists — checking Phase 4E upgrade.';
GO

/* ---- Phase 4E upgrade for pre-existing installs (idempotent) --------------
   1. Rename the mislabeled IA price column: Inside Airbnb prices are in the
      listing's LOCAL currency, not USD (A-011 correction).
   2. Add the currency label + 5 Wikidata context columns.                   */
IF COL_LENGTH(N'gold.DimCity', N'ia_median_price_current_usd') IS NOT NULL
BEGIN
    EXEC sp_rename N'gold.DimCity.ia_median_price_current_usd',
                   N'ia_median_price_current_local', N'COLUMN';
    PRINT 'Renamed ia_median_price_current_usd -> ia_median_price_current_local.';
END
GO

IF COL_LENGTH(N'gold.DimCity', N'ia_price_currency') IS NULL
BEGIN
    ALTER TABLE gold.DimCity ADD
        ia_price_currency        CHAR(3)       NULL,
        wiki_city_population     BIGINT        NULL,
        wiki_city_area_km2       DECIMAL(10,2) NULL,
        wiki_population_density  DECIMAL(10,1) NULL,
        wiki_data_qid            NVARCHAR(20)  NULL,
        wiki_fetch_date          DATE          NULL;
    PRINT 'Added ia_price_currency + wiki_* columns to gold.DimCity.';
END
ELSE
    PRINT 'gold.DimCity Phase 4E columns already present — no action.';
GO
