"""Eurostat enrichment — fetch city-level NUTS-2 indicators for 2021.

Data sources:
  - tour_occ_nin2: tourism overnight stays (NUTS-2, annual, total residents)
  - nama_10r_2gdp: regional GDP per inhabitant (NUTS-2, annual, EUR per head)

London / UKI caveat (A-004):
  The UK stopped reporting NUTS data to Eurostat after Brexit. All UK/UKI
  observations for 2019+ return empty results. London's Eurostat columns
  are set to NULL — this is expected and documented. Do NOT fill these
  with World Bank or other values; the columns are Eurostat-only.

Lisbon / NUTS-2024 caveat (A-019):
  Portugal's NUTS-2024 revision discontinued PT17 (Área Metropolitana de
  Lisboa). The GDP dataset (nama_10r_2gdp) serves 2021 only under the new
  code PT1A (Grande Lisboa), while the tourism dataset (tour_occ_nin2)
  still serves the 2021 back-series under PT17. Each dataset therefore
  uses its own geo code per city: tourism uses nuts_region_code, GDP uses
  eurostat_gdp_geo_code (both from city_reference.csv).

Caching:
  Each dataset is cached as data/external/eurostat/{dataset_code}.pkl.
  Re-runs skip the network call for codes already in the cache; codes not
  yet cached (e.g. PT1A after the NUTS-2024 fix) are fetched and appended,
  so existing cached values are never re-queried or overwritten.
"""

from __future__ import annotations

import pickle
import time
from pathlib import Path

import pandas as pd
import requests
import truststore

from airbnb_dwh.logging_setup import get_logger

truststore.inject_into_ssl()

log = get_logger(__name__)

# Eurostat REST API — JSON format
_EUROSTAT_BASE = (
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
)

# Datasets and their fixed dimension filters (city / NUTS code filtered separately)
_DATASETS: dict[str, dict[str, str]] = {
    "tour_occ_nin2": {
        "freq":     "A",         # annual
        "nace_r2":  "I551-I553", # all accommodation establishments (hotels + other)
        "c_resid":  "TOTAL",     # all residents
        "unit":     "NR",        # number of nights
    },
    "nama_10r_2gdp": {
        "freq": "A",
        "unit": "EUR_HAB",       # EUR per inhabitant
    },
}

_OUTPUT_COLS: dict[str, str] = {
    "tour_occ_nin2":  "eurostat_tourism_nights_2021",
    "nama_10r_2gdp":  "eurostat_gdp_per_capita_2021",
}

_YEAR = "2021"
_INTER_REQUEST_SLEEP = 1.0   # seconds between REST calls


def fetch_eurostat(
    nuts_lookup: dict[str, str],
    cache_dir: Path,
    gdp_geo_lookup: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Fetch Eurostat indicators and return a city-level lookup DataFrame.

    Parameters
    ----------
    nuts_lookup : dict[str, str]
        Maps city name → NUTS-2 code, e.g. {"amsterdam": "NL32", "london": "UKI"}.
        Used by the tourism dataset (tour_occ_nin2).
    cache_dir : Path
        Directory for pickle caches (data/external/eurostat/).
    gdp_geo_lookup : dict[str, str] | None
        Per-city geo codes for the GDP dataset (nama_10r_2gdp). Needed because
        NUTS-2024 moved Lisbon's GDP from PT17 to PT1A (A-019) while the
        tourism back-series stayed on PT17. Defaults to nuts_lookup.

    Returns
    -------
    pd.DataFrame
        Index: city name. Columns: eurostat_tourism_nights_2021,
        eurostat_gdp_per_capita_2021. London values will be NaN.
    """
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    geo_lookups: dict[str, dict[str, str]] = {
        "tour_occ_nin2": nuts_lookup,
        "nama_10r_2gdp": gdp_geo_lookup or nuts_lookup,
    }

    rows: dict[str, dict[str, float | None]] = {
        city: {} for city in nuts_lookup
    }

    for dataset, fixed_filters in _DATASETS.items():
        col = _OUTPUT_COLS[dataset]
        dataset_cache = cache_dir / f"{dataset}.pkl"
        dataset_geo = geo_lookups[dataset]

        # Build a per-NUTS lookup for this dataset from cache or API
        nuts_values = _load_or_fetch_dataset(
            dataset, fixed_filters, list(dataset_geo.values()), dataset_cache
        )

        for city, nuts in dataset_geo.items():
            val = nuts_values.get(nuts)
            rows[city][col] = val
            if val is None:
                if nuts == "UKI":
                    log.info(
                        "London/%s: NULL (expected — Eurostat post-Brexit coverage gap)", dataset
                    )
                else:
                    log.warning("%s/%s/%s: no value returned (NULL)", city, nuts, dataset)

        time.sleep(_INTER_REQUEST_SLEEP)

    result = pd.DataFrame.from_dict(rows, orient="index")
    result.index.name = "city"
    for col in _OUTPUT_COLS.values():
        if col not in result.columns:
            result[col] = None
        result[col] = result[col].astype("float32")

    log.info(
        "Eurostat: %d/%d cities have tourism_nights data, %d/%d have GDP data",
        result["eurostat_tourism_nights_2021"].notna().sum(), len(result),
        result["eurostat_gdp_per_capita_2021"].notna().sum(), len(result),
    )
    return result


# ---------------------------------------------------------------------- #
# Internal helpers                                                        #
# ---------------------------------------------------------------------- #

def _load_or_fetch_dataset(
    dataset: str,
    fixed_filters: dict[str, str],
    nuts_codes: list[str],
    cache_path: Path,
) -> dict[str, float | None]:
    """Return {nuts_code: float | None} from cache or REST API.

    Codes already in the cache are never re-queried. Codes not yet cached
    (e.g. PT1A introduced by the NUTS-2024 fix, A-019) are fetched and
    appended, leaving existing cached values untouched.
    """
    cached: dict[str, float | None] = {}
    if cache_path.exists() and cache_path.stat().st_size > 50:
        with open(cache_path, "rb") as f:
            cached = pickle.load(f)
        log.info("Eurostat cache hit: %s (%d codes)", cache_path.name, len(cached))

    missing = [nuts for nuts in nuts_codes if nuts not in cached]
    if not missing:
        return cached

    for nuts in missing:
        val = _fetch_single(dataset, fixed_filters, nuts)
        cached[nuts] = val
        time.sleep(_INTER_REQUEST_SLEEP)

    with open(cache_path, "wb") as f:
        pickle.dump(cached, f)
    log.info("Eurostat cached: %s (%d codes, %d newly fetched)",
             cache_path.name, len(cached), len(missing))
    return cached


def _fetch_single(
    dataset: str,
    fixed_filters: dict[str, str],
    nuts_code: str,
    retries: int = 3,
) -> float | None:
    """Fetch a single NUTS code value from the Eurostat REST API."""
    params = {**fixed_filters, "geo": nuts_code, "time": _YEAR, "format": "JSON", "lang": "EN"}
    url = f"{_EUROSTAT_BASE}/{dataset.upper()}"

    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, timeout=30)
            if resp.status_code == 400:
                # Dataset/filter combination not found — expected for UKI
                log.info(
                    "Eurostat %s/%s: 400 (no data for this combination)", dataset, nuts_code
                )
                return None
            resp.raise_for_status()
            return _parse_eurostat_json(resp.json(), dataset, nuts_code)
        except requests.HTTPError as exc:
            log.warning("Eurostat HTTP error (%s/%s): %s", dataset, nuts_code, exc)
            return None
        except Exception as exc:
            wait = 10 * (attempt + 1)
            log.warning(
                "Eurostat attempt %d/%d (%s/%s) failed: %s — retrying in %ds",
                attempt + 1, retries, dataset, nuts_code, exc, wait,
            )
            if attempt < retries - 1:
                time.sleep(wait)

    log.error("Eurostat: all retries exhausted for %s/%s", dataset, nuts_code)
    return None


def _parse_eurostat_json(data: dict, dataset: str, nuts_code: str) -> float | None:
    """Extract the numeric value from a Eurostat JSON response.

    The Eurostat API returns:
      {"value": {"0": 1234.5, ...}, "dimension": {...}, "id": [...], ...}
    A single geo+time query should return exactly one value at position "0".
    """
    values: dict = data.get("value", {})
    if not values:
        return None

    # Single-value response — take it directly
    raw = next(iter(values.values()))
    try:
        return float(raw)
    except (TypeError, ValueError):
        log.warning("Eurostat %s/%s: unparseable value %r", dataset, nuts_code, raw)
        return None
