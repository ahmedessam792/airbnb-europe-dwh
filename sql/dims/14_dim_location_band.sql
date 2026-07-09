/* ============================================================================
   14_dim_location_band.sql  —  Phase 5 Gold
   Location-band dimension: the dist_band x metro_band combination modelled as a
   proper dimension (one row per distinct pair present in the data), NOT only as
   flat columns on the fact. Band labels contain Unicode (e.g. en-dash, '<'),
   so the Python loader supplies the values — none are hardcoded here.
   Used by FactListing. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimLocationBand', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimLocationBand (
        location_band_sk  INT           NOT NULL,
        dist_band         NVARCHAR(50)  NOT NULL,
        metro_band        NVARCHAR(50)  NOT NULL,
        combined_label    NVARCHAR(110) NOT NULL,
        CONSTRAINT PK_DimLocationBand PRIMARY KEY (location_band_sk),
        CONSTRAINT UQ_DimLocationBand_combo UNIQUE (dist_band, metro_band)
    );
    PRINT 'Created gold.DimLocationBand.';
END
ELSE
    PRINT 'gold.DimLocationBand already exists — no action.';
GO
