"""Gate 3 quality tests for data/silver/listings_master.parquet.

All 12 checks must pass before Phase 3 is committed.
Run with: .venv\\Scripts\\pytest tests/test_silver.py -v
"""

from __future__ import annotations

import pandas as pd
import pytest

from airbnb_dwh.config import path as cfg_path

SILVER_PATH = cfg_path("silver") / "listings_master.parquet"

EXPECTED_ROWS = 51_707
EXPECTED_COLS = 33

PRICE_COLS = ["price_per_night_eur", "price_per_guest", "price_per_guest_per_night"]
OUTLIER_FLAG_COLS = ["is_price_outlier_global", "is_price_outlier_city"]
BAND_COLS = ["price_band", "dist_band", "metro_band"]
LINEAGE_COLS = ["source_file", "source_row_id", "city", "day_type",
                "snapshot_year", "ingestion_timestamp_utc"]

# Exact realSum min/max from the 2021 source data — must be unchanged.
REAL_SUM_MIN = 34.78
REAL_SUM_MAX = 18545.45

# Approximate outlier counts from Phase 1 profiling — allow ±20 tolerance.
# Exact counts are logged in docs/data_quality_report.md.
GLOBAL_OUTLIER_APPROX = 518
CITY_OUTLIER_APPROX = 827
OUTLIER_TOLERANCE = 20

SHARED_ROOM_COUNT = 366
VALID_PERSON_CAPACITY = {2, 3, 4, 5, 6}


@pytest.fixture(scope="session")
def silver_df() -> pd.DataFrame:
    return pd.read_parquet(SILVER_PATH)


# ------------------------------------------------------------------ #
# 1. Silver parquet exists                                             #
# ------------------------------------------------------------------ #
def test_silver_parquet_exists():
    assert SILVER_PATH.exists(), f"Silver parquet not found at {SILVER_PATH}"


# ------------------------------------------------------------------ #
# 2. Total row count = 51,707                                         #
# ------------------------------------------------------------------ #
def test_total_row_count(silver_df: pd.DataFrame):
    assert len(silver_df) == EXPECTED_ROWS, (
        f"Expected {EXPECTED_ROWS} rows, got {len(silver_df)}"
    )


# ------------------------------------------------------------------ #
# 3. Column count = 33                                                 #
#    19 original renamed + 6 Bronze lineage + 3 price +               #
#    2 outlier flags + 3 bands = 33                                    #
# ------------------------------------------------------------------ #
def test_column_count(silver_df: pd.DataFrame):
    assert silver_df.shape[1] == EXPECTED_COLS, (
        f"Expected {EXPECTED_COLS} columns, got {silver_df.shape[1]}. "
        f"Columns present: {list(silver_df.columns)}"
    )


# ------------------------------------------------------------------ #
# 4. Unnamed: 0 must NOT be present (dropped in Silver)               #
# ------------------------------------------------------------------ #
def test_unnamed_0_dropped(silver_df: pd.DataFrame):
    assert "Unnamed: 0" not in silver_df.columns, (
        "'Unnamed: 0' should have been dropped in Silver (values preserved as source_row_id)"
    )


# ------------------------------------------------------------------ #
# 5. Bronze traceability — source_file and source_row_id present       #
# ------------------------------------------------------------------ #
def test_traceability_columns_present(silver_df: pd.DataFrame):
    for col in LINEAGE_COLS:
        assert col in silver_df.columns, f"Lineage column missing: {col}"
    assert silver_df["source_file"].notna().all(), "source_file has nulls"
    assert silver_df["source_row_id"].notna().all(), "source_row_id has nulls"


# ------------------------------------------------------------------ #
# 6. real_sum min/max unchanged from source data                      #
# ------------------------------------------------------------------ #
def test_real_sum_unchanged(silver_df: pd.DataFrame):
    actual_min = round(float(silver_df["real_sum"].min()), 2)
    actual_max = round(float(silver_df["real_sum"].max()), 2)
    assert actual_min == REAL_SUM_MIN, f"real_sum min changed: {actual_min}"
    assert actual_max == REAL_SUM_MAX, f"real_sum max changed: {actual_max}"


# ------------------------------------------------------------------ #
# 7. 3 derived price columns present and formula-valid                 #
# ------------------------------------------------------------------ #
def test_price_columns_present_and_formula_valid(silver_df: pd.DataFrame):
    for col in PRICE_COLS:
        assert col in silver_df.columns, f"Price column missing: {col}"
        assert silver_df[col].notna().all(), f"{col} has nulls"

    # Spot-check: price_per_night_eur == real_sum / 2 (1,000-row sample)
    sample = silver_df.sample(1000, random_state=42)
    diff = (sample["price_per_night_eur"] - sample["real_sum"] / 2).abs()
    assert diff.max() < 1e-6, (
        f"price_per_night_eur formula violation (max diff: {diff.max():.2e})"
    )

    # Spot-check: price_per_guest == real_sum / person_capacity
    cap = sample["person_capacity"].astype(float)
    diff2 = (sample["price_per_guest"] - sample["real_sum"] / cap).abs()
    assert diff2.max() < 1e-6, (
        f"price_per_guest formula violation (max diff: {diff2.max():.2e})"
    )

    # Spot-check: price_per_guest_per_night == real_sum / (2 * person_capacity)
    diff3 = (sample["price_per_guest_per_night"] - sample["real_sum"] / (2 * cap)).abs()
    assert diff3.max() < 1e-6, (
        f"price_per_guest_per_night formula violation (max diff: {diff3.max():.2e})"
    )


# ------------------------------------------------------------------ #
# 8. Outlier flag columns present and boolean                          #
# ------------------------------------------------------------------ #
def test_outlier_flags_present_and_boolean(silver_df: pd.DataFrame):
    for col in OUTLIER_FLAG_COLS:
        assert col in silver_df.columns, f"Outlier flag column missing: {col}"
        assert silver_df[col].dtype == bool, (
            f"{col} should be bool, got {silver_df[col].dtype}"
        )

    global_count = int(silver_df["is_price_outlier_global"].sum())
    city_count = int(silver_df["is_price_outlier_city"].sum())

    assert abs(global_count - GLOBAL_OUTLIER_APPROX) <= OUTLIER_TOLERANCE, (
        f"is_price_outlier_global count {global_count} deviates more than "
        f"±{OUTLIER_TOLERANCE} from expected ~{GLOBAL_OUTLIER_APPROX}"
    )
    assert abs(city_count - CITY_OUTLIER_APPROX) <= OUTLIER_TOLERANCE, (
        f"is_price_outlier_city count {city_count} deviates more than "
        f"±{OUTLIER_TOLERANCE} from expected ~{CITY_OUTLIER_APPROX}"
    )


# ------------------------------------------------------------------ #
# 9. Band columns present, ordered categorical, zero nulls            #
# ------------------------------------------------------------------ #
def test_band_columns_present_and_non_null(silver_df: pd.DataFrame):
    for col in BAND_COLS:
        assert col in silver_df.columns, f"Band column missing: {col}"
        null_count = silver_df[col].isna().sum()
        assert null_count == 0, (
            f"{col} has {null_count} null values (every row must fall in a band)"
        )
        assert hasattr(silver_df[col], "cat"), (
            f"{col} should be a Categorical dtype, got {silver_df[col].dtype}"
        )
        assert silver_df[col].cat.ordered, f"{col} Categorical should be ordered"


# ------------------------------------------------------------------ #
# 10. 366 Shared room rows still present — no cleaning removed rows   #
# ------------------------------------------------------------------ #
def test_no_rows_removed(silver_df: pd.DataFrame):
    shared = (silver_df["room_type"] == "Shared room").sum()
    assert shared == SHARED_ROOM_COUNT, (
        f"Expected {SHARED_ROOM_COUNT} Shared room rows, got {shared} "
        "(rows may have been incorrectly filtered)"
    )


# ------------------------------------------------------------------ #
# 11. person_capacity and bedrooms are valid integer values           #
# ------------------------------------------------------------------ #
def test_integer_column_validity(silver_df: pd.DataFrame):
    cap_vals = set(silver_df["person_capacity"].dropna().astype(int).unique())
    invalid_cap = cap_vals - VALID_PERSON_CAPACITY
    assert not invalid_cap, (
        f"person_capacity has unexpected values: {invalid_cap} "
        f"(valid: {VALID_PERSON_CAPACITY})"
    )

    # bedrooms: 0–10 inclusive
    bad_bed = silver_df[(silver_df["bedrooms"] < 0) | (silver_df["bedrooms"] > 10)]
    assert len(bad_bed) == 0, (
        f"{len(bad_bed)} rows have bedrooms outside [0, 10]"
    )


# ------------------------------------------------------------------ #
# 12. No cleaning or filtering applied — original nulls still zero    #
# ------------------------------------------------------------------ #
def test_no_cleaning_applied(silver_df: pd.DataFrame):
    original_cols = [
        "real_sum", "room_type", "room_shared", "room_private", "person_capacity",
        "host_is_superhost", "multi", "biz", "cleanliness_rating",
        "guest_satisfaction_overall", "bedrooms", "dist_km", "metro_dist_km",
        "attr_index", "attr_index_norm", "rest_index", "rest_index_norm",
        "lng", "lat",
    ]
    missing = [c for c in original_cols if c not in silver_df.columns]
    assert not missing, f"Original columns missing from Silver: {missing}"

    null_totals = silver_df[original_cols].isna().sum()
    cols_with_nulls = null_totals[null_totals > 0]
    assert len(cols_with_nulls) == 0, (
        f"Nulls appeared in original columns — cleaning may have introduced them: "
        f"{cols_with_nulls.to_dict()}"
    )
