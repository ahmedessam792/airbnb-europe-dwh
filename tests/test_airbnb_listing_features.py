"""Phase 4F tests — zero-network listing-feature re-parse.

Fixture-HTML tests exercise the parser with no data dependency; contract
tests validate the generated features parquet against the canonical EUR
sample and skip cleanly on machines where the artifacts don't exist.
"""

from __future__ import annotations

import base64
import hashlib
import json

import pytest

pytest.importorskip("bs4", reason="Phase 4C optional deps not installed")

import pandas as pd  # noqa: E402

from airbnb_dwh.external.airbnb_current_sample.build_listing_features import (  # noqa: E402
    FEATURE_COLUMNS,
)
from airbnb_dwh.external.airbnb_current_sample.config import (  # noqa: E402
    EUR_SAMPLE_PARQUET,
    LISTING_FEATURE_COVERAGE_JSON,
    LISTING_FEATURES_PARQUET,
)
from airbnb_dwh.external.airbnb_current_sample.parse_card_features import (  # noqa: E402
    _split_title,
    parse_card_features,
    parse_features_page,
    parse_page1_coordinates,
)


def _sha(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def _card(room_id: str, title: str, body: str) -> str:
    return f'''
    <div data-testid="card-container">
      <a href="/rooms/{room_id}?adults=2&check_in=2026-08-03"></a>
      <div data-testid="listing-card-title">{title}</div>
      <div>{body}</div>
    </div>'''


FIXTURE_HTML = "<html><body>" + _card(
    "12345",
    "Apartment in Monastiraki",
    "Guest favorite 1 bedroom , 1 queen bed , 1 shared bath "
    "€124 for 2 nights 4.74 out of 5 average rating,  1,107 reviews",
) + _card(
    "67890",
    "Room in boutique hotel in Athens",
    "Superhost 2 beds €90 for 2 nights",  # no rating: new listing
) + _card(
    "55555",
    "Villa with pool",  # no " in " — property type only, no location label
    "3 bedrooms 4 beds 2.5 baths 5.0 out of 5 average rating,  4 reviews",
) + "</body></html>"


# ------------------------------------------------------------------ #
# Card parsing                                                        #
# ------------------------------------------------------------------ #

def test_parse_full_card():
    rows = parse_card_features(FIXTURE_HTML)
    assert len(rows) == 3
    r = rows[0]
    assert r["source_url_hash"] == _sha("https://www.airbnb.com/rooms/12345")
    assert r["current_rating"] == 4.74
    assert r["current_reviews_count"] == 1107
    assert r["current_property_type"] == "Apartment"
    assert r["current_location_label"] == "Monastiraki"
    assert r["current_bedrooms"] == 1
    assert r["current_beds"] == 1
    assert r["current_bed_type_text"] == "1 queen bed"
    assert r["current_bathrooms_text"] == "1 shared bath"
    assert r["current_guest_favorite_badge"] is True
    assert r["current_is_superhost_badge"] is False


def test_parse_card_without_rating_stays_null():
    r = parse_card_features(FIXTURE_HTML)[1]
    assert r["current_rating"] is None
    assert r["current_reviews_count"] is None
    assert r["current_is_superhost_badge"] is True
    assert r["current_beds"] == 2 and r["current_bedrooms"] is None


def test_bed_count_never_swallows_bedrooms():
    r = parse_card_features(FIXTURE_HTML)[2]
    assert r["current_bedrooms"] == 3
    assert r["current_beds"] == 4
    assert r["current_bathrooms_text"] == "2.5 baths"


def test_title_split_rules():
    assert _split_title("Apartment in Monastiraki") == ("Apartment", "Monastiraki")
    # rsplit: compound property types keep their full name
    assert _split_title("Room in boutique hotel in Athens") == (
        "Room in boutique hotel", "Athens")
    assert _split_title("Villa with pool") == ("Villa with pool", None)
    assert _split_title("") == (None, None)


def test_query_params_stripped_from_hash():
    rows = parse_card_features(FIXTURE_HTML)
    # hash must be of the CLEAN canonical URL — same recipe as parse_results
    assert rows[0]["source_url_hash"] == _sha("https://www.airbnb.com/rooms/12345")


def test_no_raw_urls_or_ids_in_output():
    for row in parse_card_features(FIXTURE_HTML):
        for value in row.values():
            assert "airbnb.com" not in str(value)
            assert "/rooms/" not in str(value)


def test_blocked_page_yields_no_rows():
    rows, reason = parse_features_page("<html>Are you a human</html>")
    assert rows == [] and reason is not None


# ------------------------------------------------------------------ #
# Page-1 deferred-state coordinates                                   #
# ------------------------------------------------------------------ #

def _deferred_state_html(room_id: str, lat: float, lng: float) -> str:
    b64 = base64.b64encode(f"DemandStayListing:{room_id}".encode()).decode()
    payload = {"niobeClientData": [[None, {"data": {"presentation": {"staysSearch": {
        "results": {"searchResults": [{"demandStayListing": {
            "id": b64,
            "location": {"coordinate": {"latitude": lat, "longitude": lng}},
        }}]}}}}}]]}
    return (f"<html><script data-deferred-state-0=\"true\" data-deferred-state>"
            f"{json.dumps(payload)}</script></html>")


def test_page1_coordinates_decode_and_hash():
    coords = parse_page1_coordinates(_deferred_state_html("98765", 52.37, 4.89))
    assert coords == {_sha("https://www.airbnb.com/rooms/98765"): (52.37, 4.89)}


def test_page1_coordinates_malformed_json_is_empty():
    assert parse_page1_coordinates("<html>no script here</html>") == {}
    assert parse_page1_coordinates(
        "<html><script data-deferred-state>not json</script></html>") == {}


# ------------------------------------------------------------------ #
# Contract tests against the generated artifacts (skip if absent)     #
# ------------------------------------------------------------------ #

needs_artifacts = pytest.mark.skipif(
    not (LISTING_FEATURES_PARQUET.exists() and EUR_SAMPLE_PARQUET.exists()),
    reason="Phase 4F artifacts not built on this machine",
)


@needs_artifacts
def test_features_align_one_to_one_with_sample():
    feats = pd.read_parquet(LISTING_FEATURES_PARQUET)
    sample = pd.read_parquet(EUR_SAMPLE_PARQUET)
    assert list(feats.columns) == FEATURE_COLUMNS
    assert len(feats) == len(sample)
    assert set(feats.source_url_hash) == set(sample.source_url_hash)
    assert (feats.feature_coverage_status == "ok").all()


@needs_artifacts
def test_sample_parquet_untouched_by_reparse():
    sample = pd.read_parquet(EUR_SAMPLE_PARQUET)
    assert len(sample) == 2752
    assert len(sample.columns) == 16          # original 4D schema, no additions
    assert (sample.currency == "EUR").all()


@needs_artifacts
def test_feature_values_plausible_and_honest():
    feats = pd.read_parquet(LISTING_FEATURES_PARQUET)
    rated = feats.current_rating.dropna()
    assert ((rated >= 0) & (rated <= 5)).all()
    assert feats.current_rating.notna().mean() > 0.80      # ~91% observed
    assert feats.current_rating.isna().any()               # honest NULLs remain
    coords = feats.current_lat.notna()
    assert 0 < coords.sum() < len(feats) * 0.2             # page-1 subset only
    assert (feats.loc[coords, "current_location_precision"]
            == "airbnb_search_approximate_page1_only").all()
    for col in ("current_property_type", "current_location_label",
                "current_bed_type_text", "current_bathrooms_text"):
        assert not feats[col].astype(str).str.contains("airbnb.com|/rooms/").any()


@needs_artifacts
def test_coverage_report_schema():
    rep = json.loads(LISTING_FEATURE_COVERAGE_JSON.read_text(encoding="utf-8"))
    assert rep["network_requests"] == 0
    assert rep["overall"]["rows"] == 2752
    assert set(rep["per_city"]) == {
        "amsterdam", "athens", "barcelona", "berlin", "budapest",
        "lisbon", "london", "paris", "rome", "vienna",
    }
    for cov in rep["per_city"].values():
        assert 0.0 <= cov["current_rating_coverage"] <= 1.0
