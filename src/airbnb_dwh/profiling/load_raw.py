"""Load the 20 raw Kaggle CSVs and derive city / day_type from filenames.

This is the only place in the codebase where filenames are parsed for metadata.
Bronze ingestion (Phase 2) will call the same logic — keeping one source of truth.
"""

from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

import pandas as pd

# The 20 original column names exactly as they appear in the raw files.
EXPECTED_COLUMNS: list[str] = [
    "Unnamed: 0", "realSum", "room_type", "room_shared", "room_private",
    "person_capacity", "host_is_superhost", "multi", "biz",
    "cleanliness_rating", "guest_satisfaction_overall", "bedrooms",
    "dist", "metro_dist", "attr_index", "attr_index_norm",
    "rest_index", "rest_index_norm", "lng", "lat",
]

KNOWN_CITIES: list[str] = [
    "amsterdam", "athens", "barcelona", "berlin", "budapest",
    "lisbon", "london", "paris", "rome", "vienna",
]

# Map filename suffix → canonical day_type value used everywhere downstream.
DAY_TYPE_MAP: dict[str, str] = {"weekdays": "weekday", "weekends": "weekend"}

SNAPSHOT_YEAR: int = 2021

_FILENAME_RE = re.compile(r"^([a-z]+)_(weekdays|weekends)\.csv$")


def parse_filename(filename: str) -> tuple[str, str]:
    """Return (city, raw_suffix) extracted from a raw CSV filename.

    Raises ValueError for filenames that don't match the expected pattern.
    """
    m = _FILENAME_RE.match(Path(filename).name)
    if not m:
        raise ValueError(
            f"Filename '{filename}' does not match expected pattern "
            "'{{city}}_{{weekdays|weekends}}.csv'"
        )
    city, suffix = m.group(1), m.group(2)
    if city not in KNOWN_CITIES:
        raise ValueError(f"Unknown city '{city}' parsed from '{filename}'")
    return city, suffix


def load_single(path: Path | str) -> pd.DataFrame:
    """Read one raw CSV and add the four lineage columns.

    Lineage columns added:
      - source_file: basename of the CSV (e.g. 'london_weekends.csv')
      - source_row_id: original per-file index (the 'Unnamed: 0' column value)
      - city: derived from filename ('london')
      - day_type: canonical 'weekday' or 'weekend' (from 'weekdays'/'weekends' suffix)
      - snapshot_year: always 2021 — the dataset is a static snapshot

    The raw data is NOT altered in any other way here.
    """
    path = Path(path)
    city, suffix = parse_filename(path.name)
    day_type = DAY_TYPE_MAP[suffix]

    df = pd.read_csv(path)

    df["source_file"] = path.name
    df["source_row_id"] = df["Unnamed: 0"]
    df["city"] = city
    df["day_type"] = day_type
    df["snapshot_year"] = SNAPSHOT_YEAR

    return df


def load_all(raw_dir: Path | str | None = None) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Load all 20 raw CSVs from raw_dir.

    Returns:
        combined: single DataFrame of all rows (with lineage columns).
        per_file_meta: list of dicts with per-file statistics — useful for
            quality reports and row-count reconciliation.

    If raw_dir is None, falls back to the path from config.yaml.
    """
    if raw_dir is None:
        from airbnb_dwh.config import path as cfg_path
        raw_dir = cfg_path("raw")
    raw_dir = Path(raw_dir)

    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {raw_dir}")

    frames: list[pd.DataFrame] = []
    meta: list[dict[str, Any]] = []

    for f in csv_files:
        df = load_single(f)
        frames.append(df)
        meta.append(
            {
                "source_file": f.name,
                "city": df["city"].iloc[0],
                "day_type": df["day_type"].iloc[0],
                "row_count": len(df),
                "col_count": df.shape[1] - 5,  # 5 lineage cols added
                "null_count": int(df[EXPECTED_COLUMNS].isna().sum().sum()),
            }
        )

    combined = pd.concat(frames, ignore_index=True)
    return combined, meta
