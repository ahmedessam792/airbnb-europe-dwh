"""Phase 4C experimental tests — Playwright + BeautifulSoup collector.

No network, no browser. Three groups:
  1. bs4 parse-unit tests, including parity checks against the v2 regex
     parser on identical fixture HTML (both parsers must agree).
  2. Pilot output tests (skipped until a pilot run exists).
  3. Isolation: the experiment writes only to its own directory and shares
     the v2 compliance policy (block detection is the same function).

bs4 is an optional dependency (requirements-scraping.txt) — the whole module
skips cleanly when it is not installed.
"""

from __future__ import annotations

import pandas as pd
import pytest

pytest.importorskip("bs4", reason="Phase 4C optional deps not installed")

from airbnb_dwh.config import PROJECT_ROOT
from airbnb_dwh.external.airbnb_current_sample.bs4_parse_results import (
    parse_cards_bs4,
    parse_city_page_bs4,
)
from airbnb_dwh.external.airbnb_current_sample.config import (
    COVERAGE_VALUES,
    OUTPUT_COLUMNS,
)
from airbnb_dwh.external.airbnb_current_sample.parse_results import parse_cards

# Reuse the v2 fixture pages so parser parity is tested on identical input.
from tests.test_airbnb_current_sample import (
    CAPTCHA_PAGE,
    CARD_NO_PRICE,
    CARD_OK,
    EGP_CARD,
    NORMAL_PAGE_WITH_CAPTCHA_IN_JS,
)

PILOT_PARQUET = (
    PROJECT_ROOT / "data" / "external" / "airbnb_current_sample_playwright"
    / "airbnb_current_price_sample_pilot.parquet"
)


# ------------------------------------------------------------------ #
# 1. bs4 parse units + parity with the v2 regex parser                #
# ------------------------------------------------------------------ #

def test_bs4_parses_two_cards():
    rows = parse_cards_bs4(CARD_OK, nights=2)
    assert len(rows) == 2
    assert [r["sample_rank"] for r in rows] == [1, 2]


def test_bs4_prefers_total_price():
    rows = parse_cards_bs4(CARD_OK, nights=2)
    assert rows[0]["current_price"] == 450.0
    assert rows[0]["currency"] == "EUR"
    assert rows[0]["notes"] is None


def test_bs4_egp_locale():
    rows = parse_cards_bs4(EGP_CARD, nights=2)
    assert rows[0]["current_price"] == 18059.0
    assert rows[0]["currency"] == "EGP"


def test_bs4_missing_price_null_with_note():
    rows = parse_cards_bs4(CARD_NO_PRICE, nights=2)
    assert rows[0]["current_price"] is None
    assert rows[0]["notes"] == "no price element visible on card"


def test_bs4_blocked_page_shares_v2_policy():
    rows, reason = parse_city_page_bs4(CAPTCHA_PAGE, nights=2)
    assert rows == [] and reason == "captcha"
    # captcha string inside JS config on a normal page must NOT block
    rows, reason = parse_city_page_bs4(NORMAL_PAGE_WITH_CAPTCHA_IN_JS, nights=2)
    assert reason is None and len(rows) == 1


@pytest.mark.parametrize("fixture", [CARD_OK, CARD_NO_PRICE, EGP_CARD],
                         ids=["two-cards", "no-price", "egp"])
def test_bs4_and_regex_parsers_agree(fixture: str):
    """Both parsers must produce identical rows on identical HTML."""
    regex_rows = parse_cards(fixture, nights=2)
    bs4_rows = parse_cards_bs4(fixture, nights=2)
    assert len(regex_rows) == len(bs4_rows)
    for r, b in zip(regex_rows, bs4_rows):
        for key in ("current_price", "currency", "price_per_night",
                    "room_type", "source_url_hash", "listing_title_hash",
                    "sample_rank"):
            assert r[key] == b[key], f"parser disagreement on {key}"


# ------------------------------------------------------------------ #
# 2. Pilot output tests (skip cleanly until a pilot run exists)       #
# ------------------------------------------------------------------ #

@pytest.fixture(scope="session")
def pilot_df() -> pd.DataFrame:
    if not PILOT_PARQUET.exists():
        pytest.skip("Pilot has not run yet — no parquet to validate")
    return pd.read_parquet(PILOT_PARQUET)


def test_pilot_schema_matches_v2(pilot_df: pd.DataFrame):
    assert list(pilot_df.columns) == OUTPUT_COLUMNS


def test_pilot_cities(pilot_df: pd.DataFrame):
    assert set(pilot_df["city"].unique()) <= {"amsterdam", "athens"}


def test_pilot_scrape_method(pilot_df: pd.DataFrame):
    assert set(pilot_df["scrape_method"].unique()) == {"playwright_headed_no_evasion"}


def test_pilot_price_currency_pairing(pilot_df: pd.DataFrame):
    priced = pilot_df["current_price"].notna()
    assert pilot_df.loc[priced, "currency"].notna().all()


def test_pilot_coverage_enum(pilot_df: pd.DataFrame):
    assert set(pilot_df["coverage_status"].unique()) <= COVERAGE_VALUES


def test_pilot_no_url_dupes_within_city(pilot_df: pd.DataFrame):
    with_url = pilot_df[pilot_df["source_url_hash"].notna()]
    assert not with_url.duplicated(subset=["city", "source_url_hash"]).any()


# ------------------------------------------------------------------ #
# 3. Isolation                                                        #
# ------------------------------------------------------------------ #

def test_experiment_output_separate_from_v2():
    """The experiment must never write into the accepted v2 output directory."""
    import airbnb_dwh.external.airbnb_current_sample.build_playwright_sample as bp
    assert "airbnb_current_sample_playwright" in str(bp._CACHE_DIR)
    v2_output = (PROJECT_ROOT / "data" / "external" / "airbnb_current_sample"
                 / "airbnb_current_price_sample.parquet")
    assert str(bp._CACHE_DIR) not in str(v2_output)


def test_eur_experiment_config_is_isolated():
    """The EUR run (Phase 4D) must be additive: EUR-suffixed outputs, own raw
    subdir, currency threaded through — never clobbering the EGP artifacts."""
    import airbnb_dwh.external.airbnb_current_sample.build_playwright_sample as bp

    egp_cfg, _, egp_name = bp._experiment_config(full=True, currency=None)
    eur_cfg, _, eur_name = bp._experiment_config(full=True, currency="EUR")

    # EGP (default) run unchanged
    assert egp_name == "airbnb_current_price_sample_full.parquet"
    assert egp_cfg.display_currency is None
    assert egp_cfg.raw_dirname == "raw"

    # EUR run isolated
    assert eur_name == "airbnb_current_price_sample_eur_full.parquet"
    assert eur_cfg.display_currency == "EUR"
    assert eur_cfg.raw_dirname == "raw_eur"
    assert eur_name != egp_name and eur_cfg.raw_dir != egp_cfg.raw_dir


def test_historical_real_sum_untouched_by_experiment():
    enriched = PROJECT_ROOT / "data" / "silver" / "listings_enriched.parquet"
    if not enriched.exists():
        pytest.skip("listings_enriched.parquet not built on this machine")
    df = pd.read_parquet(enriched)
    assert df.shape == (51_707, 71)  # 71 since Phase 4G-a2 (15 ia_context_* columns)
    assert round(float(df["real_sum"].min()), 2) == 34.78
    assert round(float(df["real_sum"].max()), 2) == 18_545.45
