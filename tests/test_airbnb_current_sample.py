"""Gate 4B tests — Airbnb current price sample module.

Three groups, none of which use the network or Selenium:
  1. Parse-unit tests on fixture HTML strings (always run).
  2. Output tests on the sample parquet (skipped if collection hasn't run).
  3. Isolation tests proving the historical data is untouched and the
     module is not imported by the production pipeline (always run).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from airbnb_dwh.config import PROJECT_ROOT
from airbnb_dwh.external.airbnb_current_sample.config import (
    COVERAGE_VALUES,
    KNOWN_CITIES,
    OUTPUT_COLUMNS,
    SamplingConfig,
    load_sampling_config,
    search_url,
    stay_dates,
)
from airbnb_dwh.external.airbnb_current_sample.parse_results import (
    detect_block,
    parse_cards,
    parse_city_page,
)

SAMPLE_PARQUET = (
    PROJECT_ROOT / "data" / "external" / "airbnb_current_sample"
    / "airbnb_current_price_sample.parquet"
)
ENRICHED_PARQUET = PROJECT_ROOT / "data" / "silver" / "listings_enriched.parquet"

# ------------------------------------------------------------------ #
# Fixture HTML                                                        #
# ------------------------------------------------------------------ #

CARD_OK = """
<div data-testid="card-container">
  <a href="/rooms/12345678?adults=2"><span
    data-testid="listing-card-title">Apartment in Amsterdam</span></a>
  <span>&euro; 210 night</span>
  <span>€ 450 total before taxes</span>
</div>
<div data-testid="card-container">
  <a href="/rooms/87654321"><span
    data-testid="listing-card-title">Private room in Amsterdam</span></a>
  <span>€ 180 for 2 nights</span>
</div>
"""

CARD_NO_PRICE = """
<div data-testid="card-container">
  <a href="/rooms/555"><span
    data-testid="listing-card-title">Entire rental unit in Paris</span></a>
  <span>Availability on request</span>
</div>
"""

CAPTCHA_PAGE = """
<html><body>
  <h1>Please complete the CAPTCHA to continue</h1>
</body></html>
"""

LOGIN_WALL = """
<html><body><p>Log in or sign up to see search results.</p></body></html>
"""

# Regression: a NORMAL results page whose embedded JS config mentions captcha —
# exactly what real Airbnb pages contain ("disable_google_recaptcha" etc.).
# Must NOT be classified as blocked.
NORMAL_PAGE_WITH_CAPTCHA_IN_JS = """
<html><head><script type="application/json">
{"disable_google_recaptcha":true,"membership.resize_captcha":{"isLaunched":true}}
</script></head><body>
<div data-testid="card-container">
  <a href="/rooms/999"><span
    data-testid="listing-card-title">Loft in Berlin</span></a>
  <span>€ 300 for 2 nights</span>
</div>
</body></html>
"""

# Regression: EGP locale pricing as served to Egyptian visitors —
# Arabic currency token + &nbsp; entity + thousands separator,
# with markup between the amount and the "for 2 nights" text.
EGP_CARD = """
<div data-testid="card-container">
  <a href="/rooms/424242"><span
    data-testid="listing-card-title">Bed and breakfast in Amsterdam</span></a>
  <span>ج.م&nbsp;18,059</span><span class="deco"></span><span>for 2 nights</span>
</div>
"""


# ------------------------------------------------------------------ #
# 1. Parse-unit tests                                                 #
# ------------------------------------------------------------------ #

def test_detect_block_captcha():
    assert detect_block(CAPTCHA_PAGE) == "captcha"


def test_detect_block_login_wall():
    assert detect_block(LOGIN_WALL) == "log in or sign up to see"


def test_detect_block_clean_page():
    assert detect_block(CARD_OK) is None


def test_parse_cards_two_results():
    rows = parse_cards(CARD_OK, nights=2)
    assert len(rows) == 2
    assert rows[0]["sample_rank"] == 1
    assert rows[1]["sample_rank"] == 2


def test_parse_prefers_total_price():
    rows = parse_cards(CARD_OK, nights=2)
    # first card shows €210/night and €450 total — the total must win
    assert rows[0]["current_price"] == 450.0
    assert rows[0]["price_per_night"] == 225.0
    assert rows[0]["currency"] == "EUR"
    assert rows[0]["notes"] is None


def test_normal_page_with_captcha_in_js_not_blocked():
    """Real Airbnb pages mention 'captcha' in JS config — never a block signal
    when result cards are present."""
    assert detect_block(NORMAL_PAGE_WITH_CAPTCHA_IN_JS) is None
    rows, reason = parse_city_page(NORMAL_PAGE_WITH_CAPTCHA_IN_JS, nights=2)
    assert reason is None
    assert len(rows) == 1
    assert rows[0]["current_price"] == 300.0


def test_egp_locale_pricing_parsed():
    """Arabic EGP token + &nbsp; + thousands separator + markup before
    'for 2 nights' — the format actually served to Egyptian visitors."""
    rows = parse_cards(EGP_CARD, nights=2)
    assert len(rows) == 1
    assert rows[0]["current_price"] == 18059.0
    assert rows[0]["currency"] == "EGP"
    assert rows[0]["price_per_night"] == pytest.approx(9029.5)
    assert rows[0]["notes"] is None


def test_parse_for_n_nights_marker():
    rows = parse_cards(CARD_OK, nights=2)
    assert rows[1]["current_price"] == 180.0
    assert rows[1]["price_per_night"] == 90.0


def test_room_type_literal_mapping_only():
    rows = parse_cards(CARD_OK, nights=2)
    assert rows[0]["room_type"] == "unknown"          # "Apartment in ..." — never inferred
    assert rows[1]["room_type"] == "Private room"     # literal phrase present


def test_missing_price_yields_null_with_note():
    rows = parse_cards(CARD_NO_PRICE, nights=2)
    assert len(rows) == 1
    assert rows[0]["current_price"] is None
    assert rows[0]["currency"] is None
    assert rows[0]["notes"] == "no price element visible on card"
    assert rows[0]["room_type"] == "Entire home/apt"  # literal "Entire..." prefix


def test_urls_and_titles_stored_as_hashes_only():
    rows = parse_cards(CARD_OK, nights=2)
    for row in rows:
        assert len(row["source_url_hash"]) == 64      # sha256 hex
        assert len(row["listing_title_hash"]) == 64
        assert "/rooms/" not in str(row.values())
        assert "Amsterdam" not in str(row.values())


def test_blocked_page_returns_no_rows():
    rows, reason = parse_city_page(CAPTCHA_PAGE, nights=2)
    assert rows == []
    assert reason == "captcha"


def test_dedupe_on_url_hash():
    from airbnb_dwh.external.airbnb_current_sample.build_sample import _dedupe_rows
    rows = [
        {"source_url_hash": "a" * 64, "listing_title_hash": "t1", "current_price": 100.0},
        {"source_url_hash": "a" * 64, "listing_title_hash": "t1", "current_price": 100.0},
        {"source_url_hash": "b" * 64, "listing_title_hash": "t2", "current_price": 200.0},
        # no url hash → falls back to title+price key
        {"source_url_hash": None, "listing_title_hash": "t3", "current_price": 300.0},
        {"source_url_hash": None, "listing_title_hash": "t3", "current_price": 300.0},
        # no hashes at all → always kept (no safe identity)
        {"source_url_hash": None, "listing_title_hash": None, "current_price": 400.0},
        {"source_url_hash": None, "listing_title_hash": None, "current_price": 400.0},
    ]
    out = _dedupe_rows(rows)
    assert len(out) == 5  # 7 - 1 url dupe - 1 title dupe
    assert out[0]["source_url_hash"] == "a" * 64  # first-seen order preserved


def test_stay_dates_land_on_monday():
    cfg = SamplingConfig()
    check_in, check_out = stay_dates(cfg)
    assert check_in.weekday() == 0                    # Monday
    assert (check_out - check_in).days == cfg.nights


def test_search_url_has_no_session_state():
    cfg = load_sampling_config()
    check_in, check_out = stay_dates(cfg)
    url = search_url("london", "United Kingdom", check_in, check_out, cfg.guests)
    assert url.startswith("https://www.airbnb.com/s/London--United-Kingdom/homes")
    assert "adults=2" in url
    assert "token" not in url and "cookie" not in url


def test_search_url_currency_param():
    cfg = load_sampling_config()
    check_in, check_out = stay_dates(cfg)
    # default: no currency param (locale-served)
    assert "currency=" not in search_url("paris", "France", check_in, check_out, 2)
    # explicit EUR: public query param, still no login/session
    eur = search_url("paris", "France", check_in, check_out, 2, currency="EUR")
    assert eur.endswith("&currency=EUR")
    assert "token" not in eur and "cookie" not in eur


# ------------------------------------------------------------------ #
# 2. Output tests (skip cleanly until a collection run exists)        #
# ------------------------------------------------------------------ #

@pytest.fixture(scope="session")
def sample_df() -> pd.DataFrame:
    if not SAMPLE_PARQUET.exists():
        pytest.skip("Collection has not run yet — no sample parquet to validate")
    return pd.read_parquet(SAMPLE_PARQUET)


def test_output_columns(sample_df: pd.DataFrame):
    assert list(sample_df.columns) == OUTPUT_COLUMNS


def test_output_dates_populated(sample_df: pd.DataFrame):
    for col in ("scrape_date", "check_in_date", "check_out_date"):
        assert sample_df[col].notna().all(), f"{col} has null values"


def test_output_cities_valid(sample_df: pd.DataFrame):
    assert set(sample_df["city"].unique()) <= KNOWN_CITIES


def test_output_price_currency_pairing(sample_df: pd.DataFrame):
    priced = sample_df["current_price"].notna()
    assert pd.api.types.is_float_dtype(sample_df["current_price"])
    assert sample_df.loc[priced, "currency"].notna().all()


def test_output_coverage_enum(sample_df: pd.DataFrame):
    assert set(sample_df["coverage_status"].unique()) <= COVERAGE_VALUES


def test_output_aggregates_by_city(sample_df: pd.DataFrame):
    agg = sample_df.groupby("city")["price_per_night"].median()
    assert len(agg) == sample_df["city"].nunique()


def test_output_every_city_auditable(sample_df: pd.DataFrame):
    """Blocked cities must still appear — one status row each."""
    assert sample_df.groupby("city").size().min() >= 1


# ------------------------------------------------------------------ #
# 3. Isolation tests (always run)                                     #
# ------------------------------------------------------------------ #

def test_historical_real_sum_untouched():
    if not ENRICHED_PARQUET.exists():
        pytest.skip("listings_enriched.parquet not built on this machine")
    df = pd.read_parquet(ENRICHED_PARQUET)
    assert df.shape == (51_707, 71)  # 71 since Phase 4G-a2 (15 ia_context_* columns)
    assert round(float(df["real_sum"].min()), 2) == 34.78
    assert round(float(df["real_sum"].max()), 2) == 18_545.45


def test_collector_module_not_imported_anywhere():
    """No module may IMPORT the scraping collector package.

    The collector (Selenium/Playwright) must stay off the critical path. Note
    this checks for import statements, not mere mentions: the Phase 5 Gold layer
    legitimately *reads the produced parquet* by path (that is its job) — it does
    not import the collector code.
    """
    import re

    src_root = PROJECT_ROOT / "src" / "airbnb_dwh"
    # matches:  import airbnb_dwh.external.airbnb_current_sample...
    #           from airbnb_dwh.external.airbnb_current_sample... import ...
    import_re = re.compile(
        r"^\s*(?:from|import)\s+airbnb_dwh\.external\.airbnb_current_sample",
        re.MULTILINE,
    )
    offenders = []
    for py in src_root.rglob("*.py"):
        if "airbnb_current_sample" in py.parts:
            continue  # the package's own files may import within itself
        if import_re.search(py.read_text(encoding="utf-8")):
            offenders.append(str(py.relative_to(PROJECT_ROOT)))
    assert not offenders, f"Files import the isolated collector package: {offenders}"


def test_sample_output_is_gitignored():
    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/external/**" in gitignore
