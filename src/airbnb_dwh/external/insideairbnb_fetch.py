"""Inside Airbnb enrichment — city-level aggregate columns from current listings data.

Merge level: CITY-LEVEL aggregate only. Match confidence: LOW–MEDIUM.

  This source provides a current (not 2021) market signal for each city.
  It is NOT row-joined to the 2021 Kaggle snapshot — no listing_id exists
  for a match. The columns represent "how does the market look today vs 2021".

  Use case: Power BI page "2021 Snapshot vs Current Market Signal".

Columns produced (if data available):
  insideairbnb_median_price_current     — current median nightly price (USD)
  insideairbnb_listing_count_current    — number of active listings
  insideairbnb_entire_home_share_current — fraction of "Entire home/apt"
  insideairbnb_private_room_share_current — fraction of "Private room"
  insideairbnb_shared_room_share_current  — fraction of "Shared room"

Coverage: all 10 cities since 2026-06 (Budapest was added by Inside Airbnb —
  earlier runs had it NULL, see A-008). Paris price column is empty upstream
  (A-013) → price NULL, other Paris columns populated.
Prices are in the listing's LOCAL currency (per the Inside Airbnb data
  dictionary; the $ in exports is a technical artifact) — see A-011.
Other failures: log warning, set to NULL, continue. Pipeline never fails here.

Caching:
  Raw listings CSV cached as data/external/insideairbnb/{city}_listings.csv.gz.
  Re-runs skip download if the cache exists and is non-empty.

URL discovery:
  The Inside Airbnb data page (https://insideairbnb.com/get-the-data/) is
  fetched once to discover current download links. Links are matched to our
  cities by the city slug in city_reference.csv. The most recent date
  available for each city is used (ISO date format → alphabetical sort).
"""

from __future__ import annotations

import gzip
import io
import re
import time
from pathlib import Path

import pandas as pd
import requests
import truststore

from airbnb_dwh.logging_setup import get_logger

truststore.inject_into_ssl()

log = get_logger(__name__)

_DATA_PAGE_URL = "https://insideairbnb.com/get-the-data/"
_LINK_PATTERN = re.compile(
    r'href="(https?://data\.insideairbnb\.com/[^"]+/data/listings\.csv\.gz)"',
    re.IGNORECASE,
)
_REQUEST_TIMEOUT = 60
_INTER_DOWNLOAD_SLEEP = 3.0

_IA_COLS = [
    "insideairbnb_median_price_current",
    "insideairbnb_listing_count_current",
    "insideairbnb_entire_home_share_current",
    "insideairbnb_private_room_share_current",
    "insideairbnb_shared_room_share_current",
]

_NULL_ROW: dict[str, None] = {col: None for col in _IA_COLS}


def fetch_insideairbnb(
    slug_lookup: dict[str, str | None],
    cache_dir: Path,
) -> pd.DataFrame:
    """Fetch Inside Airbnb city aggregates and return a city-level DataFrame.

    Parameters
    ----------
    slug_lookup : dict[str, str | None]
        Maps city name → inside_airbnb_slug (or None for Budapest).
    cache_dir : Path
        Directory for cached CSV files (data/external/insideairbnb/).

    Returns
    -------
    pd.DataFrame
        Index: city. Columns: 5 Inside Airbnb aggregate columns.
        NULL for cities without coverage (Budapest) or failed downloads.
    """
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Discover download URLs from the data page
    url_map = _discover_city_urls(slug_lookup)

    rows: dict[str, dict[str, float | None]] = {}

    for city, slug in slug_lookup.items():
        if slug is None:
            log.info("Inside Airbnb: %s — not covered (Budapest), setting NULL", city)
            rows[city] = dict(_NULL_ROW)
            continue

        cache_path = cache_dir / f"{city}_listings.csv.gz"
        download_url = url_map.get(slug)

        raw_df = _load_or_download(city, download_url, cache_path)
        if raw_df is None:
            log.warning("Inside Airbnb: %s — download/parse failed, setting NULL", city)
            rows[city] = dict(_NULL_ROW)
        else:
            rows[city] = _aggregate(raw_df)
            log.info(
                "Inside Airbnb: %s — %d listings, "
                "median price $%.0f, "
                "entire_home %.1f%%",
                city,
                rows[city].get("insideairbnb_listing_count_current") or 0,
                rows[city].get("insideairbnb_median_price_current") or 0,
                (rows[city].get("insideairbnb_entire_home_share_current") or 0) * 100,
            )

        time.sleep(_INTER_DOWNLOAD_SLEEP)

    result = pd.DataFrame.from_dict(rows, orient="index")
    result.index.name = "city"
    for col in _IA_COLS:
        if col not in result.columns:
            result[col] = None
        result[col] = result[col].astype("float32")

    covered = result[[c for c in _IA_COLS if "count" in c]].notna().sum().iloc[0]
    log.info(
        "Inside Airbnb: %d/%d cities with data (NULL only if download failed)",
        covered, len(result),
    )
    return result


# ---------------------------------------------------------------------- #
# Internal helpers                                                        #
# ---------------------------------------------------------------------- #

def _discover_city_urls(slug_lookup: dict[str, str | None]) -> dict[str, str]:
    """Fetch the Inside Airbnb data page and extract city download URLs.

    Returns dict mapping city_slug → latest listings CSV URL.
    On any failure, returns an empty dict (all cities will be NULL).
    """
    try:
        resp = requests.get(_DATA_PAGE_URL, timeout=_REQUEST_TIMEOUT,
                             headers={"User-Agent": "Mozilla/5.0 (portfolio research)"})
        resp.raise_for_status()
        # Force UTF-8: the page omits a charset header, so requests guesses
        # ISO-8859-1 and mojibakes non-ASCII URLs (e.g. Budapest's
        # közép-magyarország path → double-encoded %C3%83%C2%B6 → 404/403).
        resp.encoding = "utf-8"
        html = resp.text
    except Exception as exc:
        log.warning("Inside Airbnb data page unavailable: %s — all cities will be NULL", exc)
        return {}

    all_links = _LINK_PATTERN.findall(html)
    log.info("Inside Airbnb: found %d listing CSV links on data page", len(all_links))

    # Group links by city slug; take the alphabetically-latest date (ISO format)
    url_map: dict[str, str] = {}
    for link in all_links:
        for slug in (v for v in slug_lookup.values() if v):
            if f"/{slug}/" in link.lower():
                existing = url_map.get(slug, "")
                if link > existing:
                    url_map[slug] = link

    matched = sum(1 for v in slug_lookup.values() if v and v in url_map)
    log.info(
        "Inside Airbnb URL discovery: matched %d/%d cities",
        matched, sum(1 for v in slug_lookup.values() if v),
    )
    return url_map


def _load_or_download(
    city: str,
    url: str | None,
    cache_path: Path,
) -> pd.DataFrame | None:
    """Return DataFrame from cache or by downloading from url."""
    if cache_path.exists() and cache_path.stat().st_size > 1000:
        try:
            df = pd.read_csv(cache_path, compression="gzip", low_memory=False)
            log.info("Inside Airbnb cache hit: %s (%d rows)", cache_path.name, len(df))
            return df
        except Exception as exc:
            log.warning("Cache read failed for %s: %s — re-downloading", city, exc)

    if not url:
        log.warning("Inside Airbnb: no URL found for %s", city)
        return None

    try:
        resp = requests.get(url, timeout=_REQUEST_TIMEOUT * 2,
                             headers={"User-Agent": "Mozilla/5.0 (portfolio research)"})
        resp.raise_for_status()
        raw_bytes = resp.content

        # Save compressed cache
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(raw_bytes)

        df = pd.read_csv(io.BytesIO(raw_bytes), compression="gzip", low_memory=False)
        log.info("Inside Airbnb downloaded: %s (%d rows, %.1f KB)", city, len(df),
                 len(raw_bytes) / 1024)
        return df

    except Exception as exc:
        log.warning("Inside Airbnb download failed for %s (%s): %s", city, url, exc)
        return None


def _parse_price(series: pd.Series) -> pd.Series:
    """Convert price strings like '$1,234.56' to float."""
    return (
        series.astype(str)
        .str.replace(r"[\$,]", "", regex=True)
        .pipe(pd.to_numeric, errors="coerce")
    )


def _aggregate(df: pd.DataFrame) -> dict[str, float | None]:
    """Compute 5 city-level aggregate columns from a listings DataFrame."""
    agg: dict[str, float | None] = {}

    # Listing count
    agg["insideairbnb_listing_count_current"] = float(len(df))

    # Price — columns vary by scrape version: 'price', 'Price', 'price_usd'
    price_col = next((c for c in df.columns if c.lower() == "price"), None)
    if price_col:
        prices = _parse_price(df[price_col]).dropna()
        agg["insideairbnb_median_price_current"] = float(prices.median()) if len(prices) else None
    else:
        agg["insideairbnb_median_price_current"] = None

    # Room type shares
    rt_col = next((c for c in df.columns if c.lower() == "room_type"), None)
    if rt_col:
        vc = df[rt_col].value_counts(normalize=True)
        agg["insideairbnb_entire_home_share_current"] = float(
            vc.get("Entire home/apt", vc.get("Entire Home/Apt", 0.0))
        )
        agg["insideairbnb_private_room_share_current"] = float(
            vc.get("Private room", vc.get("Private Room", 0.0))
        )
        agg["insideairbnb_shared_room_share_current"] = float(
            vc.get("Shared room", vc.get("Shared Room", 0.0))
        )
    else:
        for k in ("entire_home", "private_room", "shared_room"):
            agg[f"insideairbnb_{k}_share_current"] = None

    return agg
