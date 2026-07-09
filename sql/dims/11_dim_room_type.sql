/* ============================================================================
   11_dim_room_type.sql  —  Phase 5 Gold
   Conformed room-type dimension, shared by BOTH facts.
   Includes an 'unknown' member: current Airbnb search cards rarely expose a
   reliable room type, so ~all FactCurrentMarketSample rows map to 'unknown'.
   Room type is NEVER inferred aggressively (A-014). Historical FactListing
   uses only the three real types. CREATE only. Idempotent.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

IF OBJECT_ID(N'gold.DimRoomType', N'U') IS NULL
BEGIN
    CREATE TABLE gold.DimRoomType (
        room_type_sk  INT          NOT NULL,
        room_type     NVARCHAR(50) NOT NULL,
        is_shared     BIT          NOT NULL,
        is_private    BIT          NOT NULL,
        is_known      BIT          NOT NULL,   -- 0 for the 'unknown' member
        CONSTRAINT PK_DimRoomType PRIMARY KEY (room_type_sk),
        CONSTRAINT UQ_DimRoomType_room_type UNIQUE (room_type)
    );
    PRINT 'Created gold.DimRoomType.';
END
ELSE
    PRINT 'gold.DimRoomType already exists — no action.';
GO
