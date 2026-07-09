"""Silver build orchestrator — Bronze parquet → data/silver/listings_master.parquet.

Pipeline:
  1. Read Bronze parquet (data/bronze/listings.parquet)
  2. Apply structural cleaning via clean.clean_bronze()
  3. Add derived columns via derive.derive_features()
  4. Validate: row count = 51,707, column count = 33, zero new nulls
  5. Write data/silver/listings_master.parquet (Snappy)
  6. Write docs/data_quality_report.md

Run with:
    python -m airbnb_dwh.silver.build
"""

from __future__ import annotations

import sys
from pathlib import Path

from airbnb_dwh.config import path as cfg_path
from airbnb_dwh.logging_setup import get_logger
from airbnb_dwh.silver.clean import clean_bronze
from airbnb_dwh.silver.derive import derive_features
from airbnb_dwh.silver.quality_report import write_quality_report

import pandas as pd

log = get_logger(__name__)

EXPECTED_ROWS = 51_707
EXPECTED_COLS = 33
SILVER_PARQUET_NAME = "listings_master.parquet"


def run(
    bronze_path: Path | None = None,
    silver_path: Path | None = None,
) -> Path:
    """Execute the full Bronze → Silver pipeline.

    Parameters
    ----------
    bronze_path : Path | None
        Source Bronze parquet. Defaults to data/bronze/listings.parquet.
    silver_path : Path | None
        Destination Silver parquet. Defaults to data/silver/listings_master.parquet.

    Returns
    -------
    Path
        Absolute path of the written Silver parquet.
    """
    if bronze_path is None:
        bronze_path = cfg_path("bronze") / "listings.parquet"
    if silver_path is None:
        silver_path = cfg_path("silver") / SILVER_PARQUET_NAME

    log.info("Silver build started")
    log.info("  Source : %s", bronze_path)
    log.info("  Dest   : %s", silver_path)

    # ------------------------------------------------------------------ #
    # 1. Read Bronze                                                       #
    # ------------------------------------------------------------------ #
    if not bronze_path.exists():
        raise FileNotFoundError(
            f"Bronze parquet not found: {bronze_path}\n"
            "Run 'python -m airbnb_dwh.bronze.ingest' first."
        )
    bronze_df = pd.read_parquet(bronze_path)
    log.info("Read Bronze: %d rows × %d cols", *bronze_df.shape)

    # ------------------------------------------------------------------ #
    # 2. Clean                                                             #
    # ------------------------------------------------------------------ #
    cleaned_df = clean_bronze(bronze_df)

    # ------------------------------------------------------------------ #
    # 3. Derive                                                            #
    # ------------------------------------------------------------------ #
    silver_df = derive_features(cleaned_df)

    # ------------------------------------------------------------------ #
    # 4. Validate                                                          #
    # ------------------------------------------------------------------ #
    _validate(silver_df)

    # ------------------------------------------------------------------ #
    # 5. Write Silver parquet                                              #
    # ------------------------------------------------------------------ #
    silver_path.parent.mkdir(parents=True, exist_ok=True)
    silver_df.to_parquet(silver_path, index=False, compression="snappy")
    size_mb = silver_path.stat().st_size / 1_048_576
    log.info("Wrote Silver parquet: %s (%.1f MB)", silver_path, size_mb)

    # ------------------------------------------------------------------ #
    # 6. Write quality report                                              #
    # ------------------------------------------------------------------ #
    report_path = write_quality_report(silver_df)
    log.info("Quality report: %s", report_path)

    return silver_path


def _validate(df: pd.DataFrame) -> None:
    """Hard checks on the Silver DataFrame before writing."""
    if len(df) != EXPECTED_ROWS:
        raise ValueError(
            f"Row count mismatch: expected {EXPECTED_ROWS}, got {len(df)}"
        )
    if df.shape[1] != EXPECTED_COLS:
        raise ValueError(
            f"Column count mismatch: expected {EXPECTED_COLS}, got {df.shape[1]}. "
            f"Columns: {list(df.columns)}"
        )
    # No new nulls in original columns (real_sum through lat)
    original_cols = [
        "real_sum", "room_type", "room_shared", "room_private", "person_capacity",
        "host_is_superhost", "multi", "biz", "cleanliness_rating",
        "guest_satisfaction_overall", "bedrooms", "dist_km", "metro_dist_km",
        "attr_index", "attr_index_norm", "rest_index", "rest_index_norm", "lng", "lat",
    ]
    null_counts = df[original_cols].isna().sum()
    cols_with_nulls = null_counts[null_counts > 0]
    if len(cols_with_nulls) > 0:
        raise ValueError(
            f"Nulls introduced in Silver original columns: {cols_with_nulls.to_dict()}"
        )
    log.info("Validation passed: %d rows × %d cols, 0 nulls in original columns", *df.shape)


if __name__ == "__main__":
    try:
        out = run()
        print(f"Silver build complete: {out}")
        sys.exit(0)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
