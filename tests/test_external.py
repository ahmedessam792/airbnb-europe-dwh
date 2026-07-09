"""Gate 4 quality tests for data/silver/listings_enriched.parquet.

These tests validate outputs after the build has run — they do NOT make
network calls or depend on live API availability. All checks operate on the
cached parquet file and the committed city_reference.csv.

Run with: .venv\\Scripts\\pytest tests/test_external.py -v
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from airbnb_dwh.config import path as cfg_path

ENRICHED_PATH = cfg_path("silver") / "listings_enriched.parquet"
CITY_REF_PATH = Path("data/reference/city_reference.csv")
OSM_CACHE_DIR = cfg_path("external") / "osm"

EXPECTED_ROWS = 51_707
EXPECTED_COLS = 71  # 33 Silver + 8 OSM + 2 Eurostat + 3 WB + 5 Inside Airbnb + 5 Wikidata + 15 IA-context (4G-a2)

KNOWN_CITIES = {
    "amsterdam", "athens", "barcelona", "berlin", "budapest",
    "lisbon", "london", "paris", "rome", "vienna",
}
KNOWN_OSM_CATEGORIES = [
    "restaurants", "cafes", "bars", "transit_stops",
    "attractions", "museums", "parks",
]

OSM_COLS = [
    "poi_restaurants_500m", "poi_cafes_500m", "poi_bars_500m",
    "poi_transit_stops_500m", "poi_attractions_1km",
    "poi_museums_1km", "poi_parks_1km", "poi_density_score",
]
EUROSTAT_COLS = ["eurostat_tourism_nights_2021", "eurostat_gdp_per_capita_2021"]
WB_COLS = ["wb_gdp_per_capita_usd_2021", "wb_tourism_arrivals_2019", "wb_cpi_2021"]
IA_COLS = [
    "insideairbnb_median_price_current", "insideairbnb_listing_count_current",
    "insideairbnb_entire_home_share_current", "insideairbnb_private_room_share_current",
    "insideairbnb_shared_room_share_current",
]
WIKI_COLS = [
    "wiki_city_population", "wiki_city_area_km2", "wiki_population_density",
    "wiki_data_qid", "wiki_fetch_date",
]
LISBON_GDP_PT1A = 31_600  # Eurostat nama_10r_2gdp, NUTS-2024 Grande Lisboa (A-019)

REAL_SUM_MIN = 34.78
REAL_SUM_MAX = 18_545.45
SHARED_ROOM_COUNT = 366


@pytest.fixture(scope="session")
def enriched_df() -> pd.DataFrame:
    return pd.read_parquet(ENRICHED_PATH)


# ------------------------------------------------------------------ #
# city_reference.csv integrity (no network, just file checks)         #
# ------------------------------------------------------------------ #

def test_city_ref_row_count():
    df = pd.read_csv(CITY_REF_PATH)
    assert len(df) == 10, f"Expected 10 rows in city_reference.csv, got {len(df)}"


def test_city_ref_required_columns():
    df = pd.read_csv(CITY_REF_PATH)
    required = {
        "city", "country_code", "nuts_region_code",
        "eurostat_gdp_geo_code", "wikidata_qid",
        "city_lat", "city_lng",
        "bbox_min_lat", "bbox_min_lng", "bbox_max_lat", "bbox_max_lng",
    }
    missing = required - set(df.columns)
    assert not missing, f"city_reference.csv missing columns: {missing}"


def test_city_ref_gdp_geo_codes():
    """Lisbon's GDP geo code is the NUTS-2024 PT1A (A-019); all other cities
    keep their nuts_region_code for both Eurostat datasets."""
    df = pd.read_csv(CITY_REF_PATH).set_index("city")
    assert df.loc["lisbon", "eurostat_gdp_geo_code"] == "PT1A"
    assert df.loc["lisbon", "nuts_region_code"] == "PT17"  # tourism back-series
    others = df.drop(index="lisbon")
    assert (others["eurostat_gdp_geo_code"] == others["nuts_region_code"]).all()


def test_city_ref_cities_match_silver():
    ref_cities = set(pd.read_csv(CITY_REF_PATH)["city"].str.lower())
    assert ref_cities == KNOWN_CITIES, (
        f"city_reference.csv cities don't match expected set. "
        f"Extra: {ref_cities - KNOWN_CITIES}, Missing: {KNOWN_CITIES - ref_cities}"
    )


# ------------------------------------------------------------------ #
# Enriched parquet basic integrity                                     #
# ------------------------------------------------------------------ #

def test_enriched_parquet_exists():
    assert ENRICHED_PATH.exists(), f"Enriched parquet not found at {ENRICHED_PATH}"


def test_row_count(enriched_df: pd.DataFrame):
    assert len(enriched_df) == EXPECTED_ROWS, (
        f"Expected {EXPECTED_ROWS} rows, got {len(enriched_df)}"
    )


def test_column_count(enriched_df: pd.DataFrame):
    assert enriched_df.shape[1] == EXPECTED_COLS, (
        f"Expected {EXPECTED_COLS} columns, got {enriched_df.shape[1]}.\n"
        f"Breakdown: 33 Silver + 8 OSM + 2 Eurostat + 3 WB + 5 Inside Airbnb "
        f"+ 5 Wikidata + 15 IA location context = 71\n"
        f"Columns present ({enriched_df.shape[1]}): {list(enriched_df.columns)}"
    )


def test_real_sum_unchanged(enriched_df: pd.DataFrame):
    actual_min = round(float(enriched_df["real_sum"].min()), 2)
    actual_max = round(float(enriched_df["real_sum"].max()), 2)
    assert actual_min == REAL_SUM_MIN, f"real_sum min changed: {actual_min}"
    assert actual_max == REAL_SUM_MAX, f"real_sum max changed: {actual_max}"


def test_no_rows_removed(enriched_df: pd.DataFrame):
    shared = (enriched_df["room_type"] == "Shared room").sum()
    assert shared == SHARED_ROOM_COUNT, (
        f"Expected {SHARED_ROOM_COUNT} Shared room rows, got {shared}"
    )


# ------------------------------------------------------------------ #
# OSM columns                                                         #
# ------------------------------------------------------------------ #

def test_osm_columns_present(enriched_df: pd.DataFrame):
    missing = [c for c in OSM_COLS if c not in enriched_df.columns]
    assert not missing, f"OSM columns missing: {missing}"


def test_osm_counts_non_negative(enriched_df: pd.DataFrame):
    count_cols = [c for c in OSM_COLS if c != "poi_density_score"]
    for col in count_cols:
        bad = (enriched_df[col] < 0).sum()
        assert bad == 0, f"{col} has {bad} negative values"


def test_poi_density_score_range(enriched_df: pd.DataFrame):
    score = enriched_df["poi_density_score"]
    assert float(score.min()) >= 0.0, f"poi_density_score has values < 0"
    assert float(score.max()) <= 1.0, f"poi_density_score has values > 1"
    assert score.notna().all(), "poi_density_score has null values"


def test_osm_cache_files_exist():
    """70 cache files should exist (10 cities × 7 categories)."""
    if not OSM_CACHE_DIR.exists():
        pytest.skip("OSM cache directory not found — run the build first")
    found = list(OSM_CACHE_DIR.glob("*.json"))
    expected_count = len(KNOWN_CITIES) * len(KNOWN_OSM_CATEGORIES)
    assert len(found) == expected_count, (
        f"Expected {expected_count} OSM cache files, found {len(found)}.\n"
        f"Missing: {expected_count - len(found)} files"
    )


# ------------------------------------------------------------------ #
# Eurostat columns                                                     #
# ------------------------------------------------------------------ #

def test_eurostat_columns_present(enriched_df: pd.DataFrame):
    missing = [c for c in EUROSTAT_COLS if c not in enriched_df.columns]
    assert not missing, f"Eurostat columns missing: {missing}"


def test_london_eurostat_is_null(enriched_df: pd.DataFrame):
    """London Eurostat values must be NULL — post-Brexit coverage gap (A-004)."""
    london_rows = enriched_df[enriched_df["city"] == "london"]
    assert len(london_rows) > 0, "No London rows found"
    for col in EUROSTAT_COLS:
        null_count = london_rows[col].isna().sum()
        assert null_count == len(london_rows), (
            f"London {col} should be entirely NULL but has {len(london_rows) - null_count} "
            f"non-null values. Eurostat has no UK observations post-Brexit (A-004)."
        )


def test_non_london_eurostat_fully_populated(enriched_df: pd.DataFrame):
    """After the Phase 4E NUTS-2024 fix, every non-London city has both
    Eurostat values — London is the only honest Eurostat gap left (A-004)."""
    non_london = enriched_df[enriched_df["city"] != "london"]
    for col in EUROSTAT_COLS:
        null_cities = (non_london.groupby("city")[col].first().isna()).sum()
        assert null_cities == 0, (
            f"{null_cities} non-London cities have NULL {col} — only London "
            f"should be NULL after the PT1A fix (A-019)"
        )


def test_lisbon_gdp_via_pt1a(enriched_df: pd.DataFrame):
    """Lisbon GDP comes from the same Eurostat dataset under the NUTS-2024
    code PT1A (Grande Lisboa) — a stale-region-code fix, not a cross-source
    fill (A-019)."""
    lisbon_gdp = enriched_df.loc[enriched_df["city"] == "lisbon",
                                 "eurostat_gdp_per_capita_2021"].iloc[0]
    assert lisbon_gdp == LISBON_GDP_PT1A, (
        f"Lisbon eurostat_gdp_per_capita_2021 = {lisbon_gdp}, expected {LISBON_GDP_PT1A}"
    )


# ------------------------------------------------------------------ #
# World Bank columns                                                   #
# ------------------------------------------------------------------ #

def test_wb_columns_present(enriched_df: pd.DataFrame):
    missing = [c for c in WB_COLS if c not in enriched_df.columns]
    assert not missing, f"World Bank columns missing: {missing}"


def test_london_wb_non_null(enriched_df: pd.DataFrame):
    """London World Bank (GBR) values must be non-null — the primary fallback for London."""
    london_rows = enriched_df[enriched_df["city"] == "london"]
    for col in WB_COLS:
        non_null = london_rows[col].notna().sum()
        assert non_null == len(london_rows), (
            f"London {col} has {len(london_rows) - non_null} null values. "
            f"GBR World Bank data should be available for 2021."
        )


# ------------------------------------------------------------------ #
# Inside Airbnb columns                                                #
# ------------------------------------------------------------------ #

def test_ia_columns_present(enriched_df: pd.DataFrame):
    missing = [c for c in IA_COLS if c not in enriched_df.columns]
    assert not missing, f"Inside Airbnb columns missing: {missing}"


def test_budapest_ia_populated(enriched_df: pd.DataFrame):
    """Inside Airbnb added Budapest coverage (scrape 2026-06-28) — all IA
    columns must now be populated for Budapest (A-008 update, Phase 4E)."""
    budapest_rows = enriched_df[enriched_df["city"] == "budapest"]
    for col in IA_COLS:
        non_null = budapest_rows[col].notna().sum()
        assert non_null == len(budapest_rows), (
            f"Budapest {col} has {len(budapest_rows) - non_null} NULL values "
            f"but Inside Airbnb covers Budapest since 2026-06."
        )


def test_ia_price_null_only_for_paris(enriched_df: pd.DataFrame):
    """The only remaining IA gap is the Paris price (upstream export has the
    price column 100% empty — A-013). Everything else is populated."""
    per_city = enriched_df.groupby("city")["insideairbnb_median_price_current"].first()
    null_cities = sorted(per_city[per_city.isna()].index.tolist())
    assert null_cities == ["paris"], (
        f"Expected only paris to lack the IA price, got: {null_cities}"
    )


def test_ia_room_shares_sum_to_one(enriched_df: pd.DataFrame):
    """For cities with Inside Airbnb data, room shares should sum to ~1.0
    (small shortfall allowed: 'Hotel room' listings are not in the 3 shares)."""
    share_cols = [
        "insideairbnb_entire_home_share_current",
        "insideairbnb_private_room_share_current",
        "insideairbnb_shared_room_share_current",
    ]
    city_ia = enriched_df.groupby("city")[share_cols].first().dropna()
    if len(city_ia) == 0:
        pytest.skip("No Inside Airbnb data available — all cities returned NULL")

    total = city_ia[share_cols].sum(axis=1)
    off_cities = city_ia[abs(total - 1.0) > 0.05].index.tolist()
    assert not off_cities, (
        f"Room shares do not sum to ~1.0 for cities: {off_cities}. "
        f"Sums: {total[off_cities].to_dict()}"
    )


# ------------------------------------------------------------------ #
# Wikidata columns (Phase 4E, A-018)                                  #
# ------------------------------------------------------------------ #

def test_wiki_columns_present(enriched_df: pd.DataFrame):
    missing = [c for c in WIKI_COLS if c not in enriched_df.columns]
    assert not missing, f"Wikidata columns missing: {missing}"


def test_wiki_populated_all_cities(enriched_df: pd.DataFrame):
    """Every city has full Wikidata context — QID-pinned, so no name-match
    ambiguity; a NULL here means the fetch failed, not a source gap."""
    per_city = enriched_df.groupby("city")[WIKI_COLS].first()
    for col in WIKI_COLS:
        null_cities = per_city[per_city[col].isna()].index.tolist()
        assert not null_cities, f"{col} NULL for: {null_cities}"


def test_wiki_density_consistent(enriched_df: pd.DataFrame):
    """wiki_population_density is derived as population / area."""
    per_city = enriched_df.groupby("city")[WIKI_COLS].first()
    recomputed = per_city["wiki_city_population"] / per_city["wiki_city_area_km2"]
    diff = (per_city["wiki_population_density"] - recomputed).abs()
    assert (diff <= 1.0).all(), f"Density mismatch: {diff[diff > 1.0].to_dict()}"


def test_wiki_values_plausible(enriched_df: pd.DataFrame):
    """Sanity ranges: populations 100k–20M, areas 10–5,000 km²."""
    per_city = enriched_df.groupby("city")[WIKI_COLS].first()
    assert per_city["wiki_city_population"].between(1e5, 2e7).all()
    assert per_city["wiki_city_area_km2"].between(10, 5000).all()


# ------------------------------------------------------------------ #
# Wikidata parse unit tests (pure function, no network)               #
# ------------------------------------------------------------------ #

def _binding(qid: str, population: str | None = None, area: str | None = None) -> dict:
    b = {"city": {"value": f"http://www.wikidata.org/entity/{qid}"}}
    if population is not None:
        b["population"] = {"value": population}
    if area is not None:
        b["area"] = {"value": area}
    return b


def test_parse_bindings_first_value_wins():
    """Bindings arrive latest-point-in-time first (query ORDER BY); the parser
    must keep the first value per QID/field — deterministic multi-value rule."""
    from airbnb_dwh.external.wikidata_fetch import parse_bindings

    out = parse_bindings([
        _binding("Q64", population="3913644", area="891.12"),
        _binding("Q64", population="3644826", area="891.12"),  # older stmt — ignored
    ])
    assert out["Q64"]["population"] == 3913644.0
    assert out["Q64"]["area"] == 891.12


def test_parse_bindings_partial_and_bad_values():
    """Missing fields stay absent; unparseable numbers are skipped, not fatal."""
    from airbnb_dwh.external.wikidata_fetch import parse_bindings

    out = parse_bindings([
        _binding("Q727", population="921468"),          # no area in this row
        _binding("Q727", area="219"),                    # area arrives later
        _binding("Q90", population="not-a-number"),      # skipped
    ])
    assert out["Q727"] == {"population": 921468.0, "area": 219.0}
    assert "population" not in out.get("Q90", {})


def test_parse_bindings_empty():
    from airbnb_dwh.external.wikidata_fetch import parse_bindings

    assert parse_bindings([]) == {}


# ------------------------------------------------------------------ #
# No generated outputs staged for git                                 #
# ------------------------------------------------------------------ #

def test_enriched_parquet_is_gitignored():
    """Verify enriched parquet path is under data/silver/ which is gitignored."""
    assert "silver" in str(ENRICHED_PATH), (
        f"Enriched parquet {ENRICHED_PATH} is not under data/silver/ — "
        f"check .gitignore to ensure it won't be committed"
    )
    # The actual gitignore check is validated by 'git status' in the Gate 4 review
