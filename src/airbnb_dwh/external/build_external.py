"""External enrichment orchestrator — Silver master → listings_enriched.parquet.

Pipeline (Gate 4, extended by Gate 4E):
  1. Pre-flight: validate city_reference.csv (hard ValueError on any gap)
  2. Load data/silver/listings_master.parquet (33 cols, 51,707 rows)
  3. OSM / Overpass enrichment → 8 POI columns    (row-level, coordinate join)
  4. Eurostat enrichment     → 2 city-level cols  (NUTS-2 join, London=NULL;
                                GDP uses eurostat_gdp_geo_code — A-019)
  5. World Bank enrichment   → 3 country-level cols (ISO-3 join)
  6. Inside Airbnb           → 5 city-level cols  (city join; Budapest covered
                                since 2026-06; Paris price NULL — A-013)
  7. Wikidata                → 5 city-level cols  (QID join, wiki_ prefix — A-018)
  8. IA location context     → 15 row-level cols  (coordinate radius aggregate,
                                ia_context_ prefix — Phase 4G/4G-a2, A-022;
                                tiered 300/500/1000m fallback recorded per row;
                                zero network, reads the caches step 6 downloaded)
  9. Validate: 51,707 rows, 71 cols, real_sum unchanged
 10. Write data/silver/listings_enriched.parquet (Snappy)

NOTE: data/silver/listings_master.parquet is NEVER modified.

Run with:
    python -m airbnb_dwh.external.build_external
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from airbnb_dwh.config import load_config, path as cfg_path
from airbnb_dwh.logging_setup import get_logger
from airbnb_dwh.external.osm_enrich import enrich_osm
from airbnb_dwh.external.eurostat_fetch import fetch_eurostat
from airbnb_dwh.external.worldbank_fetch import fetch_worldbank
from airbnb_dwh.external.insideairbnb_fetch import fetch_insideairbnb
from airbnb_dwh.external.wikidata_fetch import fetch_wikidata
from airbnb_dwh.external.ia_location_context import (
    DEFAULT_MIN_NEIGHBORS,
    DEFAULT_RADII_M,
    enrich_ia_location_context,
)

log = get_logger(__name__)

EXPECTED_ROWS = 51_707
EXPECTED_COLS = 71  # 33 Silver + 8 OSM + 2 Eurostat + 3 WB + 5 IA + 5 Wikidata + 15 IA-context
ENRICHED_PARQUET = "listings_enriched.parquet"

# Real_sum must be unchanged from source
REAL_SUM_MIN = 34.78
REAL_SUM_MAX = 18_545.45


def run(
    silver_path: Path | None = None,
    out_path: Path | None = None,
) -> Path:
    """Execute the full Silver → enriched pipeline.

    Parameters
    ----------
    silver_path : Path | None
        Source Silver master parquet. Defaults to data/silver/listings_master.parquet.
    out_path : Path | None
        Destination. Defaults to data/silver/listings_enriched.parquet.

    Returns
    -------
    Path
        Absolute path of the written enriched parquet.
    """
    cfg = load_config()
    if silver_path is None:
        silver_path = cfg_path("silver") / "listings_master.parquet"
    if out_path is None:
        out_path = cfg_path("silver") / ENRICHED_PARQUET

    log.info("External enrichment build started")
    log.info("  Source : %s", silver_path)
    log.info("  Dest   : %s", out_path)

    # ------------------------------------------------------------------ #
    # 1. Pre-flight: validate city_reference.csv                          #
    # ------------------------------------------------------------------ #
    city_ref_path = Path(cfg["paths"]["reference"])
    city_ref = _load_and_validate_city_ref(city_ref_path)

    # ------------------------------------------------------------------ #
    # 2. Load Silver master                                               #
    # ------------------------------------------------------------------ #
    if not silver_path.exists():
        raise FileNotFoundError(
            f"Silver parquet not found: {silver_path}\n"
            "Run 'python -m airbnb_dwh.silver.build' first."
        )
    df = pd.read_parquet(silver_path)
    log.info("Loaded Silver master: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 3. OSM enrichment                                                   #
    # ------------------------------------------------------------------ #
    osm_cache = cfg_path("external") / "osm"
    overpass_url = cfg["external"]["osm"]["overpass_url"]
    log.info("--- Phase 4.1: OSM enrichment ---")
    df = enrich_osm(df, city_ref, osm_cache, overpass_url=overpass_url)
    log.info("OSM done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 4. Eurostat enrichment                                              #
    # ------------------------------------------------------------------ #
    eurostat_cache = cfg_path("external") / "eurostat"
    nuts_lookup = dict(zip(city_ref["city"], city_ref["nuts_region_code"]))
    gdp_geo_lookup = dict(zip(city_ref["city"], city_ref["eurostat_gdp_geo_code"]))
    log.info("--- Phase 4.2: Eurostat enrichment ---")
    eurostat_df = fetch_eurostat(nuts_lookup, eurostat_cache, gdp_geo_lookup=gdp_geo_lookup)
    df = df.merge(eurostat_df.reset_index(), on="city", how="left")
    log.info("Eurostat done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 5. World Bank enrichment                                            #
    # ------------------------------------------------------------------ #
    wb_cache = cfg_path("external") / "worldbank"
    country_lookup = dict(zip(city_ref["city"], city_ref["country_code"]))
    log.info("--- Phase 4.3: World Bank enrichment ---")
    wb_df = fetch_worldbank(country_lookup, wb_cache)
    df = df.merge(wb_df.reset_index(), on="city", how="left")
    log.info("World Bank done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 6. Inside Airbnb enrichment                                         #
    # ------------------------------------------------------------------ #
    ia_cache = cfg_path("external") / "insideairbnb"
    slug_lookup = dict(zip(city_ref["city"], city_ref["inside_airbnb_slug_if_available"]))
    # Replace empty string with None (Budapest has no slug)
    slug_lookup = {k: (v if v else None) for k, v in slug_lookup.items()}
    log.info("--- Phase 4.4: Inside Airbnb enrichment ---")
    ia_df = fetch_insideairbnb(slug_lookup, ia_cache)
    df = df.merge(ia_df.reset_index(), on="city", how="left")
    log.info("Inside Airbnb done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 7. Wikidata enrichment                                              #
    # ------------------------------------------------------------------ #
    wikidata_cache = cfg_path("external") / "wikidata"
    qid_lookup = dict(zip(city_ref["city"], city_ref["wikidata_qid"]))
    log.info("--- Phase 4.5: Wikidata enrichment ---")
    wiki_df = fetch_wikidata(qid_lookup, wikidata_cache)
    df = df.merge(wiki_df.reset_index(), on="city", how="left")
    log.info("Wikidata done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 8. Inside Airbnb location context (Phase 4G — zero network)          #
    # ------------------------------------------------------------------ #
    loc_cfg = cfg["external"].get("ia_location_context", {}) or {}
    log.info("--- Phase 4.6: IA location context (tiered radius aggregate) ---")
    df = enrich_ia_location_context(
        df, ia_cache,
        radii_m=loc_cfg.get("radii_m", DEFAULT_RADII_M),
        min_neighbors=int(loc_cfg.get("min_neighbors", DEFAULT_MIN_NEIGHBORS)),
    )
    log.info("IA location context done: %d rows × %d cols", *df.shape)

    # ------------------------------------------------------------------ #
    # 9. Validate                                                          #
    # ------------------------------------------------------------------ #
    _validate(df)

    # ------------------------------------------------------------------ #
    # 10. Write enriched parquet                                          #
    # ------------------------------------------------------------------ #
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False, compression="snappy")
    size_mb = out_path.stat().st_size / 1_048_576
    log.info("Wrote enriched parquet: %s (%.1f MB)", out_path, size_mb)

    _log_null_summary(df)
    return out_path


# ---------------------------------------------------------------------- #
# Validation                                                              #
# ---------------------------------------------------------------------- #

def _validate(df: pd.DataFrame) -> None:
    if len(df) != EXPECTED_ROWS:
        raise ValueError(
            f"Row count mismatch: expected {EXPECTED_ROWS}, got {len(df)}"
        )
    if df.shape[1] != EXPECTED_COLS:
        # Log the discrepancy but raise so the user knows the schema changed
        raise ValueError(
            f"Column count mismatch: expected {EXPECTED_COLS}, got {df.shape[1]}. "
            f"Columns ({df.shape[1]}): {list(df.columns)}"
        )
    actual_min = round(float(df["real_sum"].min()), 2)
    actual_max = round(float(df["real_sum"].max()), 2)
    if actual_min != REAL_SUM_MIN or actual_max != REAL_SUM_MAX:
        raise ValueError(
            f"real_sum changed during enrichment: "
            f"min={actual_min} (expected {REAL_SUM_MIN}), "
            f"max={actual_max} (expected {REAL_SUM_MAX})"
        )
    log.info(
        "Validation passed: %d rows × %d cols, real_sum [%.2f, %.2f]",
        *df.shape, actual_min, actual_max,
    )


def _log_null_summary(df: pd.DataFrame) -> None:
    ext_cols = [c for c in df.columns if c.startswith(("poi_", "eurostat_", "wb_", "insideairbnb_", "wiki_", "ia_context_"))]
    null_counts = df[ext_cols].isna().sum()
    non_zero = null_counts[null_counts > 0]
    if len(non_zero) == 0:
        log.info("External columns: zero nulls")
    else:
        for col, cnt in non_zero.items():
            pct = cnt / len(df) * 100
            log.info("NULL %-45s  %6d rows (%.1f%%)", col, cnt, pct)


# ---------------------------------------------------------------------- #
# City reference validation                                               #
# ---------------------------------------------------------------------- #

_REQUIRED_REF_COLS = {
    "city", "country", "country_code", "nuts_region_code",
    "eurostat_gdp_geo_code", "wikidata_qid",
    "city_lat", "city_lng",
    "bbox_min_lat", "bbox_min_lng", "bbox_max_lat", "bbox_max_lng",
    "inside_airbnb_slug_if_available",
}

_KNOWN_CITIES = {
    "amsterdam", "athens", "barcelona", "berlin", "budapest",
    "lisbon", "london", "paris", "rome", "vienna",
}


def _load_and_validate_city_ref(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"city_reference.csv not found: {path}")

    df = pd.read_csv(path)

    missing_cols = _REQUIRED_REF_COLS - set(df.columns)
    if missing_cols:
        raise ValueError(f"city_reference.csv missing columns: {missing_cols}")

    if len(df) != 10:
        raise ValueError(f"city_reference.csv: expected 10 rows, got {len(df)}")

    actual_cities = set(df["city"].str.lower())
    if actual_cities != _KNOWN_CITIES:
        raise ValueError(
            f"city_reference.csv city mismatch. "
            f"Extra: {actual_cities - _KNOWN_CITIES}, "
            f"Missing: {_KNOWN_CITIES - actual_cities}"
        )

    null_bbox = df[["bbox_min_lat", "bbox_min_lng", "bbox_max_lat", "bbox_max_lng"]].isna().any(axis=1)
    if null_bbox.any():
        raise ValueError(
            f"city_reference.csv: NULL bbox values for cities: "
            f"{df.loc[null_bbox, 'city'].tolist()}"
        )

    for ref_col in ("nuts_region_code", "eurostat_gdp_geo_code", "wikidata_qid"):
        null_ref = df[ref_col].isna()
        if null_ref.any():
            raise ValueError(
                f"city_reference.csv: NULL {ref_col} for: "
                f"{df.loc[null_ref, 'city'].tolist()}"
            )

    log.info("city_reference.csv validated: 10 cities, all required columns present")
    return df


if __name__ == "__main__":
    try:
        out = run()
        print(f"External enrichment complete: {out}")
        sys.exit(0)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
