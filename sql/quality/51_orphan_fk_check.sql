/* ============================================================================
   51_orphan_fk_check.sql  —  Phase 5 quality
   Confirms every fact FK resolves to a dimension row (0 orphans expected).
   FK constraints already enforce this at load, but this re-verifies after any
   manual change. Read-only.
   ============================================================================ */
USE [AirbnbEuropeDWH];
GO

SELECT check_name,
       CASE WHEN orphan_count = 0 THEN 'PASS' ELSE 'FAIL' END AS result,
       CONCAT('orphans=', orphan_count) AS detail
FROM (
    SELECT 'FactListing.city_sk' AS check_name,
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimCity d ON d.city_sk=f.city_sk WHERE d.city_sk IS NULL) AS orphan_count
    UNION ALL SELECT 'FactListing.room_type_sk',
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimRoomType d ON d.room_type_sk=f.room_type_sk WHERE d.room_type_sk IS NULL)
    UNION ALL SELECT 'FactListing.host_profile_sk',
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimHostProfile d ON d.host_profile_sk=f.host_profile_sk WHERE d.host_profile_sk IS NULL)
    UNION ALL SELECT 'FactListing.day_type_sk',
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimDayType d ON d.day_type_sk=f.day_type_sk WHERE d.day_type_sk IS NULL)
    UNION ALL SELECT 'FactListing.location_band_sk',
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimLocationBand d ON d.location_band_sk=f.location_band_sk WHERE d.location_band_sk IS NULL)
    UNION ALL SELECT 'FactListing.snapshot_sk',
           (SELECT COUNT(*) FROM gold.FactListing f
            LEFT JOIN gold.DimDatasetSnapshot d ON d.snapshot_sk=f.snapshot_sk WHERE d.snapshot_sk IS NULL)
    UNION ALL SELECT 'FactCurrentMarketSample.city_sk',
           (SELECT COUNT(*) FROM gold.FactCurrentMarketSample f
            LEFT JOIN gold.DimCity d ON d.city_sk=f.city_sk WHERE d.city_sk IS NULL)
    UNION ALL SELECT 'FactCurrentMarketSample.room_type_sk',
           (SELECT COUNT(*) FROM gold.FactCurrentMarketSample f
            LEFT JOIN gold.DimRoomType d ON d.room_type_sk=f.room_type_sk WHERE d.room_type_sk IS NULL)
    UNION ALL SELECT 'FactCurrentMarketSample.snapshot_sk',
           (SELECT COUNT(*) FROM gold.FactCurrentMarketSample f
            LEFT JOIN gold.DimCurrentSampleSnapshot d
                ON d.current_sample_snapshot_sk=f.current_sample_snapshot_sk
            WHERE d.current_sample_snapshot_sk IS NULL)
) q
ORDER BY check_name;
GO
