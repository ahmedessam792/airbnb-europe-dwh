/* ============================================================================
   12_dim_host_profile.sql  —  Phase 5 Gold
   Host profile dimension: the superhost x multi-listing x business combination
   modelled as a proper dimension (8 rows = 2^3), NOT as flat BIT columns on the
   fact. Used only by FactListing. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimHostProfile', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimHostProfile (
        host_profile_sk   INT          NOT NULL,
        is_superhost      BIT          NOT NULL,
        is_multi_listing  BIT          NOT NULL,
        is_business       BIT          NOT NULL,
        profile_label     NVARCHAR(60) NOT NULL,
        CONSTRAINT PK_DimHostProfile PRIMARY KEY (host_profile_sk),
        CONSTRAINT UQ_DimHostProfile_combo
            UNIQUE (is_superhost, is_multi_listing, is_business)
    );
    PRINT 'Created gold.DimHostProfile.';
END
ELSE
    PRINT 'gold.DimHostProfile already exists — no action.';
GO
