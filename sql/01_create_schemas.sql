/* ============================================================================
   01_create_schemas.sql  —  Phase 5 Gold Warehouse
   Creates the medallion schemas. Idempotent.
   Run in the AirbnbEuropeDWH database context.

     silver  — staging tables loaded verbatim from the Python pipeline parquets
               (used for Bronze->Silver->Gold row-count reconciliation)
     gold    — star schema: conformed dimensions + two independent fact tables
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF SCHEMA_ID(N'silver') IS NULL EXEC(N'CREATE SCHEMA silver;');
GO
IF SCHEMA_ID(N'gold') IS NULL EXEC(N'CREATE SCHEMA gold;');
GO

PRINT 'Schemas silver, gold ready.';
GO
