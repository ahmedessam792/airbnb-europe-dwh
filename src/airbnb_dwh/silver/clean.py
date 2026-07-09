"""Silver layer — Bronze → cleaned DataFrame.

Applies only structural transformations: column renames, dtype tightening,
and hard consistency checks. NO rows are added, removed, or modified in value.

Column contract (25 cols after dropping Unnamed: 0):
  19 original columns (renamed where needed) + 6 Bronze lineage columns.
  Derived columns (prices, flags, bands) are added by derive.py.
"""

from __future__ import annotations

import pandas as pd
from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------- #
# Rename map: only columns that need a name change.                      #
# ---------------------------------------------------------------------- #
_RENAME_MAP: dict[str, str] = {
    "realSum": "real_sum",
    "dist": "dist_km",
    "metro_dist": "metro_dist_km",
}

# Unnamed: 0 is dropped — its values are already preserved as source_row_id.
_DROP_COLS: list[str] = ["Unnamed: 0"]

# Columns that should be boolean (Bronze stores multi/biz as int64 0/1).
_BOOL_FLAG_COLS: list[str] = ["multi", "biz"]

# Columns that should be nullable integer (Bronze stores as float64).
_NULLABLE_INT_COLS: list[str] = ["person_capacity"]

# Ordered column layout: original columns first, then lineage, for readability.
_ORIGINAL_ORDER: list[str] = [
    "real_sum", "room_type", "room_shared", "room_private",
    "person_capacity", "host_is_superhost", "multi", "biz",
    "cleanliness_rating", "guest_satisfaction_overall", "bedrooms",
    "dist_km", "metro_dist_km",
    "attr_index", "attr_index_norm", "rest_index", "rest_index_norm",
    "lng", "lat",
]
_LINEAGE_ORDER: list[str] = [
    "source_file", "source_row_id", "city", "day_type",
    "snapshot_year", "ingestion_timestamp_utc",
]

# Valid value ranges — violations raise ValueError (structural contract, not analytics).
_VALID_PERSON_CAPACITY: set[int] = {2, 3, 4, 5, 6}
_CLEANLINESS_RANGE: tuple[float, float] = (2.0, 10.0)
_SATISFACTION_RANGE: tuple[float, float] = (20.0, 100.0)

# Room type coherence: exactly which room_type values each flag implies.
_ROOM_TYPE_SHARED = "Shared room"
_ROOM_TYPE_PRIVATE = "Private room"


def clean_bronze(df: pd.DataFrame) -> pd.DataFrame:
    """Apply structural cleaning to the Bronze DataFrame.

    Steps (in order):
      1. Drop Unnamed: 0 (values already in source_row_id).
      2. Rename columns (realSum→real_sum, dist→dist_km, metro_dist→metro_dist_km).
      3. Fix dtypes (multi/biz → bool, person_capacity → Int64).
      4. Reorder columns (originals first, lineage last).
      5. Run consistency checks — raise ValueError on structural violations.

    Parameters
    ----------
    df : pd.DataFrame
        Bronze DataFrame (26 columns, 51,707 rows).

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame (25 columns, same 51,707 rows, no values changed).
    """
    expected_input_rows = len(df)
    log.info("clean_bronze: input %d rows, %d cols", expected_input_rows, df.shape[1])

    # ------------------------------------------------------------------ #
    # 1. Drop Unnamed: 0                                                  #
    # ------------------------------------------------------------------ #
    missing_drop = [c for c in _DROP_COLS if c not in df.columns]
    if missing_drop:
        raise ValueError(f"Expected columns to drop not found: {missing_drop}")
    df = df.drop(columns=_DROP_COLS)

    # ------------------------------------------------------------------ #
    # 2. Rename                                                           #
    # ------------------------------------------------------------------ #
    df = df.rename(columns=_RENAME_MAP)

    # ------------------------------------------------------------------ #
    # 3. Dtype fixes                                                      #
    # ------------------------------------------------------------------ #
    for col in _BOOL_FLAG_COLS:
        df[col] = df[col].astype(bool)

    for col in _NULLABLE_INT_COLS:
        df[col] = df[col].astype("Int64")

    # ------------------------------------------------------------------ #
    # 4. Reorder: original columns → lineage columns                     #
    # ------------------------------------------------------------------ #
    expected_cols = _ORIGINAL_ORDER + _LINEAGE_ORDER
    missing_cols = [c for c in expected_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Columns missing after rename/drop: {missing_cols}")
    df = df[expected_cols]

    # ------------------------------------------------------------------ #
    # 5. Consistency checks (hard ValueError — these must never fail      #
    #    on the 2021 Kaggle snapshot; failure means a pipeline bug)      #
    # ------------------------------------------------------------------ #
    _check_row_count(df, expected_input_rows)
    _check_room_type_coherence(df)
    _check_person_capacity(df)
    _check_ratings(df)

    log.info("clean_bronze: output %d rows, %d cols — all checks passed", *df.shape)
    return df


# ---------------------------------------------------------------------- #
# Consistency check helpers                                               #
# ---------------------------------------------------------------------- #

def _check_row_count(df: pd.DataFrame, expected: int) -> None:
    if len(df) != expected:
        raise ValueError(
            f"Row count changed during cleaning: expected {expected}, got {len(df)}"
        )


def _check_room_type_coherence(df: pd.DataFrame) -> None:
    """room_shared/room_private must be consistent with room_type."""
    # Shared room flag implies room_type == "Shared room" and vice versa
    shared_mismatch = df[
        (df["room_shared"] == True) & (df["room_type"] != _ROOM_TYPE_SHARED)  # noqa: E712
        | (df["room_type"] == _ROOM_TYPE_SHARED) & (df["room_shared"] != True)  # noqa: E712
    ]
    if len(shared_mismatch) > 0:
        raise ValueError(
            f"room_shared / room_type mismatch in {len(shared_mismatch)} rows. "
            f"First 3:\n{shared_mismatch[['room_type','room_shared','room_private']].head(3)}"
        )

    # Private room flag implies room_type == "Private room" and vice versa
    private_mismatch = df[
        (df["room_private"] == True) & (df["room_type"] != _ROOM_TYPE_PRIVATE)  # noqa: E712
        | (df["room_type"] == _ROOM_TYPE_PRIVATE) & (df["room_private"] != True)  # noqa: E712
    ]
    if len(private_mismatch) > 0:
        raise ValueError(
            f"room_private / room_type mismatch in {len(private_mismatch)} rows. "
            f"First 3:\n{private_mismatch[['room_type','room_shared','room_private']].head(3)}"
        )


def _check_person_capacity(df: pd.DataFrame) -> None:
    """person_capacity must be an integer in {2, 3, 4, 5, 6}."""
    unique_vals = set(df["person_capacity"].dropna().astype(int).unique())
    invalid = unique_vals - _VALID_PERSON_CAPACITY
    if invalid:
        raise ValueError(
            f"Unexpected person_capacity values (must be in {_VALID_PERSON_CAPACITY}): {invalid}"
        )


def _check_ratings(df: pd.DataFrame) -> None:
    """cleanliness_rating and guest_satisfaction_overall must be in expected ranges."""
    lo_c, hi_c = _CLEANLINESS_RANGE
    out_clean = df[(df["cleanliness_rating"] < lo_c) | (df["cleanliness_rating"] > hi_c)]
    if len(out_clean) > 0:
        raise ValueError(
            f"{len(out_clean)} rows have cleanliness_rating outside [{lo_c}, {hi_c}]"
        )

    lo_s, hi_s = _SATISFACTION_RANGE
    out_sat = df[
        (df["guest_satisfaction_overall"] < lo_s)
        | (df["guest_satisfaction_overall"] > hi_s)
    ]
    if len(out_sat) > 0:
        raise ValueError(
            f"{len(out_sat)} rows have guest_satisfaction_overall outside [{lo_s}, {hi_s}]"
        )
