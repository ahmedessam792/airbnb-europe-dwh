"""Current-sample source handling for the Gold load (Phase 4C EGP + Phase 4D EUR).

Isolates the canonical current-sample parquet paths and the shape of their Silver
staging frames, so the current-market concern stays separate from the historical
pipeline. Two additive samples:
  - EGP full (2,685 rows) — audit/cross-check, snapshot_sk=1.
  - EUR full (~2,752 rows) — CANONICAL for the Power BI comparison, snapshot_sk=2.
Selenium v2 is a fallback and is NOT loaded to Gold.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from airbnb_dwh.config import PROJECT_ROOT

_PW_DIR = PROJECT_ROOT / "data" / "external" / "airbnb_current_sample_playwright"

CANONICAL_CURRENT_SAMPLE = _PW_DIR / "airbnb_current_price_sample_full.parquet"          # EGP
CANONICAL_CURRENT_SAMPLE_EUR = _PW_DIR / "airbnb_current_price_sample_eur_full.parquet"  # EUR

# Fallback / cross-check only — never loaded to Gold.
FALLBACK_SELENIUM_V2 = (
    PROJECT_ROOT / "data" / "external" / "airbnb_current_sample"
    / "airbnb_current_price_sample.parquet"
)

# The 16 columns of the current-sample staging tables, in table order (same for EGP/EUR).
STAGING_COLUMNS = [
    "city", "room_type", "scrape_date", "check_in_date", "check_out_date",
    "guests", "current_price", "currency", "price_per_night",
    "source_name", "source_url_hash", "listing_title_hash",
    "sample_rank", "scrape_method", "coverage_status", "notes",
]


def read_current_sample(path: Path | None = None) -> pd.DataFrame:
    """Read the canonical EGP current-sample parquet (Playwright full)."""
    src = path or CANONICAL_CURRENT_SAMPLE
    if not src.exists():
        raise FileNotFoundError(
            f"Canonical current sample not found: {src}\n"
            "Run the Phase 4C full collection first."
        )
    return pd.read_parquet(src)


def read_current_sample_eur(path: Path | None = None) -> pd.DataFrame:
    """Read the canonical EUR current-sample parquet (Playwright EUR full)."""
    src = path or CANONICAL_CURRENT_SAMPLE_EUR
    if not src.exists():
        raise FileNotFoundError(
            f"Canonical EUR current sample not found: {src}\n"
            "Run the Phase 4D full EUR collection first "
            "(build_playwright_sample --full --currency EUR)."
        )
    return pd.read_parquet(src)


def prepare_current_staging(current: pd.DataFrame) -> pd.DataFrame:
    """Return the frame shaped for silver.airbnb_current_sample (dates as date)."""
    df = current.copy()
    for col in ("scrape_date", "check_in_date", "check_out_date"):
        df[col] = pd.to_datetime(df[col]).dt.date
    return df[STAGING_COLUMNS].copy()
