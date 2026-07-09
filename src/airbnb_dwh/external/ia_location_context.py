"""Inside Airbnb LOCATION-CONTEXT enrichment — micro-neighborhood current-market
aggregates around each historical listing's coordinates (Phase 4G, refined 4G-a2).

Merge level: COORDINATE (radius aggregation), like OSM. Match confidence:
AGGREGATE ONLY — this is deliberately NOT a listing match.

  For every one of the 51,707 historical rows, aggregate the CURRENT Inside
  Airbnb listings around the row's lat/lng. The primary window is the first
  radius tier (300 m); rows with fewer than `min_neighbors` current listings
  fall back to the next tiers (500 m, then 1000 m), and the tier actually
  used is recorded per row in `ia_context_radius_m` /
  `ia_context_coverage_status` — window widening with full disclosure,
  never imputation. Rows short of `min_neighbors` even at the widest tier
  keep NULL aggregates (status `insufficient_neighbors`).

  The result describes "the current market around this 2021 listing's
  location" — the same temporal stance as the OSM "today" POIs (A-005).
  It never claims the 2021 listing still exists, and no single current
  listing's attributes are ever copied onto a historical row (A-022).

  Both coordinate sets are Airbnb-approximate (locations are anonymized by
  up to ~150 m upstream). `ia_context_nearest_listing_m` is a transparency
  metric only — small values are NOT evidence of listing identity.

Columns produced (15, all prefixed ia_context_):
  ia_context_listing_count               listings within the used radius (at
                                         the widest tier when insufficient)
  ia_context_nearest_listing_m           distance to nearest current listing
  ia_context_radius_m                    tier used: 300/500/1000; NULL when
                                         insufficient at every tier
  ia_context_coverage_status             ok_300m / ok_500m / ok_1000m /
                                         insufficient_neighbors
  ia_context_median_rating_current       median review_scores_rating (0-5)
  ia_context_median_review_count_current median number_of_reviews
  ia_context_superhost_share_current     share host_is_superhost == 't'
  ia_context_entire_home_share_current   share room_type == Entire home/apt
  ia_context_median_price_local_current  median nightly price, LOCAL currency
                                         (A-011); Paris NULL upstream (A-013)
  ia_context_price_currency              EUR/GBP/HUF — present iff the price
                                         is present (row-consistent; A-011)
  ia_context_price_index_city_current    radius median price ÷ CITYWIDE IA
                                         median price — same currency, so
                                         unitless; the only price signal meant
                                         for Power BI visuals
  ia_context_median_availability_365_current  median days available/365
  ia_context_median_min_nights_current   median minimum nights
  ia_context_median_amenity_count_current median len(amenities) — counts
                                         only, no amenity lists copied
  ia_context_neighbourhood               majority neighbourhood_cleansed among
                                         neighbors — neighbor-inferred display
                                         text, not an address

Inputs are the ALREADY-CACHED detailed exports
data/external/insideairbnb/{city}_listings.csv.gz (downloaded by the
city-aggregate step that runs earlier in build_external). Zero network calls
here; a missing cache yields NULLs for that city with a warning, never a
pipeline failure.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from airbnb_dwh.logging_setup import get_logger

from .insideairbnb_fetch import _parse_price
from .osm_enrich import EARTH_RADIUS_M

log = get_logger(__name__)

DEFAULT_RADII_M: tuple[float, ...] = (300.0, 500.0, 1000.0)
DEFAULT_MIN_NEIGHBORS = 5

STATUS_INSUFFICIENT = "insufficient_neighbors"

# IA prices are in the listing's LOCAL currency (A-011). Paris has no price
# data upstream (A-013), so no currency label applies there.
CITY_PRICE_CURRENCY: dict[str, str | None] = {
    "amsterdam": "EUR", "athens": "EUR", "barcelona": "EUR", "berlin": "EUR",
    "budapest": "HUF", "lisbon": "EUR", "london": "GBP", "paris": None,
    "rome": "EUR", "vienna": "EUR",
}

IA_CONTEXT_COLS = [
    "ia_context_listing_count",
    "ia_context_nearest_listing_m",
    "ia_context_radius_m",
    "ia_context_coverage_status",
    "ia_context_median_rating_current",
    "ia_context_median_review_count_current",
    "ia_context_superhost_share_current",
    "ia_context_entire_home_share_current",
    "ia_context_median_price_local_current",
    "ia_context_price_currency",
    "ia_context_price_index_city_current",
    "ia_context_median_availability_365_current",
    "ia_context_median_min_nights_current",
    "ia_context_median_amenity_count_current",
    "ia_context_neighbourhood",
]

# Numeric aggregate columns that are NULL when neighbors are insufficient.
_NUMERIC_AGG_COLS = [
    "ia_context_median_rating_current",
    "ia_context_median_review_count_current",
    "ia_context_superhost_share_current",
    "ia_context_entire_home_share_current",
    "ia_context_median_price_local_current",
    "ia_context_price_index_city_current",
    "ia_context_median_availability_365_current",
    "ia_context_median_min_nights_current",
    "ia_context_median_amenity_count_current",
]

_IA_NEEDED = [
    "latitude", "longitude", "review_scores_rating", "number_of_reviews",
    "host_is_superhost", "room_type", "price", "availability_365",
    "minimum_nights", "amenities", "neighbourhood_cleansed",
]


def _amenities_count(raw: object) -> float:
    """len() of the amenities JSON array; NaN when unparseable/missing."""
    if not isinstance(raw, str) or not raw.startswith("["):
        return np.nan
    try:
        return float(len(json.loads(raw)))
    except (ValueError, TypeError):
        return np.nan


def _load_city_ia(cache_path: Path, city: str) -> pd.DataFrame | None:
    """Cached detailed IA export → numeric feature frame (lat/lng required)."""
    if not cache_path.exists() or cache_path.stat().st_size == 0:
        log.warning("IA location context: no cache for %s (%s) — columns NULL. "
                    "The city-aggregate IA step normally downloads it first.",
                    city, cache_path.name)
        return None
    try:
        ia = pd.read_csv(cache_path, compression="gzip", low_memory=False,
                         usecols=lambda c: c in _IA_NEEDED)
    except Exception as exc:
        log.warning("IA location context: cache read failed for %s: %s — NULL", city, exc)
        return None

    ia = ia.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    if ia.empty:
        log.warning("IA location context: %s cache has no coordinates — NULL", city)
        return None

    out = pd.DataFrame({
        "lat": pd.to_numeric(ia["latitude"], errors="coerce"),
        "lng": pd.to_numeric(ia["longitude"], errors="coerce"),
        "score": pd.to_numeric(ia.get("review_scores_rating"), errors="coerce"),
        "reviews": pd.to_numeric(ia.get("number_of_reviews"), errors="coerce"),
        "superhost": (ia.get("host_is_superhost") == "t").astype(float),
        "entire": (ia.get("room_type") == "Entire home/apt").astype(float),
        "price": _parse_price(ia["price"]) if "price" in ia.columns else np.nan,
        "avail365": pd.to_numeric(ia.get("availability_365"), errors="coerce"),
        "min_nights": pd.to_numeric(ia.get("minimum_nights"), errors="coerce"),
        "amenities_n": ia["amenities"].map(_amenities_count)
                       if "amenities" in ia.columns else np.nan,
        "nbhd_raw": (ia["neighbourhood_cleansed"]
                     if "neighbourhood_cleansed" in ia.columns else None),
    }).dropna(subset=["lat", "lng"]).reset_index(drop=True)

    # Scale guard: modern exports are 0-5. If an upstream export ever reverts
    # to the old 0-100 scale, NULL the column rather than mixing scales.
    max_score = out["score"].max()
    if pd.notna(max_score) and max_score > 5.05:
        log.warning("IA location context: %s review scores look 0-100 scaled "
                    "(max=%.1f) — score column set NULL, not rescaled", city, max_score)
        out["score"] = np.nan

    codes, uniques = pd.factorize(out["nbhd_raw"])  # NaN -> code -1
    out["nbhd_code"] = codes
    out = out.drop(columns=["nbhd_raw"])
    out.attrs["nbhd_uniques"] = list(uniques)  # set after drop (attrs may not survive it)
    return out


def enrich_ia_location_context(
    df: pd.DataFrame,
    ia_cache_dir: Path,
    radii_m: tuple[float, ...] | list[float] = DEFAULT_RADII_M,
    min_neighbors: int = DEFAULT_MIN_NEIGHBORS,
) -> pd.DataFrame:
    """Append the 15 ia_context_* columns to the listings frame.

    Row count and every existing column (real_sum included) are untouched —
    the same contract as enrich_osm.
    """
    ia_cache_dir = Path(ia_cache_dir)
    radii_m = tuple(float(r) for r in radii_m)
    n = len(df)

    result: dict[str, np.ndarray] = {
        "ia_context_listing_count": np.zeros(n, dtype=np.int32),
        "ia_context_nearest_listing_m": np.full(n, np.nan, dtype=np.float64),
        "ia_context_radius_m": np.full(n, np.nan, dtype=np.float64),
        "ia_context_coverage_status": np.full(n, STATUS_INSUFFICIENT, dtype=object),
        "ia_context_price_currency": np.full(n, None, dtype=object),
        "ia_context_neighbourhood": np.full(n, None, dtype=object),
    }
    for col in _NUMERIC_AGG_COLS:
        result[col] = np.full(n, np.nan, dtype=np.float64)

    tier_totals: dict[float, int] = {r: 0 for r in radii_m}
    for city, labels in df.groupby("city").groups.items():
        # result arrays are POSITIONAL — map index labels to positions so the
        # code stays correct even if df arrives with a non-default index.
        idx = df.index.get_indexer(labels)
        ia = _load_city_ia(ia_cache_dir / f"{city}_listings.csv.gz", str(city))
        if ia is None:
            continue

        tree = BallTree(np.radians(ia[["lat", "lng"]].to_numpy()), metric="haversine")
        pts = np.radians(df.iloc[idx][["lat", "lng"]].to_numpy(dtype=float))

        near_dist, _ = tree.query(pts, k=1)
        result["ia_context_nearest_listing_m"][idx] = near_dist[:, 0] * EARTH_RADIUS_M

        score = ia["score"].to_numpy()
        reviews = ia["reviews"].to_numpy()
        superhost = ia["superhost"].to_numpy()
        entire = ia["entire"].to_numpy()
        price = ia["price"].to_numpy(dtype=float)
        avail = ia["avail365"].to_numpy()
        min_ngt = ia["min_nights"].to_numpy()
        amen = ia["amenities_n"].to_numpy(dtype=float)
        nbhd = ia["nbhd_code"].to_numpy()
        uniques = ia.attrs["nbhd_uniques"]
        currency = CITY_PRICE_CURRENCY.get(str(city))

        # Citywide median price — denominator of the unitless price index.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="All-NaN slice encountered",
                                    category=RuntimeWarning)
            city_median_price = np.nanmedian(price)

        # Tiered neighbor search: start at the first tier; re-query only the
        # still-sparse rows at each wider tier. Per-row tier is recorded.
        neighbors: list[np.ndarray | None] = [None] * len(idx)
        used_radius = np.full(len(idx), np.nan)
        pending = np.arange(len(idx))
        for r in radii_m:
            if len(pending) == 0:
                break
            found = tree.query_radius(pts[pending], r=r / EARTH_RADIUS_M)
            still: list[int] = []
            for p, nb in zip(pending, found):
                neighbors[p] = nb
                if len(nb) >= min_neighbors:
                    used_radius[p] = r
                else:
                    still.append(p)
            pending = np.asarray(still, dtype=int)

        city_tiers: dict[float, int] = {r: 0 for r in radii_m}
        with warnings.catch_warnings():
            # nanmedian over an all-NaN neighbor slice (e.g. Paris prices,
            # A-013) correctly yields NaN — silence only that benign warning.
            warnings.filterwarnings("ignore", message="All-NaN slice encountered",
                                    category=RuntimeWarning)
            for local_pos, row_pos in enumerate(idx):
                nb = neighbors[local_pos]
                # count within the used tier (widest tier when insufficient)
                result["ia_context_listing_count"][row_pos] = len(nb)
                r_used = used_radius[local_pos]
                if np.isnan(r_used):
                    continue  # insufficient at every tier — aggregates stay NULL
                city_tiers[r_used] += 1
                result["ia_context_radius_m"][row_pos] = r_used
                result["ia_context_coverage_status"][row_pos] = f"ok_{int(r_used)}m"
                result["ia_context_median_rating_current"][row_pos] = np.nanmedian(score[nb])
                result["ia_context_median_review_count_current"][row_pos] = np.nanmedian(reviews[nb])
                result["ia_context_superhost_share_current"][row_pos] = np.nanmean(superhost[nb])
                result["ia_context_entire_home_share_current"][row_pos] = np.nanmean(entire[nb])
                med_price = np.nanmedian(price[nb])
                if not np.isnan(med_price):
                    result["ia_context_median_price_local_current"][row_pos] = med_price
                    result["ia_context_price_currency"][row_pos] = currency
                    if not np.isnan(city_median_price) and city_median_price > 0:
                        result["ia_context_price_index_city_current"][row_pos] = (
                            med_price / city_median_price
                        )
                result["ia_context_median_availability_365_current"][row_pos] = np.nanmedian(avail[nb])
                result["ia_context_median_min_nights_current"][row_pos] = np.nanmedian(min_ngt[nb])
                result["ia_context_median_amenity_count_current"][row_pos] = np.nanmedian(amen[nb])
                codes = nbhd[nb]
                codes = codes[codes >= 0]
                if len(codes):
                    result["ia_context_neighbourhood"][row_pos] = uniques[
                        np.bincount(codes).argmax()
                    ]

        covered = sum(city_tiers.values())
        for r in radii_m:
            tier_totals[r] += city_tiers[r]
        log.info("IA location context: %-10s IA listings=%6d | covered %d/%d "
                 "(%.1f%%) — tiers %s",
                 city, len(ia), covered, len(idx), 100 * covered / len(idx),
                 {f"{int(r)}m": c for r, c in city_tiers.items()})

    out = df.copy()
    out["ia_context_listing_count"] = result["ia_context_listing_count"].astype("int32")
    out["ia_context_nearest_listing_m"] = result["ia_context_nearest_listing_m"].astype("float32")
    out["ia_context_radius_m"] = pd.array(
        [None if np.isnan(v) else int(v) for v in result["ia_context_radius_m"]],
        dtype="Int16",
    )
    for col in ("ia_context_coverage_status", "ia_context_price_currency",
                "ia_context_neighbourhood"):
        out[col] = pd.Series(result[col], index=df.index, dtype="object")
    for col in _NUMERIC_AGG_COLS:
        out[col] = pd.Series(result[col], index=df.index).astype("float32")
    out = out[list(df.columns) + IA_CONTEXT_COLS]  # stable, documented order

    total_covered = sum(tier_totals.values())
    log.info("IA location context: %d/%d rows (%.2f%%) covered — tiers %s; "
             "%d rows insufficient at every tier",
             total_covered, n, 100 * total_covered / n,
             {f"{int(r)}m": c for r, c in tier_totals.items()}, n - total_covered)
    return out
