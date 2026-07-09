"""Schema validation: column consistency, dtypes, and city/day_type derivation checks."""

from __future__ import annotations

import pandas as pd

from .load_raw import EXPECTED_COLUMNS, KNOWN_CITIES, DAY_TYPE_MAP


def check_column_consistency(per_file_dfs: list[pd.DataFrame]) -> dict:
    """Verify all files share the same 20-column schema.

    Returns a dict with keys:
      - consistent (bool): True if every file has the same columns in the same order.
      - reference_columns: the column list used as the reference (from file 0).
      - mismatches: list of (filename, differing_columns) for any deviating file.
    """
    reference = list(per_file_dfs[0][EXPECTED_COLUMNS].columns)
    mismatches = []
    for df in per_file_dfs[1:]:
        actual = [c for c in df.columns if c in EXPECTED_COLUMNS]
        if actual != reference:
            mismatches.append(
                {
                    "source_file": df["source_file"].iloc[0],
                    "missing": [c for c in reference if c not in actual],
                    "extra": [c for c in actual if c not in reference],
                }
            )
    return {
        "consistent": len(mismatches) == 0,
        "reference_columns": reference,
        "mismatches": mismatches,
    }


def dtype_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Return a DataFrame describing dtype, sample value, and semantic type per column.

    Semantic types are human-readable labels that explain what kind of data
    the column holds (e.g. 'EUR price', 'boolean flag', 'lat/lng coordinate').
    """
    SEMANTIC = {
        "Unnamed: 0": "per-file row index (source_row_id in Bronze)",
        "realSum": "EUR price total (2 guests, 2 nights) — NOT a nightly rate",
        "room_type": "categorical: Entire home/apt | Private room | Shared room",
        "room_shared": "boolean flag — True when room_type = Shared room",
        "room_private": "boolean flag — True when room_type = Private room",
        "person_capacity": "max occupancy (2–6 guests)",
        "host_is_superhost": "boolean flag",
        "multi": "binary: host has multiple listings (1=yes)",
        "biz": "binary: listing used for business travel (1=yes)",
        "cleanliness_rating": "guest rating 2–10",
        "guest_satisfaction_overall": "guest rating 20–100",
        "bedrooms": "integer bedroom count (0 = studio)",
        "dist": "km distance from city centre",
        "metro_dist": "km distance from nearest metro station",
        "attr_index": "normalised attraction density index (raw)",
        "attr_index_norm": "attraction index, normalised across all cities",
        "rest_index": "normalised restaurant density index (raw)",
        "rest_index_norm": "restaurant index, normalised across all cities",
        "lng": "longitude (WGS-84)",
        "lat": "latitude (WGS-84)",
    }

    orig_cols = [c for c in df.columns if c in EXPECTED_COLUMNS]
    rows = []
    for col in orig_cols:
        sample = df[col].dropna().iloc[0] if not df[col].dropna().empty else None
        rows.append(
            {
                "column": col,
                "dtype": str(df[col].dtype),
                "sample_value": sample,
                "semantic_type": SEMANTIC.get(col, "—"),
            }
        )
    return pd.DataFrame(rows)


def validate_city_daytype(df: pd.DataFrame) -> dict:
    """Check that city and day_type values derived from filenames are correct.

    Returns a dict with:
      - city_values: unique cities found (should be exactly the 10 known cities).
      - day_type_values: unique day_type values (should be {'weekday', 'weekend'}).
      - unexpected_cities: any city value not in KNOWN_CITIES.
      - unexpected_day_types: any day_type not in {'weekday', 'weekend'}.
      - files_per_city_day: cross-tab of how many rows per city × day_type.
    """
    found_cities = set(df["city"].unique())
    found_day_types = set(df["day_type"].unique())
    valid_day_types = set(DAY_TYPE_MAP.values())

    return {
        "city_values": sorted(found_cities),
        "day_type_values": sorted(found_day_types),
        "unexpected_cities": sorted(found_cities - set(KNOWN_CITIES)),
        "unexpected_day_types": sorted(found_day_types - valid_day_types),
        "files_per_city_day": (
            df.groupby(["city", "day_type"])
            .size()
            .unstack(fill_value=0)
            .rename_axis(None, axis=1)
            .reset_index()
        ),
    }
