"""World Bank enrichment — fetch country-level economic indicators for 2021.

Indicators:
  - NY.GDP.PCAP.CD: GDP per capita (current USD)
  - ST.INT.ARVL:    international tourism arrivals
  - FP.CPI.TOTL:    consumer price index (CPI, 2010=100)

Merge level: COUNTRY-LEVEL. Match confidence: MEDIUM.
  All cities in the same country share the same value (e.g. all Spanish
  cities get the same ESP GDP). This is documented and intentional —
  World Bank provides country context, not city precision.

London / UK (GBR):
  GB → GBR. World Bank covers UK through 2021. These values serve as
  the primary economic indicators for London, supplementing the missing
  Eurostat NUTS-2 data (A-004). World Bank columns are kept separate
  from Eurostat columns — the two are never mixed in the same column.

Caching:
  Each indicator cached as data/external/worldbank/{indicator_safe}.pkl
  (dots in the indicator code replaced with underscores).
  Re-runs skip the network call if the cache exists and is non-empty.
"""

from __future__ import annotations

import pickle
import re
import time
from pathlib import Path

import pandas as pd

from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)

# ISO alpha-2 (from city_reference.csv) → ISO alpha-3 (required by wbgapi)
_ISO2_TO_ISO3: dict[str, str] = {
    "NL": "NLD",   # Netherlands
    "GR": "GRC",   # Greece
    "ES": "ESP",   # Spain
    "DE": "DEU",   # Germany
    "HU": "HUN",   # Hungary
    "PT": "PRT",   # Portugal
    "GB": "GBR",   # United Kingdom — primary fallback for London
    "FR": "FRA",   # France
    "IT": "ITA",   # Italy
    "AT": "AUT",   # Austria
}

_INDICATORS: dict[str, str] = {
    "NY.GDP.PCAP.CD": "wb_gdp_per_capita_usd_2021",
    "ST.INT.ARVL":    "wb_tourism_arrivals_2019",  # 2021 data not reported; 2019 is pre-pandemic baseline
    "FP.CPI.TOTL":    "wb_cpi_2021",
}

_YEAR = 2021
_ARRIVALS_YEAR = 2019  # ST.INT.ARVL has no 2021 data; use 2019 pre-pandemic baseline


def fetch_worldbank(
    country_lookup: dict[str, str],
    cache_dir: Path,
) -> pd.DataFrame:
    """Fetch World Bank indicators and return a city-level lookup DataFrame.

    Parameters
    ----------
    country_lookup : dict[str, str]
        Maps city name → ISO alpha-2 country code, e.g. {"amsterdam": "NL"}.
    cache_dir : Path
        Directory for pickle caches (data/external/worldbank/).

    Returns
    -------
    pd.DataFrame
        Index: city name. Columns: wb_gdp_per_capita_usd_2021,
        wb_tourism_arrivals_2021, wb_cpi_2021.
    """
    import wbgapi as wb  # imported here so the module loads without wbgapi if unused

    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Unique ISO-3 codes
    iso3_set = {_ISO2_TO_ISO3[cc] for cc in set(country_lookup.values()) if cc in _ISO2_TO_ISO3}
    unknown = {cc for cc in set(country_lookup.values()) if cc not in _ISO2_TO_ISO3}
    if unknown:
        log.warning("Unknown ISO-2 codes (will be NULL in output): %s", unknown)

    iso3_to_vals: dict[str, dict[str, float | None]] = {iso3: {} for iso3 in iso3_set}

    for indicator, col in _INDICATORS.items():
        cache_key = re.sub(r"\.", "_", indicator)
        cache_path = cache_dir / f"{cache_key}.pkl"
        year = _ARRIVALS_YEAR if indicator == "ST.INT.ARVL" else _YEAR

        wb_values = _load_or_fetch_indicator(wb, indicator, list(iso3_set), cache_path, year=year)

        for iso3 in iso3_set:
            iso3_to_vals[iso3][col] = wb_values.get(iso3)

        time.sleep(0.5)

    # Map city → iso3 → value row
    rows: dict[str, dict[str, float | None]] = {}
    for city, iso2 in country_lookup.items():
        iso3 = _ISO2_TO_ISO3.get(iso2)
        if iso3 and iso3 in iso3_to_vals:
            rows[city] = dict(iso3_to_vals[iso3])
        else:
            rows[city] = {col: None for col in _INDICATORS.values()}

    result = pd.DataFrame.from_dict(rows, orient="index")
    result.index.name = "city"
    for col in _INDICATORS.values():
        if col not in result.columns:
            result[col] = None
        result[col] = result[col].astype("float32")

    # Log World Bank coverage for London (GBR)
    london_row = result.loc["london"] if "london" in result.index else None
    if london_row is not None:
        gbr_gdp = london_row.get("wb_gdp_per_capita_usd_2021")
        log.info(
            "World Bank GBR fallback for London: GDP=%.0f USD, "
            "coverage: %d/%d indicators non-null",
            gbr_gdp if gbr_gdp is not None else 0,
            london_row.notna().sum(), len(_INDICATORS),
        )

    return result


# ---------------------------------------------------------------------- #
# Internal helpers                                                        #
# ---------------------------------------------------------------------- #

def _load_or_fetch_indicator(
    wb,
    indicator: str,
    iso3_codes: list[str],
    cache_path: Path,
    year: int = _YEAR,
    retries: int = 3,
) -> dict[str, float | None]:
    if cache_path.exists() and cache_path.stat().st_size > 50:
        with open(cache_path, "rb") as f:
            cached = pickle.load(f)
        log.info("World Bank cache hit: %s (%d countries)", cache_path.name, len(cached))
        return cached

    result: dict[str, float | None] = {}

    for attempt in range(retries):
        try:
            df = wb.data.DataFrame(indicator, economy=iso3_codes, time=year)
            # wbgapi returns DataFrame indexed by economy, columns by year
            # Column may be the year int or string
            if df.empty:
                log.warning("World Bank %s: empty DataFrame returned", indicator)
                result = {iso3: None for iso3 in iso3_codes}
                break

            # Normalise column to find the year value
            yr_col = None
            for c in df.columns:
                if str(c) == str(year) or c == year:
                    yr_col = c
                    break
            if yr_col is None and len(df.columns) == 1:
                yr_col = df.columns[0]

            if yr_col is None:
                log.warning("World Bank %s: cannot locate year %s in columns %s",
                            indicator, year, list(df.columns))
                result = {iso3: None for iso3 in iso3_codes}
                break

            for iso3 in iso3_codes:
                if iso3 in df.index:
                    raw = df.loc[iso3, yr_col]
                    result[iso3] = float(raw) if pd.notna(raw) else None
                else:
                    result[iso3] = None
            break

        except Exception as exc:
            wait = 10 * (attempt + 1)
            log.warning(
                "World Bank attempt %d/%d (%s) failed: %s — retrying in %ds",
                attempt + 1, retries, indicator, exc, wait,
            )
            if attempt < retries - 1:
                time.sleep(wait)
            else:
                log.error("World Bank: all retries exhausted for %s", indicator)
                result = {iso3: None for iso3 in iso3_codes}

    with open(cache_path, "wb") as f:
        pickle.dump(result, f)
    log.info("World Bank cached: %s (%d countries)", cache_path.name, len(result))
    return result
