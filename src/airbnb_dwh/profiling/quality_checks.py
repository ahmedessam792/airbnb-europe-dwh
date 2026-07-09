"""Data quality checks: row counts, nulls, duplicates.

These functions observe — they do not clean or alter the data.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .load_raw import EXPECTED_COLUMNS, KNOWN_CITIES

EXPECTED_TOTAL_ROWS = 51_707
EXPECTED_FILE_COUNTS: dict[str, int] = {
    "amsterdam_weekdays.csv": 1103,
    "amsterdam_weekends.csv": 977,
    "athens_weekdays.csv": 2653,
    "athens_weekends.csv": 2627,
    "barcelona_weekdays.csv": 1555,
    "barcelona_weekends.csv": 1278,
    "berlin_weekdays.csv": 1284,
    "berlin_weekends.csv": 1200,
    "budapest_weekdays.csv": 2074,
    "budapest_weekends.csv": 1948,
    "lisbon_weekdays.csv": 2857,
    "lisbon_weekends.csv": 2906,
    "london_weekdays.csv": 4614,
    "london_weekends.csv": 5379,
    "paris_weekdays.csv": 3130,
    "paris_weekends.csv": 3558,
    "rome_weekdays.csv": 4492,
    "rome_weekends.csv": 4535,
    "vienna_weekdays.csv": 1738,
    "vienna_weekends.csv": 1799,
}


def row_count_report(per_file_meta: list[dict[str, Any]]) -> pd.DataFrame:
    """Compare actual row counts against the source-of-truth counts.

    Returns a DataFrame with one row per file, showing:
      - expected vs actual rows
      - match (bool)
      - delta (actual - expected)
    """
    rows = []
    total_actual = 0
    for m in per_file_meta:
        f = m["source_file"]
        expected = EXPECTED_FILE_COUNTS.get(f, -1)
        actual = m["row_count"]
        total_actual += actual
        rows.append(
            {
                "source_file": f,
                "city": m["city"],
                "day_type": m["day_type"],
                "expected_rows": expected,
                "actual_rows": actual,
                "delta": actual - expected,
                "match": actual == expected,
            }
        )
    # Add summary row
    rows.append(
        {
            "source_file": "TOTAL",
            "city": "—",
            "day_type": "—",
            "expected_rows": EXPECTED_TOTAL_ROWS,
            "actual_rows": total_actual,
            "delta": total_actual - EXPECTED_TOTAL_ROWS,
            "match": total_actual == EXPECTED_TOTAL_ROWS,
        }
    )
    df = pd.DataFrame(rows)
    return df


def null_report(df: pd.DataFrame) -> pd.DataFrame:
    """Null count and null percentage per original column (excludes lineage cols).

    Returns a DataFrame sorted by null_count descending.
    The raw data has ZERO nulls — any non-zero entry here is a pipeline bug.
    """
    orig_cols = [c for c in EXPECTED_COLUMNS if c in df.columns]
    null_counts = df[orig_cols].isna().sum()
    pct = (null_counts / len(df) * 100).round(4)
    report = pd.DataFrame(
        {"column": orig_cols, "null_count": null_counts.values, "null_pct": pct.values}
    ).sort_values("null_count", ascending=False)
    report["has_nulls"] = report["null_count"] > 0
    return report.reset_index(drop=True)


def null_report_per_file(per_file_meta: list[dict[str, Any]]) -> pd.DataFrame:
    """Per-file null totals (across all original columns)."""
    rows = [
        {
            "source_file": m["source_file"],
            "city": m["city"],
            "day_type": m["day_type"],
            "row_count": m["row_count"],
            "null_count_total": m["null_count"],
            "all_clean": m["null_count"] == 0,
        }
        for m in per_file_meta
    ]
    return pd.DataFrame(rows)


def duplicate_scan(df: pd.DataFrame) -> dict:
    """Check for duplicate rows on the original 20 columns (excluding lineage).

    Returns:
      - total_rows: total rows in df.
      - duplicate_count: number of fully duplicated rows (excl. source index).
      - has_duplicates: bool.
      - sample: first few duplicate rows if any exist.
    """
    check_cols = [c for c in EXPECTED_COLUMNS if c != "Unnamed: 0" and c in df.columns]
    dup_mask = df[check_cols].duplicated()
    dup_count = int(dup_mask.sum())
    return {
        "total_rows": len(df),
        "duplicate_count": dup_count,
        "has_duplicates": dup_count > 0,
        "sample": df[dup_mask].head(5) if dup_count > 0 else pd.DataFrame(),
    }
