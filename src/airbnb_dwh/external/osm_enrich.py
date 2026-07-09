"""OSM / Overpass enrichment — add per-listing POI counts via BallTree spatial join.

Strategy:
  - ONE Overpass query per city × category (≤70 total). NEVER per listing.
  - Raw JSON responses cached to data/external/osm/{city}_{category}.json.
    Re-runs skip network calls if the cache file exists and is non-empty.
  - BallTree (haversine metric) built locally from the cached POI coordinates.
    All 51,707 BallTree lookups are in-memory — no further HTTP calls.

Columns produced (8):
  poi_restaurants_500m, poi_cafes_500m, poi_bars_500m, poi_transit_stops_500m,
  poi_attractions_1km, poi_museums_1km, poi_parks_1km, poi_density_score

poi_density_score: min-max normalised log-sum across all 7 count columns (0–1).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
import truststore
from sklearn.neighbors import BallTree

# Patch ssl module to use Windows native certificate store (resolves corporate
# CA and intermediate cert issues that certifi's Mozilla bundle misses)
truststore.inject_into_ssl()

from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)

EARTH_RADIUS_M = 6_371_000.0

# ------------------------------------------------------------------ #
# Category definitions                                                 #
# ------------------------------------------------------------------ #

# Simple single-tag categories — (key, value, geometry_types)
_SIMPLE_CATS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "restaurants":  ("amenity", "restaurant", ("node", "way")),
    "cafes":        ("amenity", "cafe",        ("node", "way")),
    "bars":         ("amenity", "bar",         ("node", "way")),
    "attractions":  ("tourism", "attraction",  ("node", "way")),
    "museums":      ("tourism", "museum",      ("node", "way")),
}

# Multi-tag categories — raw QL union snippet, insert {bbox} placeholder
_MULTI_CATS: dict[str, str] = {
    "transit_stops": (
        "  node[highway=bus_stop]({bbox});\n"
        "  node[railway=station]({bbox});\n"
        "  node[railway=halt]({bbox});\n"
        "  node[railway=tram_stop]({bbox});\n"
        "  node[public_transport=stop_position]({bbox});\n"
        "  way[railway=station]({bbox});\n"
        "  relation[railway=station]({bbox});"
    ),
    "parks": (
        "  node[leisure=park]({bbox});\n"
        "  way[leisure=park]({bbox});\n"
        "  relation[leisure=park]({bbox});"
    ),
}

# Spatial join radius per category (metres)
_RADIUS_M: dict[str, float] = {
    "restaurants":   500.0,
    "cafes":         500.0,
    "bars":          500.0,
    "transit_stops": 500.0,
    "attractions":  1000.0,
    "museums":      1000.0,
    "parks":        1000.0,
}

# Output column names in the same order as CATEGORIES
_COL_NAMES: dict[str, str] = {
    "restaurants":   "poi_restaurants_500m",
    "cafes":         "poi_cafes_500m",
    "bars":          "poi_bars_500m",
    "transit_stops": "poi_transit_stops_500m",
    "attractions":   "poi_attractions_1km",
    "museums":       "poi_museums_1km",
    "parks":         "poi_parks_1km",
}

CATEGORY_ORDER = list(_COL_NAMES.keys())  # stable iteration order


# ------------------------------------------------------------------ #
# Public API                                                           #
# ------------------------------------------------------------------ #

def enrich_osm(
    df: pd.DataFrame,
    city_ref: pd.DataFrame,
    cache_dir: Path,
    overpass_url: str = "https://overpass-api.de/api/interpreter",
    inter_query_sleep: float = 2.0,
) -> pd.DataFrame:
    """Add 8 OSM POI columns to df.

    Parameters
    ----------
    df : pd.DataFrame
        Silver master DataFrame (must have 'city', 'lat', 'lng' columns).
    city_ref : pd.DataFrame
        city_reference.csv loaded as a DataFrame.
    cache_dir : Path
        Directory for OSM JSON caches (data/external/osm/).
    overpass_url : str
        Overpass API endpoint.
    inter_query_sleep : float
        Seconds to sleep between Overpass queries (be polite to the API).

    Returns
    -------
    pd.DataFrame
        df with 8 new columns appended.
    """
    cache_dir = Path(cache_dir)
    city_ref = city_ref.set_index("city") if "city" in city_ref.columns else city_ref

    result = df.copy()
    for col in _COL_NAMES.values():
        result[col] = 0

    cities = sorted(df["city"].unique())
    total_queries = len(cities) * len(CATEGORY_ORDER)
    fetched_count = 0

    for city in cities:
        bbox_row = city_ref.loc[city]
        bbox_str = (
            f"{bbox_row['bbox_min_lat']},{bbox_row['bbox_min_lng']},"
            f"{bbox_row['bbox_max_lat']},{bbox_row['bbox_max_lng']}"
        )
        city_mask = result["city"] == city
        lats = result.loc[city_mask, "lat"].to_numpy(dtype=float)
        lngs = result.loc[city_mask, "lng"].to_numpy(dtype=float)

        log.info("OSM enrichment — city: %s  (%d listings)", city, city_mask.sum())

        for category in CATEGORY_ORDER:
            cache_path = cache_dir / f"{city}_{category}.json"
            poi_coords = _load_or_fetch(
                city, category, bbox_str, cache_path, overpass_url
            )
            fetched_count += 1

            if poi_coords:
                counts = _count_within_radius(lats, lngs, poi_coords, _RADIUS_M[category])
            else:
                counts = np.zeros(city_mask.sum(), dtype=np.int32)

            result.loc[city_mask, _COL_NAMES[category]] = counts
            log.info(
                "  %s/%s: %d POIs cached, radius %.0fm, "
                "median count %.1f  [%d/%d queries done]",
                city, category, len(poi_coords), _RADIUS_M[category],
                float(np.median(counts)), fetched_count, total_queries,
            )

            if fetched_count < total_queries:
                time.sleep(inter_query_sleep)

    result["poi_density_score"] = _compute_density_score(result)
    return result


# ------------------------------------------------------------------ #
# Internal helpers                                                     #
# ------------------------------------------------------------------ #

def _load_or_fetch(
    city: str,
    category: str,
    bbox_str: str,
    cache_path: Path,
    overpass_url: str,
) -> list[tuple[float, float]]:
    """Return list of (lat, lon) tuples for POIs — from cache if available."""
    if cache_path.exists() and cache_path.stat().st_size > 10:
        with open(cache_path, encoding="utf-8") as f:
            data = json.load(f)
        coords = _extract_coords(data.get("elements", []))
        log.info("  cache hit: %s  (%d POIs)", cache_path.name, len(coords))
        return coords

    query = _build_query(bbox_str, category)
    log.info("  fetching Overpass: %s/%s", city, category)
    data = _overpass_fetch(query, overpass_url)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f)

    return _extract_coords(data.get("elements", []))


def _build_query(bbox_str: str, category: str) -> str:
    if category in _SIMPLE_CATS:
        key, val, geom_types = _SIMPLE_CATS[category]
        parts = "\n".join(
            f"  {g}[{key}={val}]({bbox_str});" for g in geom_types
        )
    else:
        parts = _MULTI_CATS[category].replace("{bbox}", bbox_str)
    return f"[out:json][timeout:60];\n(\n{parts}\n);\nout center;"


_OVERPASS_HEADERS = {
    "User-Agent": "airbnb-europe-dwh-portfolio/1.0 (educational data project)",
}


def _overpass_fetch(query: str, url: str, retries: int = 3) -> dict[str, Any]:
    for attempt in range(retries):
        try:
            resp = requests.post(url, data={"data": query}, headers=_OVERPASS_HEADERS, timeout=90)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            wait = 15 * (attempt + 1)
            log.warning(
                "Overpass attempt %d/%d failed: %s — retrying in %ds",
                attempt + 1, retries, exc, wait,
            )
            if attempt < retries - 1:
                time.sleep(wait)
    log.error("All Overpass retries exhausted — returning empty result")
    return {"elements": []}


def _extract_coords(elements: list[dict]) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = []
    for elem in elements:
        t = elem.get("type")
        if t == "node" and "lat" in elem and "lon" in elem:
            coords.append((float(elem["lat"]), float(elem["lon"])))
        elif t in ("way", "relation") and "center" in elem:
            c = elem["center"]
            if "lat" in c and "lon" in c:
                coords.append((float(c["lat"]), float(c["lon"])))
    return coords


def _count_within_radius(
    lats: np.ndarray,
    lngs: np.ndarray,
    poi_coords: list[tuple[float, float]],
    radius_m: float,
) -> np.ndarray:
    """Vectorised BallTree count — all listings in one city, one category."""
    poi_arr = np.radians(np.array(poi_coords, dtype=float))
    tree = BallTree(poi_arr, metric="haversine")

    listing_arr = np.radians(np.column_stack([lats, lngs]))
    counts = tree.query_radius(listing_arr, r=radius_m / EARTH_RADIUS_M, count_only=True)
    return counts.astype(np.int32)


def _compute_density_score(df: pd.DataFrame) -> pd.Series:
    """Normalised log-sum POI density score in [0, 1]."""
    poi_cols = list(_COL_NAMES.values())
    raw = sum(np.log1p(df[col].to_numpy(dtype=float)) for col in poi_cols)
    lo, hi = raw.min(), raw.max()
    if hi == lo:
        return pd.Series(np.zeros(len(df)), index=df.index, dtype="float32")
    score = (raw - lo) / (hi - lo)
    return pd.Series(score, index=df.index, dtype="float32")
