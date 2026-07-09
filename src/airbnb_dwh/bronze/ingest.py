"""Bronze ingestion — load raw CSVs and write data/bronze/listings.parquet.

This module is the only writer for the Bronze layer.
It adds exactly ONE new column (ingestion_timestamp_utc) on top of the five
lineage columns already added by load_raw.load_single():
    source_file, source_row_id, city, day_type, snapshot_year

Output schema: 26 columns = 20 original + 6 lineage.
The raw data is NEVER cleaned, transformed, or filtered here.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from airbnb_dwh.config import path as cfg_path
from airbnb_dwh.logging_setup import get_logger
from airbnb_dwh.profiling.load_raw import load_all
from airbnb_dwh.profiling.quality_checks import EXPECTED_FILE_COUNTS, EXPECTED_TOTAL_ROWS

log = get_logger(__name__)

BRONZE_PARQUET = "bronze"
EXPECTED_COLUMNS = 26


def run(raw_dir: Path | None = None, out_path: Path | None = None) -> Path:
    """Load all 20 raw CSVs, add ingestion timestamp, validate, write parquet.

    Parameters
    ----------
    raw_dir : Path | None
        Directory containing the 20 raw CSV files.  Defaults to config path.
    out_path : Path | None
        Destination for listings.parquet.  Defaults to data/bronze/listings.parquet.

    Returns
    -------
    Path
        Absolute path to the written parquet file.
    """
    if raw_dir is None:
        raw_dir = cfg_path("raw")
    if out_path is None:
        out_path = cfg_path(BRONZE_PARQUET) / "listings.parquet"

    ingestion_ts = datetime.now(tz=timezone.utc)
    log.info("Bronze ingestion started at %s", ingestion_ts.isoformat())

    # ------------------------------------------------------------------ #
    # 1. Load all 20 CSVs (adds source_file, source_row_id, city,        #
    #    day_type, snapshot_year — raw values untouched).                 #
    # ------------------------------------------------------------------ #
    df, per_file_meta = load_all(raw_dir)
    log.info("Loaded %d rows from %d files", len(df), len(per_file_meta))

    # ------------------------------------------------------------------ #
    # 2. Add the one new Bronze lineage column.                           #
    # ------------------------------------------------------------------ #
    df["ingestion_timestamp_utc"] = ingestion_ts

    # ------------------------------------------------------------------ #
    # 3. Validate total row count.                                        #
    # ------------------------------------------------------------------ #
    if len(df) != EXPECTED_TOTAL_ROWS:
        raise ValueError(
            f"Row count mismatch: expected {EXPECTED_TOTAL_ROWS}, got {len(df)}"
        )

    # ------------------------------------------------------------------ #
    # 4. Validate per-file row counts.                                    #
    # ------------------------------------------------------------------ #
    actual_counts: dict[str, int] = (
        df.groupby("source_file").size().to_dict()
    )
    mismatches: list[str] = []
    for fname, expected in EXPECTED_FILE_COUNTS.items():
        actual = actual_counts.get(fname, 0)
        if actual != expected:
            mismatches.append(f"  {fname}: expected {expected}, got {actual}")
    if mismatches:
        raise ValueError("Per-file row count mismatches:\n" + "\n".join(mismatches))

    # ------------------------------------------------------------------ #
    # 5. Validate column count.                                           #
    # ------------------------------------------------------------------ #
    if df.shape[1] != EXPECTED_COLUMNS:
        raise ValueError(
            f"Column count mismatch: expected {EXPECTED_COLUMNS}, got {df.shape[1]}. "
            f"Columns: {list(df.columns)}"
        )

    # ------------------------------------------------------------------ #
    # 6. Write parquet.                                                   #
    # ------------------------------------------------------------------ #
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False, compression="snappy")
    log.info("Wrote %s (%.1f MB)", out_path, out_path.stat().st_size / 1_048_576)

    return out_path


if __name__ == "__main__":
    try:
        out = run()
        print(f"Bronze ingestion complete: {out}")
        sys.exit(0)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
