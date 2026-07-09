"""Pure builders that turn the pipeline parquets into Gold star-schema frames.

No database, no I/O here — every function takes DataFrames and returns
DataFrames, so the whole star can be built and unit-tested in memory
(tests/test_gold.py) without SQL Server.

Surrogate keys are assigned deterministically (sorted natural key -> 1..N), so
rebuilding Gold from the same parquets always yields identical keys. This is
what makes the "run twice = identical state" reproducibility gate hold, and it
turns fact FK resolution into a simple merge on the natural key.

The historical fact (FactListing) and the current fact (FactCurrentMarketSample)
share only DimCity and DimRoomType. They are never row-joined; real_sum is
carried through untouched.
"""

from __future__ import annotations

import pandas as pd

# ---------------------------------------------------------------------- #
# Dimensions                                                             #
# ---------------------------------------------------------------------- #

_ROOM_TYPES = [
    # room_type,          is_shared, is_private, is_known
    ("Entire home/apt",   0, 0, 1),
    ("Private room",      0, 1, 1),
    ("Shared room",       1, 0, 1),
    ("unknown",           0, 0, 0),
]


def build_dim_room_type() -> pd.DataFrame:
    """4 fixed members incl. 'unknown' (used by the current sample, A-014)."""
    df = pd.DataFrame(_ROOM_TYPES,
                      columns=["room_type", "is_shared", "is_private", "is_known"])
    df.insert(0, "room_type_sk", range(1, len(df) + 1))
    return df


def build_dim_day_type(enriched: pd.DataFrame) -> pd.DataFrame:
    days = sorted(enriched["day_type"].dropna().unique())
    return pd.DataFrame({
        "day_type_sk": range(1, len(days) + 1),
        "day_type": days,
    })


def _host_label(superhost: int, multi: int, biz: int) -> str:
    parts = []
    parts.append("Superhost" if superhost else "Standard host")
    if multi:
        parts.append("Multi-listing")
    if biz:
        parts.append("Business")
    return " / ".join(parts)


def build_dim_host_profile() -> pd.DataFrame:
    """All 8 superhost x multi x business combinations (complete grid)."""
    rows = []
    for sh in (0, 1):
        for ml in (0, 1):
            for bz in (0, 1):
                rows.append((sh, ml, bz, _host_label(sh, ml, bz)))
    df = pd.DataFrame(rows, columns=["is_superhost", "is_multi_listing",
                                     "is_business", "profile_label"])
    df = df.sort_values(["is_superhost", "is_multi_listing", "is_business"]).reset_index(drop=True)
    df.insert(0, "host_profile_sk", range(1, len(df) + 1))
    return df


def build_dim_location_band(enriched: pd.DataFrame) -> pd.DataFrame:
    """One row per distinct (dist_band, metro_band) pair present in the data."""
    pairs = (
        enriched[["dist_band", "metro_band"]]
        .astype(str)
        .drop_duplicates()
        .sort_values(["dist_band", "metro_band"])
        .reset_index(drop=True)
    )
    pairs["combined_label"] = pairs["dist_band"] + " / " + pairs["metro_band"]
    pairs.insert(0, "location_band_sk", range(1, len(pairs) + 1))
    return pairs


# Local display currency of each city's market — used to label the Inside
# Airbnb price, which is in the listing's LOCAL currency per the IA data
# dictionary (the $ in exports is a technical artifact; A-011).
_LOCAL_CURRENCY = {
    "NL": "EUR", "GR": "EUR", "ES": "EUR", "DE": "EUR",
    "PT": "EUR", "FR": "EUR", "IT": "EUR", "AT": "EUR",
    "GB": "GBP", "HU": "HUF",
}


def build_dim_city(enriched: pd.DataFrame, city_ref: pd.DataFrame) -> pd.DataFrame:
    """Geo attributes from city_reference + city-level external indicators
    (constant per city in the enriched parquet)."""
    ext_cols = {
        "eurostat_tourism_nights_2021": "eurostat_tourism_nights_2021",
        "eurostat_gdp_per_capita_2021": "eurostat_gdp_per_capita_2021",
        "wb_gdp_per_capita_usd_2021": "wb_gdp_per_capita_usd_2021",
        "wb_tourism_arrivals_2019": "wb_tourism_arrivals_2019",
        "wb_cpi_2021": "wb_cpi_2021",
        "insideairbnb_listing_count_current": "ia_listing_count_current",
        "insideairbnb_median_price_current": "ia_median_price_current_local",
        "insideairbnb_entire_home_share_current": "ia_entire_home_share",
        "insideairbnb_private_room_share_current": "ia_private_room_share",
        "insideairbnb_shared_room_share_current": "ia_shared_room_share",
        "wiki_city_population": "wiki_city_population",
        "wiki_city_area_km2": "wiki_city_area_km2",
        "wiki_population_density": "wiki_population_density",
        "wiki_data_qid": "wiki_data_qid",
        "wiki_fetch_date": "wiki_fetch_date",
    }
    ext = (enriched.groupby("city", as_index=False)[list(ext_cols)]
           .first()
           .rename(columns=ext_cols))

    ref = city_ref.rename(columns={
        "city_lat": "city_lat", "city_lng": "city_lng",
    })[["city", "country", "country_code", "nuts_region_code",
        "city_lat", "city_lng"]].copy()
    ref["city"] = ref["city"].str.lower()

    dim = ref.merge(ext, on="city", how="left").sort_values("city").reset_index(drop=True)

    # Currency label for the IA price; NULL where the price itself is NULL
    # (Paris — the upstream export has no price, A-013).
    currency = dim["country_code"].map(_LOCAL_CURRENCY)
    currency[dim["ia_median_price_current_local"].isna()] = None
    price_pos = dim.columns.get_loc("ia_median_price_current_local") + 1
    dim.insert(price_pos, "ia_price_currency", currency)

    dim["wiki_city_population"] = dim["wiki_city_population"].round().astype("Int64")
    dim.insert(0, "city_sk", range(1, len(dim) + 1))
    return dim


def build_dim_dataset_snapshot() -> pd.DataFrame:
    """1-row historical provenance (no fake Date dimension, A-003)."""
    return pd.DataFrame([{
        "snapshot_sk": 1,
        "snapshot_year": 2021,
        "dataset_name": "Airbnb Prices in European Cities (Gyodi & Nawaro)",
        "source": "Kaggle CC BY 4.0",
        "osm_fetch_date": pd.Timestamp("2026-07-03").date(),
        "eurostat_data_year": 2021,
        "wb_gdp_cpi_year": 2021,
        "wb_arrivals_year": 2019,
        "ia_scrape_note": "Inside Airbnb current scrape, not 2021; prices in local currency",
        "wikidata_fetch_date": pd.Timestamp("2026-07-05").date(),
        "notes": "Static 2021 snapshot; external vintages per column. "
                 "London Eurostat NULL (post-Brexit); Lisbon GDP via NUTS-2024 "
                 "PT1A Grande Lisboa (A-019).",
    }])


def build_dim_current_sample_snapshot() -> pd.DataFrame:
    """2-row current-sample provenance: EGP (Phase 4C) + EUR (Phase 4D).

    snapshot_sk=1 is the EGP full sample (audit); snapshot_sk=2 is the EUR full
    sample (canonical for the Power BI comparison). Both share DimCity/DimRoomType;
    neither is row-matched to Kaggle (A-014/A-017).
    """
    return pd.DataFrame([
        {
            "current_sample_snapshot_sk": 1,
            "scrape_date": pd.Timestamp("2026-07-03").date(),
            "check_in_date": pd.Timestamp("2026-08-03").date(),
            "check_out_date": pd.Timestamp("2026-08-05").date(),
            "guests": 2,
            "nights": 2,
            "currency": "EGP",
            "source_name": "Airbnb",
            "scrape_method": "Playwright + BeautifulSoup",
            "collector_name": "playwright_collect",
            "sample_version": "Phase 4C full",
            "pages_per_city_limit": 25,
            "natural_site_page_ceiling": 15,
            "notes": "EGP locale-served; audit/cross-check; not row-matched to "
                     "Kaggle (A-014); Selenium v2 retained as fallback.",
        },
        {
            "current_sample_snapshot_sk": 2,
            "scrape_date": pd.Timestamp("2026-07-04").date(),
            "check_in_date": pd.Timestamp("2026-08-03").date(),
            "check_out_date": pd.Timestamp("2026-08-05").date(),
            "guests": 2,
            "nights": 2,
            "currency": "EUR",
            "source_name": "Airbnb",
            "scrape_method": "Playwright + BeautifulSoup",
            "collector_name": "playwright_collect",
            "sample_version": "Phase 4D EUR full",
            "pages_per_city_limit": 25,
            "natural_site_page_ceiling": 15,
            "notes": "EUR display currency; CANONICAL for the historical-vs-current "
                     "comparison (matches Kaggle EUR); still time-gapped, no listing "
                     "match (A-017).",
        },
    ])


# ---------------------------------------------------------------------- #
# Facts                                                                  #
# ---------------------------------------------------------------------- #

def build_fact_listing(
    enriched: pd.DataFrame,
    dim_city: pd.DataFrame,
    dim_room_type: pd.DataFrame,
    dim_host_profile: pd.DataFrame,
    dim_day_type: pd.DataFrame,
    dim_location_band: pd.DataFrame,
    snapshot_sk: int = 1,
) -> pd.DataFrame:
    """Historical fact with FK resolution. real_sum carried through untouched."""
    df = enriched.copy()
    df["city"] = df["city"].str.lower()

    # Booleans -> 0/1 for the host-profile join
    df["is_superhost"] = df["host_is_superhost"].astype(int)
    df["is_multi_listing"] = df["multi"].astype(int)
    df["is_business"] = df["biz"].astype(int)
    for c in ("dist_band", "metro_band"):
        df[c] = df[c].astype(str)

    df = df.merge(dim_city[["city", "city_sk"]], on="city", how="left")
    df = df.merge(dim_room_type[["room_type", "room_type_sk"]], on="room_type", how="left")
    df = df.merge(dim_host_profile[["is_superhost", "is_multi_listing",
                                    "is_business", "host_profile_sk"]],
                  on=["is_superhost", "is_multi_listing", "is_business"], how="left")
    df = df.merge(dim_day_type[["day_type", "day_type_sk"]], on="day_type", how="left")
    df = df.merge(dim_location_band[["dist_band", "metro_band", "location_band_sk"]],
                  on=["dist_band", "metro_band"], how="left")
    df["snapshot_sk"] = snapshot_sk

    # Deterministic listing_sk: order by lineage so keys are stable across runs.
    df = df.sort_values(["source_file", "source_row_id"]).reset_index(drop=True)
    df.insert(0, "listing_sk", range(1, len(df) + 1))

    cols = [
        "listing_sk", "city_sk", "room_type_sk", "host_profile_sk", "day_type_sk",
        "location_band_sk", "snapshot_sk", "source_file", "source_row_id",
        "real_sum", "price_per_night_eur", "price_per_guest",
        "price_per_guest_per_night", "price_band",
        "person_capacity", "bedrooms", "cleanliness_rating", "guest_satisfaction_overall",
        "dist_km", "metro_dist_km", "attr_index", "attr_index_norm",
        "rest_index", "rest_index_norm", "lat", "lng",
        "is_price_outlier_global", "is_price_outlier_city",
        "poi_restaurants_500m", "poi_cafes_500m", "poi_bars_500m",
        "poi_transit_stops_500m", "poi_attractions_1km", "poi_museums_1km",
        "poi_parks_1km", "poi_density_score",
    ]
    fact = df[cols].copy()
    fact["price_band"] = fact["price_band"].astype(str)
    return fact


def build_fact_current_market_sample(
    current: pd.DataFrame,
    dim_city: pd.DataFrame,
    dim_room_type: pd.DataFrame,
    snapshot_sk: int = 1,
) -> pd.DataFrame:
    """Current-market fact. Shares only DimCity + DimRoomType with FactListing;
    no join path back to the historical fact (A-014)."""
    df = current.copy()
    df["city"] = df["city"].str.lower()
    df["room_type"] = df["room_type"].fillna("unknown")

    df = df.merge(dim_city[["city", "city_sk"]], on="city", how="left")
    df = df.merge(dim_room_type[["room_type", "room_type_sk"]], on="room_type", how="left")
    df["current_sample_snapshot_sk"] = snapshot_sk

    # nights from the stay window; page_number not retained per-row in parquet.
    df["nights"] = (pd.to_datetime(df["check_out_date"])
                    - pd.to_datetime(df["check_in_date"])).dt.days.astype("int8")
    df["page_number"] = pd.array([pd.NA] * len(df), dtype="Int16")

    # Deterministic current_sample_sk: city then rank.
    df = df.sort_values(["city", "sample_rank"]).reset_index(drop=True)
    df.insert(0, "current_sample_sk", range(1, len(df) + 1))

    cols = [
        "current_sample_sk", "city_sk", "room_type_sk", "current_sample_snapshot_sk",
        "sample_rank", "page_number", "scrape_date", "check_in_date", "check_out_date",
        "guests", "nights", "current_price", "currency", "price_per_night",
        "source_name", "source_url_hash", "listing_title_hash",
        "scrape_method", "coverage_status", "notes",
    ]
    return df[cols].copy()


def build_listing_location_context(enriched: pd.DataFrame) -> pd.DataFrame:
    """1:1 context extension of FactListing (Phase 4G-b, A-022).

    Uses the IDENTICAL deterministic-key recipe as build_fact_listing — sort
    by lineage (source_file, source_row_id), keys 1..N — so listing_sk aligns
    row-for-row with the fact without any join. The columns are CURRENT
    Inside Airbnb aggregates around the 2021 location: context, never listing
    attributes, never a match (A-022). Numeric NULLs pass through untouched.
    """
    from airbnb_dwh.external.ia_location_context import IA_CONTEXT_COLS

    df = enriched.sort_values(["source_file", "source_row_id"]).reset_index(drop=True)
    ctx = df[IA_CONTEXT_COLS].copy()
    ctx.insert(0, "listing_sk", range(1, len(ctx) + 1))
    return ctx
