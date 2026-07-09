/* ============================================================================
   00_create_database.sql  —  Phase 5 Gold Warehouse
   Creates the AirbnbEuropeDWH database if it does not already exist.
   Idempotent: safe to run repeatedly. Run once, first, in the master context.
   ============================================================================ */
IF DB_ID(N'AirbnbEuropeDWH') IS NULL
BEGIN
    CREATE DATABASE [AirbnbEuropeDWH];
    PRINT 'Created database AirbnbEuropeDWH.';
END
ELSE
    PRINT 'Database AirbnbEuropeDWH already exists — no action.';
GO
