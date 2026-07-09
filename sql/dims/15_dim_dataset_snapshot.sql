/* ============================================================================
   15_dim_dataset_snapshot.sql  —  Phase 5 Gold (extended by Phase 4E)
   Honest provenance dimension for the HISTORICAL Kaggle dataset (1 row).
   Replaces a fake Date dimension: records the snapshot year and the vintage of
   every external source. Used by FactListing.
   Idempotent: CREATE if missing, then column-level upgrade for older installs.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimDatasetSnapshot', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimDatasetSnapshot (
        snapshot_sk         INT           NOT NULL,
        snapshot_year       SMALLINT      NOT NULL,
        dataset_name        NVARCHAR(120) NOT NULL,
        source              NVARCHAR(120) NOT NULL,
        osm_fetch_date      DATE          NULL,
        eurostat_data_year  SMALLINT      NULL,
        wb_gdp_cpi_year     SMALLINT      NULL,
        wb_arrivals_year    SMALLINT      NULL,
        ia_scrape_note      NVARCHAR(120) NULL,
        wikidata_fetch_date DATE          NULL,
        notes               NVARCHAR(400) NULL,
        CONSTRAINT PK_DimDatasetSnapshot PRIMARY KEY (snapshot_sk)
    );
    PRINT 'Created gold.DimDatasetSnapshot.';
END
ELSE
    PRINT 'gold.DimDatasetSnapshot already exists — checking Phase 4E upgrade.';
GO

/* ---- Phase 4E upgrade: Wikidata run-level provenance (A-018) ------------- */
IF COL_LENGTH(N'gold.DimDatasetSnapshot', N'wikidata_fetch_date') IS NULL
BEGIN
    ALTER TABLE gold.DimDatasetSnapshot ADD wikidata_fetch_date DATE NULL;
    PRINT 'Added wikidata_fetch_date to gold.DimDatasetSnapshot.';
END
ELSE
    PRINT 'gold.DimDatasetSnapshot Phase 4E column already present — no action.';
GO
