/* ============================================================================
   13_dim_day_type.sql  —  Phase 5 Gold
   Day-type dimension (weekday / weekend), derived from the source filename in
   Bronze. This is the ONLY time-like dimension — there is deliberately NO Date
   dimension (the Kaggle data is a static 2021 snapshot with no dates, A-003).
   Used by FactListing. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimDayType', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimDayType (
        day_type_sk  INT          NOT NULL,
        day_type     NVARCHAR(10) NOT NULL,
        CONSTRAINT PK_DimDayType PRIMARY KEY (day_type_sk),
        CONSTRAINT UQ_DimDayType_day_type UNIQUE (day_type)
    );
    PRINT 'Created gold.DimDayType.';
END
ELSE
    PRINT 'gold.DimDayType already exists — no action.';
GO
