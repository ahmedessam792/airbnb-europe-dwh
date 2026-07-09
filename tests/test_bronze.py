"""Gate 2 quality tests for data/bronze/listings.parquet.

All 11 checks must pass before Phase 2 is committed.
Run with: .venv\\Scripts\\pytest tests/test_bronze.py -v
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from airbnb_dwh.config import path as cfg_path
from airbnb_dwh.profiling.load_raw import KNOWN_CITIES, EXPECTED_COLUMNS as RAW_COLS
from airbnb_dwh.profiling.quality_checks import EXPECTED_FILE_COUNTS, EXPECTED_TOTAL_ROWS

BRONZE_PATH = cfg_path("bronze") / "listings.parquet"

LINEAGE_COLS = [
    "source_file",
    "source_row_id",
    "city",
    "day_type",
    "snapshot_year",
    "ingestion_timestamp_utc",
]

EXPECTED_COLUMN_COUNT = 26  # 20 original + 6 lineage


# ------------------------------------------------------------------ #
# 1. Parquet file exists                                               #
# ------------------------------------------------------------------ #
def test_parquet_file_exists():
    assert BRONZE_PATH.exists(), f"Bronze parquet not found at {BRONZE_PATH}"


# ------------------------------------------------------------------ #
# 2. Total row count = 51,707                                         #
# ------------------------------------------------------------------ #
def test_total_row_count(bronze_df: pd.DataFrame):
    assert len(bronze_df) == EXPECTED_TOTAL_ROWS, (
        f"Expected {EXPECTED_TOTAL_ROWS} rows, got {len(bronze_df)}"
    )


# ------------------------------------------------------------------ #
# 3. Per-file row counts match ground truth                           #
# ------------------------------------------------------------------ #
def test_per_file_row_counts(bronze_df: pd.DataFrame):
    actual = bronze_df.groupby("source_file").size().to_dict()
    mismatches = {
        fname: (expected, actual.get(fname, 0))
        for fname, expected in EXPECTED_FILE_COUNTS.items()
        if actual.get(fname, 0) != expected
    }
    assert not mismatches, f"Per-file count mismatches: {mismatches}"


# ------------------------------------------------------------------ #
# 4. Column count = 26                                                #
# ------------------------------------------------------------------ #
def test_column_count(bronze_df: pd.DataFrame):
    assert bronze_df.shape[1] == EXPECTED_COLUMN_COUNT, (
        f"Expected {EXPECTED_COLUMN_COUNT} columns, got {bronze_df.shape[1]}. "
        f"Columns: {list(bronze_df.columns)}"
    )


# ------------------------------------------------------------------ #
# 5. All 6 lineage columns present                                    #
# ------------------------------------------------------------------ #
def test_lineage_columns_present(bronze_df: pd.DataFrame):
    missing = [c for c in LINEAGE_COLS if c not in bronze_df.columns]
    assert not missing, f"Missing lineage columns: {missing}"


# ------------------------------------------------------------------ #
# 6. city values = exactly 10 known cities                            #
# ------------------------------------------------------------------ #
def test_city_values(bronze_df: pd.DataFrame):
    actual_cities = set(bronze_df["city"].unique())
    expected_cities = set(KNOWN_CITIES)
    assert actual_cities == expected_cities, (
        f"City mismatch. Extra: {actual_cities - expected_cities}, "
        f"Missing: {expected_cities - actual_cities}"
    )


# ------------------------------------------------------------------ #
# 7. day_type values = {'weekday', 'weekend'}                         #
# ------------------------------------------------------------------ #
def test_day_type_values(bronze_df: pd.DataFrame):
    actual = set(bronze_df["day_type"].unique())
    assert actual == {"weekday", "weekend"}, (
        f"Unexpected day_type values: {actual}"
    )


# ------------------------------------------------------------------ #
# 8. snapshot_year all = 2021                                         #
# ------------------------------------------------------------------ #
def test_snapshot_year(bronze_df: pd.DataFrame):
    bad = bronze_df[bronze_df["snapshot_year"] != 2021]
    assert len(bad) == 0, f"{len(bad)} rows have snapshot_year != 2021"


# ------------------------------------------------------------------ #
# 9. ingestion_timestamp_utc no nulls                                 #
# ------------------------------------------------------------------ #
def test_ingestion_timestamp_no_nulls(bronze_df: pd.DataFrame):
    null_count = bronze_df["ingestion_timestamp_utc"].isna().sum()
    assert null_count == 0, f"{null_count} null ingestion_timestamp_utc values"


# ------------------------------------------------------------------ #
# 10. realSum unchanged — min and max match source data               #
# ------------------------------------------------------------------ #
def test_realsum_unchanged(bronze_df: pd.DataFrame):
    actual_min = round(float(bronze_df["realSum"].min()), 2)
    actual_max = round(float(bronze_df["realSum"].max()), 2)
    assert actual_min == 34.78, f"realSum min changed: {actual_min}"
    assert actual_max == 18545.45, f"realSum max changed: {actual_max}"


# ------------------------------------------------------------------ #
# 11. No cleaning: original columns have zero nulls; Shared rooms     #
#     still present (366 rows)                                        #
# ------------------------------------------------------------------ #
def test_no_cleaning_applied(bronze_df: pd.DataFrame):
    # Zero nulls in every original column
    null_totals = bronze_df[RAW_COLS].isna().sum()
    cols_with_nulls = null_totals[null_totals > 0]
    assert len(cols_with_nulls) == 0, (
        f"Nulls found in original columns (cleaning may have been applied): "
        f"{cols_with_nulls.to_dict()}"
    )
    # 366 Shared room rows still present
    shared = (bronze_df["room_type"] == "Shared room").sum()
    assert shared == 366, (
        f"Expected 366 Shared room rows, got {shared} (rows may have been removed)"
    )
