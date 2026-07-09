"""SQL Server load helpers for the Gold warehouse (pyodbc / SQLAlchemy).

CREATE is done by the sql/ DDL scripts (run once, manually). This module does
the LOAD: it truncates in FK-safe order and bulk-inserts the deterministic
frames built by dimensions.py. It never runs CREATE DDL and never DROPs.

Connection comes from airbnb_dwh.config.sqlserver_conn_str() (Windows auth by
default). Nothing here runs automatically — build_gold.py only connects when
called with --load.
"""

from __future__ import annotations

import urllib.parse

import pandas as pd

from airbnb_dwh.config import sqlserver_conn_str
from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)

# FK-safe delete order: ListingLocationContext FIRST (it FK-references
# FactListing), then facts, then dims. Silver staging is independent.
_FACT_TABLES = [
    "gold.ListingLocationContext",
    "gold.FactListing", "gold.FactCurrentMarketSample", "gold.FactCurrentMarketSampleEur",
]
_DIM_TABLES = [
    "gold.DimCity", "gold.DimRoomType", "gold.DimHostProfile", "gold.DimDayType",
    "gold.DimLocationBand", "gold.DimDatasetSnapshot", "gold.DimCurrentSampleSnapshot",
]
_STAGING_TABLES = [
    "silver.listings_enriched", "silver.airbnb_current_sample",
    "silver.airbnb_current_sample_eur",
]


def get_engine():
    """SQLAlchemy engine over pyodbc with fast_executemany for bulk inserts."""
    from sqlalchemy import create_engine

    odbc = urllib.parse.quote_plus(sqlserver_conn_str())
    url = f"mssql+pyodbc:///?odbc_connect={odbc}"
    return create_engine(url, fast_executemany=True)


def prepare_listings_staging(enriched: pd.DataFrame) -> pd.DataFrame:
    """Shape the raw enriched parquet for silver.listings_enriched insertion.

    Two binding fixes needed before to_sql / fast_executemany:
      1. ingestion_timestamp_utc is tz-aware (datetime64[us, UTC]); pyodbc would
         bind it as an undersized STRING and truncate ("right truncation"). We
         drop the tz to naive UTC so it binds as a real SQL datetime (DATETIME2).
         Values are all UTC, so this is lossless.
      2. price_band / dist_band / metro_band are pandas 'category'; convert to
         plain strings so to_sql binds them as NVARCHAR cleanly.
    """
    df = enriched.copy()

    ts = df["ingestion_timestamp_utc"]
    if getattr(ts.dtype, "tz", None) is not None:
        df["ingestion_timestamp_utc"] = ts.dt.tz_convert("UTC").dt.tz_localize(None)

    for col in ("price_band", "dist_band", "metro_band"):
        if str(df[col].dtype) == "category":
            df[col] = df[col].astype(str)

    # pyarrow-backed 'str'/'string' -> object so pyodbc binds NVARCHAR predictably
    for col in df.columns:
        if str(df[col].dtype) in ("str", "string"):
            df[col] = df[col].astype(object)

    return _nullable_ints_to_object(df)


def _nullable_ints_to_object(df: pd.DataFrame) -> pd.DataFrame:
    """pandas nullable IntXX (e.g. ia_context_radius_m, Int16 with real values
    AND <NA>) -> object int/None so fast_executemany binds NULLs cleanly."""
    for col in df.columns:
        if str(df[col].dtype).startswith("Int"):
            df[col] = df[col].astype(object).where(df[col].notna(), None)
    return df


def _text_dtypes(df: pd.DataFrame) -> dict:
    """Explicit NVARCHAR binding for every text column so fast_executemany never
    undersizes a string buffer. The server column still enforces its real length;
    a generous 256 (max observed value is a 64-char hash) is pure binding headroom.
    """
    from sqlalchemy.types import NVARCHAR

    return {c: NVARCHAR(256) for c in df.columns
            if df[c].dtype == object or str(df[c].dtype) in ("str", "string")}


def _delete_all(conn, tables: list[str]) -> None:
    from sqlalchemy import text

    for t in tables:
        conn.execute(text(f"DELETE FROM {t};"))
        log.info("cleared %s", t)


def _append(conn, df: pd.DataFrame, schema: str, table: str) -> None:
    df.to_sql(table, conn, schema=schema, if_exists="append",
              index=False, chunksize=1000, method=None, dtype=_text_dtypes(df))
    log.info("loaded %-38s %6d rows", f"{schema}.{table}", len(df))


def load_all(engine, frames: dict[str, pd.DataFrame]) -> None:
    """Idempotent full reload: clear facts -> dims -> staging, then reload
    staging -> dims -> facts in one transaction.

    `frames` keys: silver_listings, silver_current, silver_current_eur, dim_city,
    dim_room_type, dim_host_profile, dim_day_type, dim_location_band,
    dim_dataset_snapshot, dim_current_sample_snapshot, fact_listing,
    listing_location_context, fact_current, fact_current_eur.
    """
    with engine.begin() as conn:
        # 1. clear (FK-safe)
        _delete_all(conn, _FACT_TABLES)
        _delete_all(conn, _DIM_TABLES)
        _delete_all(conn, _STAGING_TABLES)

        # 2. silver staging (raw parquet mirrors)
        _append(conn, prepare_listings_staging(frames["silver_listings"]),
                "silver", "listings_enriched")
        _append(conn, frames["silver_current"], "silver", "airbnb_current_sample")
        _append(conn, frames["silver_current_eur"], "silver", "airbnb_current_sample_eur")

        # 3. dimensions
        _append(conn, frames["dim_city"], "gold", "DimCity")
        _append(conn, frames["dim_room_type"], "gold", "DimRoomType")
        _append(conn, frames["dim_host_profile"], "gold", "DimHostProfile")
        _append(conn, frames["dim_day_type"], "gold", "DimDayType")
        _append(conn, frames["dim_location_band"], "gold", "DimLocationBand")
        _append(conn, frames["dim_dataset_snapshot"], "gold", "DimDatasetSnapshot")
        _append(conn, frames["dim_current_sample_snapshot"], "gold", "DimCurrentSampleSnapshot")

        # 4. facts (+ the 1:1 context extension AFTER FactListing — FK target)
        _append(conn, frames["fact_listing"], "gold", "FactListing")
        _append(conn, _nullable_ints_to_object(frames["listing_location_context"].copy()),
                "gold", "ListingLocationContext")
        _append(conn, frames["fact_current"], "gold", "FactCurrentMarketSample")
        _append(conn, frames["fact_current_eur"], "gold", "FactCurrentMarketSampleEur")

    log.info("Gold load complete.")
