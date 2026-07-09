"""Phase 4G tests — IA location-context tiered radius aggregation (4G-a2).

Unit tests run against a tiny synthetic Inside Airbnb cache in tmp_path (no
data dependency); contract tests validate the rebuilt enriched parquet and
skip cleanly where it doesn't exist.
"""

from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from airbnb_dwh.config import PROJECT_ROOT
from airbnb_dwh.external.ia_location_context import (
    CITY_PRICE_CURRENCY,
    IA_CONTEXT_COLS,
    STATUS_INSUFFICIENT,
    enrich_ia_location_context,
)

ENRICHED = PROJECT_ROOT / "data" / "silver" / "listings_enriched.parquet"

# Cluster center; 0.0002° lat ≈ 22 m, so all 6 cluster points sit well
# inside a 300 m radius of it. Offsets used in tests:
#   +0.004° ≈ 445 m (inside 500 m tier), +0.007° ≈ 780 m (inside 1000 m tier),
#   +0.1°   ≈ 11 km (outside every tier).
LAT0, LNG0 = 37.9800, 23.7300


def _write_ia_cache(tmp: Path, city: str, scores: list[float]) -> Path:
    n = len(scores)
    ia = pd.DataFrame({
        "latitude": [LAT0 + i * 0.0002 for i in range(n)],
        "longitude": [LNG0] * n,
        "review_scores_rating": scores,
        "number_of_reviews": [10 * (i + 1) for i in range(n)],
        "host_is_superhost": ["t", "f", "t", "f", "f", "f"][:n],
        "room_type": (["Entire home/apt"] * (n - 1)) + ["Private room"],
        "price": [f"${100 + 10 * i}.00" for i in range(n)],
        "availability_365": [100 + i for i in range(n)],
        "minimum_nights": [2] * n,
        "amenities": ['["Wifi", "Kitchen", "Heating"]'] * n,
        "neighbourhood_cleansed": ["Plaka"] * (n - 1) + ["Kolonaki"],
    })
    path = tmp / f"{city}_listings.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        ia.to_csv(fh, index=False)
    return path


def _listings_df(offsets=(0.0, 0.1)) -> pd.DataFrame:
    return pd.DataFrame({
        "city": ["athens"] * len(offsets),
        "lat": [LAT0 + o for o in offsets],
        "lng": [LNG0] * len(offsets),
        "real_sum": [200.0 + 100 * i for i in range(len(offsets))],
    })


SCORES = [4.0, 4.5, 5.0, 4.8, 4.2, 4.6]


# ------------------------------------------------------------------ #
# Aggregation, tiers, metadata                                        #
# ------------------------------------------------------------------ #

def test_aggregates_within_primary_tier(tmp_path):
    _write_ia_cache(tmp_path, "athens", scores=SCORES)
    out = enrich_ia_location_context(_listings_df(), tmp_path,
                                     radii_m=(300, 500, 1000), min_neighbors=5)
    assert list(out.columns[-len(IA_CONTEXT_COLS):]) == IA_CONTEXT_COLS
    r = out.iloc[0]
    assert r["ia_context_listing_count"] == 6
    assert r["ia_context_radius_m"] == 300
    assert r["ia_context_coverage_status"] == "ok_300m"
    assert r["ia_context_median_rating_current"] == pytest.approx(4.55, abs=0.01)
    assert r["ia_context_superhost_share_current"] == pytest.approx(2 / 6, abs=0.01)
    assert r["ia_context_entire_home_share_current"] == pytest.approx(5 / 6, abs=0.01)
    assert r["ia_context_median_price_local_current"] == pytest.approx(125.0, abs=0.1)
    assert r["ia_context_price_currency"] == "EUR"
    # index = radius median / citywide median — identical sets here → 1.0
    assert r["ia_context_price_index_city_current"] == pytest.approx(1.0, abs=0.01)
    assert r["ia_context_median_amenity_count_current"] == 3
    assert r["ia_context_neighbourhood"] == "Plaka"
    assert r["ia_context_nearest_listing_m"] < 50
    # existing columns untouched
    assert out["real_sum"].tolist() == [200.0, 300.0]


def test_tiered_fallback_records_wider_radius(tmp_path):
    _write_ia_cache(tmp_path, "athens", scores=SCORES)
    # ~445 m from the cluster: sparse at 300 m, covered at 500 m
    out = enrich_ia_location_context(_listings_df(offsets=(0.004,)), tmp_path,
                                     radii_m=(300, 500, 1000), min_neighbors=5)
    r = out.iloc[0]
    assert r["ia_context_radius_m"] == 500
    assert r["ia_context_coverage_status"] == "ok_500m"
    assert r["ia_context_listing_count"] == 6
    assert r["ia_context_median_rating_current"] == pytest.approx(4.55, abs=0.01)
    # ~780 m: needs the 1000 m tier
    out2 = enrich_ia_location_context(_listings_df(offsets=(0.007,)), tmp_path,
                                      radii_m=(300, 500, 1000), min_neighbors=5)
    assert out2.iloc[0]["ia_context_coverage_status"] == "ok_1000m"


def test_insufficient_at_every_tier_stays_null(tmp_path):
    _write_ia_cache(tmp_path, "athens", scores=SCORES)
    out = enrich_ia_location_context(_listings_df(), tmp_path,
                                     radii_m=(300, 500, 1000), min_neighbors=5)
    far = out.iloc[1]  # ~11 km away
    assert far["ia_context_coverage_status"] == STATUS_INSUFFICIENT
    assert pd.isna(far["ia_context_radius_m"])
    assert far["ia_context_listing_count"] == 0
    assert np.isnan(far["ia_context_median_rating_current"])
    assert far["ia_context_price_currency"] is None
    assert far["ia_context_neighbourhood"] is None
    # nearest distance is still reported (transparency metric)
    assert far["ia_context_nearest_listing_m"] > 1_000


def test_missing_cache_yields_nulls_not_error(tmp_path):
    out = enrich_ia_location_context(_listings_df(), tmp_path,
                                     radii_m=(300, 500, 1000), min_neighbors=5)
    assert len(out) == 2
    assert (out["ia_context_coverage_status"] == STATUS_INSUFFICIENT).all()
    assert out["ia_context_median_rating_current"].isna().all()


def test_scale_guard_nulls_suspect_scores(tmp_path):
    # 0-100-scaled scores must be NULLed, never silently rescaled or mixed
    _write_ia_cache(tmp_path, "athens", scores=[95.0, 90.0, 98.0, 92.0, 96.0, 91.0])
    out = enrich_ia_location_context(_listings_df(), tmp_path,
                                     radii_m=(300, 500, 1000), min_neighbors=5)
    r = out.iloc[0]
    assert np.isnan(r["ia_context_median_rating_current"])
    assert r["ia_context_median_price_local_current"] == pytest.approx(125.0, abs=0.1)


def test_currency_map_matches_a011():
    assert CITY_PRICE_CURRENCY["london"] == "GBP"
    assert CITY_PRICE_CURRENCY["budapest"] == "HUF"
    assert CITY_PRICE_CURRENCY["paris"] is None
    assert sum(1 for v in CITY_PRICE_CURRENCY.values() if v == "EUR") == 7


# ------------------------------------------------------------------ #
# Contract tests against the rebuilt enriched parquet                 #
# ------------------------------------------------------------------ #

needs_enriched = pytest.mark.skipif(
    not ENRICHED.exists(), reason="listings_enriched.parquet not built"
)


@needs_enriched
def test_enriched_contract_71_cols_and_invariants():
    df = pd.read_parquet(ENRICHED)
    assert df.shape == (51_707, 71)
    for col in IA_CONTEXT_COLS:
        assert col in df.columns, f"missing {col}"
    assert round(float(df["real_sum"].min()), 2) == 34.78
    assert round(float(df["real_sum"].max()), 2) == 18_545.45


@needs_enriched
def test_enriched_tier_and_status_domains():
    df = pd.read_parquet(ENRICHED)
    assert set(df["ia_context_coverage_status"].unique()) <= {
        "ok_300m", "ok_500m", "ok_1000m", STATUS_INSUFFICIENT}
    assert set(df["ia_context_radius_m"].dropna().unique()) <= {300, 500, 1000}
    # radius NULL exactly where status says insufficient
    assert (df["ia_context_radius_m"].isna()
            == (df["ia_context_coverage_status"] == STATUS_INSUFFICIENT)).all()
    covered = (df["ia_context_coverage_status"] != STATUS_INSUFFICIENT).mean()
    assert covered > 0.99  # observed 99.67%


@needs_enriched
def test_enriched_values_plausible_and_honest():
    df = pd.read_parquet(ENRICHED)
    rating = df["ia_context_median_rating_current"].dropna()
    assert ((rating >= 0) & (rating <= 5)).all()
    for share_col in ("ia_context_superhost_share_current",
                      "ia_context_entire_home_share_current"):
        s = df[share_col].dropna()
        assert ((s >= 0) & (s <= 1)).all()
    idx = df["ia_context_price_index_city_current"].dropna()
    assert (idx > 0).all()
    assert 0.9 < idx.median() < 1.1        # index clusters around the city median
    # honest gaps remain — no imputation
    assert df["ia_context_median_rating_current"].isna().any()
    # currency present iff price present (row-consistent companion)
    assert (df["ia_context_price_currency"].isna()
            == df["ia_context_median_price_local_current"].isna()).all()
    assert set(df["ia_context_price_currency"].dropna().unique()) <= {"EUR", "GBP", "HUF"}


@needs_enriched
def test_enriched_paris_price_null_propagates():
    """Upstream A-013: the Paris IA export has no prices — price, currency and
    index must be NULL for every Paris row, never filled cross-source."""
    df = pd.read_parquet(ENRICHED)
    paris = df[df["city"] == "paris"]
    assert paris["ia_context_median_price_local_current"].isna().all()
    assert paris["ia_context_price_index_city_current"].isna().all()
    assert paris["ia_context_price_currency"].isna().all()
    # ...while its non-price aggregates are well covered
    assert paris["ia_context_median_rating_current"].notna().mean() > 0.95
