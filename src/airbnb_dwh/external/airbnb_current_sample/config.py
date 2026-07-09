"""Sampling configuration for the Phase 4B Airbnb current price sample.

All tunables live in config/config.yaml under external.airbnb_current_sample;
this module reads them with safe defaults so the package also works if the
yaml block is missing. Nothing here is imported by the production pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from airbnb_dwh.config import PROJECT_ROOT, load_config

_CITY_REFERENCE = PROJECT_ROOT / "data" / "reference" / "city_reference.csv"

KNOWN_CITIES = frozenset({
    "amsterdam", "athens", "barcelona", "berlin", "budapest",
    "lisbon", "london", "paris", "rome", "vienna",
})

COVERAGE_OK = "ok"
COVERAGE_PARTIAL = "partial"
COVERAGE_BLOCKED = "blocked_or_unavailable"
COVERAGE_VALUES = frozenset({COVERAGE_OK, COVERAGE_PARTIAL, COVERAGE_BLOCKED})

SOURCE_NAME = "airbnb_public_search"
SCRAPE_METHOD = "selenium_headed_no_evasion"

OUTPUT_COLUMNS = [
    "city", "room_type", "scrape_date", "check_in_date", "check_out_date",
    "guests", "current_price", "currency", "price_per_night",
    "source_name", "source_url_hash", "listing_title_hash",
    "sample_rank", "scrape_method", "coverage_status", "notes",
]

# --- Phase 4F: listing-feature re-parse (zero network) --------------------- #
# Additive outputs under the Playwright experiment cache dir. The builder
# reads EUR_SAMPLE_PARQUET strictly read-only and must never write to it.
PLAYWRIGHT_CACHE_DIR = (
    PROJECT_ROOT / "data" / "external" / "airbnb_current_sample_playwright"
)
RAW_EUR_DIR = PLAYWRIGHT_CACHE_DIR / "raw_eur"
EUR_SAMPLE_PARQUET = (
    PLAYWRIGHT_CACHE_DIR / "airbnb_current_price_sample_eur_full.parquet"
)
LISTING_FEATURES_PARQUET = (
    PLAYWRIGHT_CACHE_DIR / "airbnb_current_listing_features_eur.parquet"
)
LISTING_FEATURE_COVERAGE_JSON = (
    PLAYWRIGHT_CACHE_DIR / "listing_feature_coverage_report.json"
)
FEATURE_SCRAPE_METHOD = "bs4_reparse_of_saved_search_snapshots"


@dataclass(frozen=True)
class SamplingConfig:
    guests: int = 2
    nights: int = 2
    check_in_days_ahead: int = 28       # rolled forward to next Monday
    max_results_per_city: int = 150
    min_results_per_city: int = 20
    pages_per_city: int = 6             # follow the visible "Next" button at most this many times
    inter_city_sleep_s: tuple[int, int] = (30, 60)
    inter_page_sleep_s: tuple[int, int] = (8, 15)
    page_load_timeout_s: int = 60
    card_wait_timeout_s: int = 30
    display_currency: str | None = None   # None = Airbnb locale default; e.g. "EUR" requests EUR display
    raw_dirname: str = "raw"              # subdir for snapshots; overridden per currency run
    cache_dir: Path = field(
        default_factory=lambda: PROJECT_ROOT / "data" / "external" / "airbnb_current_sample"
    )

    @property
    def raw_dir(self) -> Path:
        return self.cache_dir / self.raw_dirname

    @property
    def output_path(self) -> Path:
        return self.cache_dir / "airbnb_current_price_sample.parquet"


def load_sampling_config() -> SamplingConfig:
    """Build SamplingConfig from config.yaml, falling back to defaults."""
    yaml_block = (
        load_config().get("external", {}).get("airbnb_current_sample", {}) or {}
    )
    cache_dir = PROJECT_ROOT / yaml_block.get(
        "cache_dir", "data/external/airbnb_current_sample"
    )
    return SamplingConfig(
        guests=int(yaml_block.get("guests", 2)),
        nights=int(yaml_block.get("nights", 2)),
        check_in_days_ahead=int(yaml_block.get("check_in_days_ahead", 28)),
        max_results_per_city=int(yaml_block.get("max_results_per_city", 150)),
        min_results_per_city=int(yaml_block.get("min_results_per_city", 20)),
        pages_per_city=int(yaml_block.get("pages_per_city", 6)),
        cache_dir=cache_dir,
    )


def stay_dates(cfg: SamplingConfig, today: date | None = None) -> tuple[date, date]:
    """Compute the (check_in, check_out) window.

    check_in = today + check_in_days_ahead, rolled FORWARD to the next Monday
    (stays Monday if it already lands on one). A Mon→Wed 2-night stay keeps
    the sample on a weekday basis, closest to the Kaggle "weekday" framing.
    """
    today = today or date.today()
    check_in = today + timedelta(days=cfg.check_in_days_ahead)
    check_in += timedelta(days=(7 - check_in.weekday()) % 7)  # 0 if already Monday
    return check_in, check_in + timedelta(days=cfg.nights)


def load_cities() -> list[dict[str, str]]:
    """Read the 10 project cities from city_reference.csv.

    Returns a list of {"city": "amsterdam", "country": "Netherlands"} dicts —
    the same join spine used by every other external module.
    """
    ref = pd.read_csv(_CITY_REFERENCE)
    cities = [
        {"city": row["city"].lower(), "country": row["country"]}
        for _, row in ref.iterrows()
    ]
    unknown = {c["city"] for c in cities} - KNOWN_CITIES
    if unknown:
        raise ValueError(f"Unexpected cities in city_reference.csv: {unknown}")
    return cities


def search_url(city: str, country: str, check_in: date, check_out: date, guests: int,
               currency: str | None = None) -> str:
    """Public Airbnb search URL — parameters only, no login, no session state.

    When `currency` is given (e.g. "EUR"), it is added as a display-currency
    query parameter. This is a public URL parameter, not a login or session
    action; whether the site honours it is verified by the pilot.
    """
    place = f"{city.title()}--{country}".replace(" ", "-")
    url = (
        f"https://www.airbnb.com/s/{place}/homes"
        f"?checkin={check_in.isoformat()}&checkout={check_out.isoformat()}"
        f"&adults={guests}"
    )
    if currency:
        url += f"&currency={currency}"
    return url
