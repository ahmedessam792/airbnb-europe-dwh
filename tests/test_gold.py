"""Gate 5 tests — Gold star-schema builders (no database required).

Everything here validates the deterministic frames produced by
airbnb_dwh.gold.dimensions / build_gold against the real parquets. A live SQL
Server is NOT needed; DB loading is exercised manually per docs/sql_runbook.md.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from airbnb_dwh.config import PROJECT_ROOT
from airbnb_dwh.gold import dimensions as dim
from airbnb_dwh.gold.build_gold import (
    ENRICHED_PARQUET,
    EXPECTED_FACT_CURRENT,
    EXPECTED_FACT_LISTING,
    build_frames,
)
from airbnb_dwh.gold.load_current_sample import (
    CANONICAL_CURRENT_SAMPLE,
    CANONICAL_CURRENT_SAMPLE_EUR,
)


@pytest.fixture(scope="module")
def frames() -> dict[str, pd.DataFrame]:
    return build_frames()


# ------------------------------------------------------------------ #
# Dimensions                                                          #
# ------------------------------------------------------------------ #

def test_dim_city_ten_rows(frames):
    d = frames["dim_city"]
    assert len(d) == 10
    assert d["city_sk"].is_unique
    assert d["city"].is_unique


def test_dim_room_type_has_unknown(frames):
    d = frames["dim_room_type"]
    assert set(d["room_type"]) == {"Entire home/apt", "Private room", "Shared room", "unknown"}
    unknown = d[d["room_type"] == "unknown"].iloc[0]
    assert unknown["is_known"] == 0 and unknown["is_shared"] == 0 and unknown["is_private"] == 0


def test_dim_host_profile_eight_combos(frames):
    d = frames["dim_host_profile"]
    assert len(d) == 8
    assert d[["is_superhost", "is_multi_listing", "is_business"]].drop_duplicates().shape[0] == 8


def test_dim_day_type(frames):
    assert set(frames["dim_day_type"]["day_type"]) == {"weekday", "weekend"}


def test_dim_location_band_pairs_unique(frames):
    d = frames["dim_location_band"]
    assert d[["dist_band", "metro_band"]].drop_duplicates().shape[0] == len(d)
    assert d["location_band_sk"].is_unique


def test_dim_current_sample_snapshot_values(frames):
    s = frames["dim_current_sample_snapshot"].iloc[0]
    assert str(s["scrape_date"]) == "2026-07-03"
    assert str(s["check_in_date"]) == "2026-08-03"
    assert str(s["check_out_date"]) == "2026-08-05"
    assert s["currency"] == "EGP"
    assert s["natural_site_page_ceiling"] == 15
    assert s["sample_version"] == "Phase 4C full"


# ------------------------------------------------------------------ #
# Facts — row counts and FK integrity                                 #
# ------------------------------------------------------------------ #

def test_fact_listing_row_count(frames):
    assert len(frames["fact_listing"]) == EXPECTED_FACT_LISTING


def test_fact_current_row_count(frames):
    assert len(frames["fact_current"]) == EXPECTED_FACT_CURRENT


def test_fact_listing_no_null_fks(frames):
    f = frames["fact_listing"]
    for c in ("city_sk", "room_type_sk", "host_profile_sk", "day_type_sk",
              "location_band_sk", "snapshot_sk"):
        assert f[c].notna().all(), f"{c} has null FKs"


def test_fact_current_no_null_fks(frames):
    f = frames["fact_current"]
    for c in ("city_sk", "room_type_sk", "current_sample_snapshot_sk"):
        assert f[c].notna().all(), f"{c} has null FKs"


def test_fact_listing_sk_unique_and_sequential(frames):
    sk = frames["fact_listing"]["listing_sk"]
    assert sk.is_unique
    assert sk.min() == 1 and sk.max() == EXPECTED_FACT_LISTING


def test_fact_current_sk_unique(frames):
    assert frames["fact_current"]["current_sample_sk"].is_unique


# ------------------------------------------------------------------ #
# Invariants: historical untouched, facts kept separate               #
# ------------------------------------------------------------------ #

def test_real_sum_unchanged(frames):
    f = frames["fact_listing"]
    assert round(float(f["real_sum"].min()), 2) == 34.78
    assert round(float(f["real_sum"].max()), 2) == 18_545.45


def test_current_fact_has_no_historical_lineage(frames):
    f = frames["fact_current"]
    assert "source_row_id" not in f.columns
    assert "source_file" not in f.columns
    assert "real_sum" not in f.columns


def test_current_currency_all_egp(frames):
    assert set(frames["fact_current"]["currency"].dropna().unique()) == {"EGP"}


def test_current_price_no_nulls(frames):
    assert frames["fact_current"]["current_price"].notna().all()


def test_current_ten_cities(frames):
    assert frames["fact_current"]["city_sk"].nunique() == 10


# ------------------------------------------------------------------ #
# Phase 5-EUR: additive EUR fact + 2-row snapshot dim                 #
# ------------------------------------------------------------------ #

def test_snapshot_dim_has_egp_and_eur_rows(frames):
    s = frames["dim_current_sample_snapshot"].set_index("current_sample_snapshot_sk")
    assert len(s) == 2
    assert s.loc[1, "currency"] == "EGP"
    assert s.loc[2, "currency"] == "EUR"
    assert s.loc[2, "sample_version"] == "Phase 4D EUR full"


def test_eur_fact_present_and_eur_only(frames):
    f = frames["fact_current_eur"]
    assert len(f) > 0
    assert set(f["currency"].dropna().unique()) == {"EUR"}
    assert f["city_sk"].nunique() == 10


def test_eur_fact_no_null_fks(frames):
    f = frames["fact_current_eur"]
    for c in ("city_sk", "room_type_sk", "current_sample_snapshot_sk"):
        assert f[c].notna().all(), f"{c} has null FKs"


def test_eur_fact_uses_snapshot_2(frames):
    assert set(frames["fact_current_eur"]["current_sample_snapshot_sk"].unique()) == {2}


def test_eur_fact_sk_unique_and_no_dup_url(frames):
    f = frames["fact_current_eur"]
    assert f["current_sample_sk"].is_unique
    with_url = f[f["source_url_hash"].notna()]
    assert not with_url.duplicated(subset=["city_sk", "source_url_hash"]).any()


def test_eur_fact_no_historical_lineage(frames):
    f = frames["fact_current_eur"]
    assert "source_row_id" not in f.columns and "real_sum" not in f.columns


def test_egp_fact_unchanged_by_eur_addition(frames):
    """Adding the EUR fact must not alter the EGP fact or the historical fact."""
    assert len(frames["fact_current"]) == EXPECTED_FACT_CURRENT           # 2685
    assert set(frames["fact_current"]["currency"].dropna().unique()) == {"EGP"}
    assert len(frames["fact_listing"]) == EXPECTED_FACT_LISTING           # 51707
    assert round(float(frames["fact_listing"]["real_sum"].min()), 2) == 34.78
    assert round(float(frames["fact_listing"]["real_sum"].max()), 2) == 18_545.45


def test_no_dup_url_hash_within_city(frames):
    f = frames["fact_current"]
    with_url = f[f["source_url_hash"].notna()]
    assert not with_url.duplicated(subset=["city_sk", "source_url_hash"]).any()


def test_determinism_rebuild_identical():
    """Building twice yields identical surrogate keys (reproducibility gate)."""
    a = build_frames()["fact_listing"][["listing_sk", "source_file", "source_row_id"]]
    b = build_frames()["fact_listing"][["listing_sk", "source_file", "source_row_id"]]
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


def test_room_type_maps_current_sample(frames):
    """Current sample rows resolve to unknown + the 5 literal Shared room rows."""
    f = frames["fact_current"].merge(
        frames["dim_room_type"][["room_type_sk", "room_type"]], on="room_type_sk")
    counts = f["room_type"].value_counts()
    assert counts.get("unknown", 0) == 2680
    assert counts.get("Shared room", 0) == 5


# ------------------------------------------------------------------ #
# Staging DDL string lengths must fit the actual parquet data          #
# (regression guard for the "String data, right truncation" load bug)  #
# ------------------------------------------------------------------ #

_STAGING_DDL = {
    PROJECT_ROOT / "sql" / "staging" / "30_silver_listings_staging.sql": ENRICHED_PARQUET,
    PROJECT_ROOT / "sql" / "staging" / "31_silver_current_sample_staging.sql":
        CANONICAL_CURRENT_SAMPLE,
    PROJECT_ROOT / "sql" / "staging" / "32_silver_current_sample_eur_staging.sql":
        CANONICAL_CURRENT_SAMPLE_EUR,
}

# `col  NVARCHAR(n)` or `col  CHAR(n)` — captures column name and declared length.
_COL_LEN_RE = re.compile(
    r"^\s*([a-z_][a-z0-9_]*)\s+(?:N?VARCHAR|N?CHAR)\((\d+)\)", re.IGNORECASE | re.MULTILINE
)


def _declared_lengths(ddl_path: Path) -> dict[str, int]:
    text = ddl_path.read_text(encoding="utf-8")
    return {m.group(1).lower(): int(m.group(2)) for m in _COL_LEN_RE.finditer(text)}


@pytest.mark.parametrize("ddl_path,parquet_path", list(_STAGING_DDL.items()),
                         ids=["listings", "current_sample", "current_sample_eur"])
def test_staging_string_lengths_fit_parquet(ddl_path: Path, parquet_path: Path):
    """Every declared NVARCHAR/CHAR length must be >= the actual max string length
    of that column in the parquet, with no silent truncation on load."""
    declared = _declared_lengths(ddl_path)
    df = pd.read_parquet(parquet_path)
    problems = []
    for col, maxlen in declared.items():
        if col not in df.columns:
            continue
        actual = df[col].astype("string").str.len().max()
        actual = 0 if pd.isna(actual) else int(actual)
        if actual > maxlen:
            problems.append(f"{col}: data max {actual} > declared {maxlen}")
    assert not problems, f"{ddl_path.name} too short: {problems}"


# ------------------------------------------------------------------ #
# gold.vw_city_context fallback contract (A-016)                       #
# Validated against the built DimCity frame — mirrors the SQL view so  #
# the documented fallback behaviour cannot regress. No DB / no fill of  #
# source-specific columns.                                             #
# ------------------------------------------------------------------ #

def _city_context(dim_city: pd.DataFrame, fact_current_eur: pd.DataFrame) -> pd.DataFrame:
    """pandas mirror of gold.vw_city_context (single source of truth: the SQL)."""
    c = dim_city
    gdp_val = c["eurostat_gdp_per_capita_2021"].combine_first(c["wb_gdp_per_capita_usd_2021"])
    gdp_src = c["eurostat_gdp_per_capita_2021"].notna().map(
        {True: "Eurostat NUTS2 2021"}).where(
        c["eurostat_gdp_per_capita_2021"].notna(),
        c["wb_gdp_per_capita_usd_2021"].notna().map({True: "World Bank country 2021",
                                                     False: "unavailable"}))
    gdp_cur = pd.Series(
        ["EUR" if e else ("USD" if w else None)
         for e, w in zip(c["eurostat_gdp_per_capita_2021"].notna(),
                         c["wb_gdp_per_capita_usd_2021"].notna())], index=c.index)
    # Price signal: IA local-currency median preferred, else our Phase 4D
    # EUR-sample median (labeled second source) — mirrors the SQL COALESCE
    eur_median = (fact_current_eur.groupby("city_sk")["price_per_night"].median()
                  .rename("eur_sample_median"))
    ia_val = c["ia_median_price_current_local"]
    fallback = c["city_sk"].map(eur_median)
    price_val = ia_val.combine_first(fallback)
    price_cur = c["ia_price_currency"].where(ia_val.notna(),
                                             fallback.notna().map({True: "EUR", False: None}))
    price_src = pd.Series(
        ["Inside Airbnb current" if ia else
         ("airbnb_playwright_eur_2026-07-04" if fb else "unavailable")
         for ia, fb in zip(ia_val.notna(), fallback.notna())], index=c.index)
    return pd.DataFrame({
        "city": c["city"],
        "gdp_per_capita_display_value": gdp_val,
        "gdp_per_capita_display_source": gdp_src,
        "gdp_per_capita_display_currency": gdp_cur,
        "current_price_signal_value": price_val,
        "current_price_signal_source": price_src,
        "current_price_signal_currency": price_cur,
    })


def test_city_context_gdp_fallback_covers_all_cities(frames):
    ctx = _city_context(frames["dim_city"], frames["fact_current_eur"])
    assert ctx["gdp_per_capita_display_value"].notna().all()  # WB covers all 10


def test_city_context_gdp_source_and_currency(frames):
    ctx = _city_context(frames["dim_city"], frames["fact_current_eur"]).set_index("city")
    # Only London falls back to World Bank (USD) now — Lisbon is fixed via the
    # NUTS-2024 code PT1A (A-019); others use Eurostat (EUR)
    assert ctx.loc["london", "gdp_per_capita_display_source"] == "World Bank country 2021"
    assert ctx.loc["london", "gdp_per_capita_display_currency"] == "USD"
    assert ctx.loc["lisbon", "gdp_per_capita_display_source"] == "Eurostat NUTS2 2021"
    assert ctx.loc["lisbon", "gdp_per_capita_display_currency"] == "EUR"
    assert ctx.loc["paris", "gdp_per_capita_display_source"] == "Eurostat NUTS2 2021"
    assert ctx.loc["paris", "gdp_per_capita_display_currency"] == "EUR"


def test_city_context_price_signal_covers_all_labeled(frames):
    ctx = _city_context(frames["dim_city"], frames["fact_current_eur"]).set_index("city")
    # All 10 covered: 9 via Inside Airbnb (local currency), Paris via the
    # labeled Phase 4D EUR-sample fallback (A-013). Never EGP, never unlabeled.
    assert ctx["current_price_signal_value"].notna().all()
    assert ctx.loc["paris", "current_price_signal_source"] == "airbnb_playwright_eur_2026-07-04"
    assert ctx.loc["paris", "current_price_signal_currency"] == "EUR"
    assert ctx.loc["budapest", "current_price_signal_source"] == "Inside Airbnb current"
    assert (ctx["current_price_signal_source"] != "unavailable").all()
    assert "EGP" not in ctx["current_price_signal_currency"].dropna().unique()


def test_dim_city_ia_currency_labels(frames):
    """A-011 correction: IA prices are LOCAL currency, labeled per city."""
    dim = frames["dim_city"].set_index("city")
    assert "ia_median_price_current_usd" not in dim.columns  # mislabel is gone
    assert dim.loc["budapest", "ia_price_currency"] == "HUF"
    assert dim.loc["london", "ia_price_currency"] == "GBP"
    assert pd.isna(dim.loc["paris", "ia_price_currency"])  # price NULL upstream
    eurozone = ["amsterdam", "athens", "barcelona", "berlin", "lisbon", "rome", "vienna"]
    assert (dim.loc[eurozone, "ia_price_currency"] == "EUR").all()


def test_dim_city_wikidata_context(frames):
    """A-018: Wikidata context populated for all 10 cities, density consistent."""
    dim = frames["dim_city"]
    for col in ("wiki_city_population", "wiki_city_area_km2",
                "wiki_population_density", "wiki_data_qid", "wiki_fetch_date"):
        assert dim[col].notna().all(), f"{col} has NULLs"
    recomputed = (dim["wiki_city_population"].astype(float)
                  / dim["wiki_city_area_km2"]).round(0)
    assert (abs(dim["wiki_population_density"] - recomputed) <= 1.0).all()


# ------------------------------------------------------------------ #
# Phase 4G-b: 1:1 ListingLocationContext extension (A-022)            #
# ------------------------------------------------------------------ #

def test_context_row_count_matches_fact(frames):
    ctx = frames["listing_location_context"]
    assert len(ctx) == len(frames["fact_listing"]) == EXPECTED_FACT_LISTING


def test_context_keys_identical_to_fact(frames):
    ctx = frames["listing_location_context"]
    fact = frames["fact_listing"]
    assert ctx["listing_sk"].is_unique
    assert ctx["listing_sk"].equals(fact["listing_sk"])


def test_context_key_alignment_spot_check(frames):
    """Same deterministic sort as the fact => city agrees row-for-row.

    Recompute city from the enriched frame with the identical lineage sort,
    then verify it matches the fact's city_sk resolved through dim_city.
    """
    enriched = pd.read_parquet(ENRICHED_PARQUET)
    city_sorted = (enriched.sort_values(["source_file", "source_row_id"])
                   .reset_index(drop=True)["city"].str.lower())
    fact = frames["fact_listing"]
    dim_city = frames["dim_city"].set_index("city_sk")["city"]
    fact_city = fact["city_sk"].map(dim_city).reset_index(drop=True)
    assert (city_sorted == fact_city).all()


def test_context_status_domain_and_radius_consistency(frames):
    ctx = frames["listing_location_context"]
    allowed = {"ok_300m", "ok_500m", "ok_1000m", "insufficient_neighbors"}
    assert set(ctx["ia_context_coverage_status"].unique()) <= allowed
    insufficient = ctx["ia_context_coverage_status"] == "insufficient_neighbors"
    assert (ctx["ia_context_radius_m"].isna() == insufficient).all()
    assert set(ctx["ia_context_radius_m"].dropna().unique()) <= {300, 500, 1000}


def test_context_numeric_nulls_only_where_documented(frames):
    """Aggregates NULL only for insufficient rows or source-driven gaps."""
    ctx = frames["listing_location_context"]
    covered = ctx["ia_context_coverage_status"] != "insufficient_neighbors"
    # a covered row may still lack rating (all-unrated pocket) but never
    # availability/min-nights/amenities beyond the guard rows
    assert ctx.loc[~covered, "ia_context_median_rating_current"].isna().all()
    assert ctx.loc[covered, "ia_context_median_availability_365_current"].notna().mean() > 0.999


def test_context_currency_companion_rule(frames):
    ctx = frames["listing_location_context"]
    assert (ctx["ia_context_price_currency"].isna()
            == ctx["ia_context_median_price_local_current"].isna()).all()
    assert set(ctx["ia_context_price_currency"].dropna().unique()) <= {"EUR", "GBP", "HUF"}


def test_context_paris_price_null(frames):
    enriched = pd.read_parquet(ENRICHED_PARQUET)
    city_sorted = (enriched.sort_values(["source_file", "source_row_id"])
                   .reset_index(drop=True)["city"].str.lower())
    ctx = frames["listing_location_context"]
    paris = ctx[(city_sorted == "paris").to_numpy()]
    assert paris["ia_context_median_price_local_current"].isna().all()
    assert paris["ia_context_price_index_city_current"].isna().all()


def test_context_price_index_positive_and_no_current_sample_link(frames):
    ctx = frames["listing_location_context"]
    idx = ctx["ia_context_price_index_city_current"].dropna()
    assert (idx > 0).all()
    # context stays separate from the current-sample facts
    assert "current_sample_sk" not in ctx.columns
    assert "source_url_hash" not in ctx.columns
