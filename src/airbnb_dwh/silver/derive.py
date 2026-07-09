"""Silver layer — add derived columns to the cleaned DataFrame.

Derived columns added (8 total, bringing Silver to 33 columns):
  - price_per_night_eur      = real_sum / 2
  - price_per_guest          = real_sum / person_capacity
  - price_per_guest_per_night = real_sum / (2 * person_capacity)
  - is_price_outlier_global  = real_sum > global 99th percentile
  - is_price_outlier_city    = real_sum > per-city (Q3 + k*IQR)
  - price_band               = ordered categorical from config price_eur edges
  - dist_band                = ordered categorical from config dist_km edges
  - metro_band               = ordered categorical from config metro_km edges

NO rows are removed. real_sum values are NEVER modified.
All thresholds and band edges come from config.yaml — none are hardcoded here.
"""

from __future__ import annotations

import pandas as pd
from airbnb_dwh.config import load_config
from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)


def derive_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add all 8 derived columns to a cleaned Silver DataFrame.

    Reads band edges and outlier thresholds from config.yaml at call time.

    Parameters
    ----------
    df : pd.DataFrame
        Cleaned Silver DataFrame (25 columns from clean_bronze()).

    Returns
    -------
    pd.DataFrame
        Silver DataFrame with 33 columns (25 + 8 derived). real_sum unchanged.
    """
    cfg = load_config()
    silver_cfg = cfg["silver"]

    log.info("derive_features: input %d rows, %d cols", *df.shape)
    result = df.copy()

    result = _add_price_columns(result)
    result = _add_outlier_flags(result, silver_cfg["outliers"])
    result = _add_bands(result, silver_cfg["bands"])

    log.info("derive_features: output %d rows, %d cols", *result.shape)
    return result


# ---------------------------------------------------------------------- #
# Price columns                                                           #
# ---------------------------------------------------------------------- #

def _add_price_columns(df: pd.DataFrame) -> pd.DataFrame:
    # person_capacity is Int64 (nullable); cast to float for division
    cap = df["person_capacity"].astype(float)
    df["price_per_night_eur"] = df["real_sum"] / 2.0
    df["price_per_guest"] = df["real_sum"] / cap
    df["price_per_guest_per_night"] = df["real_sum"] / (2.0 * cap)
    return df


# ---------------------------------------------------------------------- #
# Outlier flags                                                           #
# ---------------------------------------------------------------------- #

def _add_outlier_flags(df: pd.DataFrame, outlier_cfg: dict) -> pd.DataFrame:
    global_q = outlier_cfg["global_quantile"]
    k = outlier_cfg["city_iqr_multiplier"]

    # Global flag: above the configured quantile across all cities
    global_fence = df["real_sum"].quantile(global_q)
    df["is_price_outlier_global"] = df["real_sum"] > global_fence
    log.info(
        "Outlier global fence (p%.0f): €%.2f — %d rows flagged",
        global_q * 100, global_fence, df["is_price_outlier_global"].sum(),
    )

    # Per-city flag: above Q3 + k*IQR for that city
    city_fences = (
        df.groupby("city")["real_sum"]
        .apply(lambda g: g.quantile(0.75) + k * (g.quantile(0.75) - g.quantile(0.25)))
        .rename("_city_fence")
        .reset_index()
    )
    df = df.merge(city_fences, on="city", how="left")
    df["is_price_outlier_city"] = df["real_sum"] > df["_city_fence"]
    df = df.drop(columns=["_city_fence"])
    log.info(
        "Outlier city flags (Q3 + %.1f*IQR): %d rows flagged",
        k, df["is_price_outlier_city"].sum(),
    )

    return df


# ---------------------------------------------------------------------- #
# Band columns                                                            #
# ---------------------------------------------------------------------- #

def _add_bands(df: pd.DataFrame, bands_cfg: dict) -> pd.DataFrame:
    df["price_band"] = _cut_band(
        df["real_sum"],
        edges=bands_cfg["price_eur"],
        unit_suffix="",
        currency_prefix="€",
    )
    df["dist_band"] = _cut_band(
        df["dist_km"],
        edges=bands_cfg["dist_km"],
        unit_suffix="km",
        currency_prefix="",
    )
    df["metro_band"] = _cut_band(
        df["metro_dist_km"],
        edges=bands_cfg["metro_km"],
        unit_suffix="km",
        currency_prefix="",
    )
    return df


def _cut_band(
    series: pd.Series,
    edges: list[float],
    unit_suffix: str,
    currency_prefix: str,
) -> pd.Categorical:
    """Apply pd.cut using config edges and return an ordered Categorical.

    The last edge in config is a sentinel (999 or 999999); it is replaced with
    float('inf') so all values — however large — are captured in the final bin.
    Labels are generated from the edges: e.g. [0,1,2.5,999] → ['<1km','1–2.5km','2.5+km'].
    """
    raw_edges = list(edges)
    # Replace the sentinel upper bound with infinity
    raw_edges[-1] = float("inf")

    labels = _make_labels(raw_edges, unit_suffix, currency_prefix)

    cut = pd.cut(
        series,
        bins=raw_edges,
        labels=labels,
        right=False,
        include_lowest=True,
    )
    return pd.Categorical(cut, categories=labels, ordered=True)


def _make_labels(
    edges: list[float],
    unit_suffix: str,
    currency_prefix: str,
) -> list[str]:
    """Generate human-readable band labels from a list of bin edges.

    Examples
    --------
    edges=[0,1,2.5,inf], unit_suffix="km", currency_prefix=""
      → ["<1km", "1–2.5km", "2.5+km"]

    edges=[0,100,200,inf], unit_suffix="", currency_prefix="€"
      → ["<€100", "€100–200", "€200+"]
    """
    labels = []
    n = len(edges) - 1
    for i in range(n):
        lo, hi = edges[i], edges[i + 1]

        def _fmt(v: float) -> str:
            if v == int(v):
                return f"{currency_prefix}{int(v)}{unit_suffix}"
            return f"{currency_prefix}{v:g}{unit_suffix}"

        if i == 0:
            labels.append(f"<{_fmt(hi)}")
        elif i == n - 1:
            labels.append(f"{_fmt(lo)}+")
        else:
            lo_s = _fmt(lo)
            hi_s = f"{currency_prefix}{hi:g}{unit_suffix}" if hi != int(hi) else f"{currency_prefix}{int(hi)}{unit_suffix}"
            labels.append(f"{lo_s}–{hi_s}")
    return labels
