"""Shared fixtures for the test suite."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from airbnb_dwh.config import path as cfg_path


BRONZE_PARQUET = cfg_path("bronze") / "listings.parquet"


@pytest.fixture(scope="session")
def bronze_df() -> pd.DataFrame:
    """Load the Bronze parquet once per test session."""
    return pd.read_parquet(BRONZE_PARQUET)
