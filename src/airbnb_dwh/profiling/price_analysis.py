"""Price distribution analysis and outlier scanning for realSum.

Important: outlier detection here is OBSERVATIONAL only.
Rows are never deleted. Outlier flags produced here become the
template for Silver's is_price_outlier_global / is_price_outlier_city columns.

realSum definition (enforced throughout):
  realSum = total EUR price for 2 guests staying 2 nights.
  It is NOT a nightly rate and NOT a per-person price.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PRICE_COL = "realSum"

# Configured band edges from config.yaml (mirrored here for profiling use
# without requiring config to be loaded).
DEFAULT_PRICE_BANDS = [0, 100, 200, 350, 600, 1000, float("inf")]
DEFAULT_DIST_BANDS = [0, 1, 2.5, 5, 10, float("inf")]
DEFAULT_METRO_BANDS = [0, 0.25, 0.5, 1, 2, float("inf")]

GLOBAL_OUTLIER_QUANTILE = 0.99    # listings above this are flagged globally
CITY_IQR_MULTIPLIER = 3.0         # per-city upper fence = Q3 + k*IQR


def realsum_distribution(df: pd.DataFrame) -> dict:
    """Full distribution summary for realSum.

    Returns a dict with descriptive stats and key percentiles.
    Prefer MEDIAN over MEAN for headline numbers — max is €18,545.
    """
    s = df[PRICE_COL]
    quantiles = [0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99, 0.999]
    return {
        "count": int(len(s)),
        "min": round(float(s.min()), 2),
        "max": round(float(s.max()), 2),
        "mean": round(float(s.mean()), 2),
        "median": round(float(s.median()), 2),
        "std": round(float(s.std()), 2),
        "skewness": round(float(s.skew()), 3),
        "percentiles": {str(int(q * 100)) + "p": round(float(s.quantile(q)), 2) for q in quantiles},
        "rows_above_1000": int((s > 1000).sum()),
        "rows_above_5000": int((s > 5000).sum()),
    }


def per_city_stats(df: pd.DataFrame) -> pd.DataFrame:
    """realSum statistics grouped by city, sorted by median price descending."""
    def _stats(g: pd.Series) -> pd.Series:
        return pd.Series(
            {
                "count": len(g),
                "min": round(g.min(), 1),
                "median": round(g.median(), 1),
                "mean": round(g.mean(), 1),
                "p95": round(g.quantile(0.95), 1),
                "p99": round(g.quantile(0.99), 1),
                "max": round(g.max(), 1),
                "std": round(g.std(), 1),
            }
        )

    return (
        df.groupby("city")[PRICE_COL]
        .apply(_stats)
        .reset_index()
        .rename(columns={"level_1": "stat"})
        .pivot(index="city", columns="stat", values=PRICE_COL)
        .reset_index()
        .sort_values("median", ascending=False)
        .reset_index(drop=True)
    )


def weekday_weekend_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Compare realSum by day_type (weekday vs weekend), per city."""
    pivot = (
        df.groupby(["city", "day_type"])[PRICE_COL]
        .agg(count="count", median="median", mean="mean")
        .round(1)
        .reset_index()
    )
    wide = pivot.pivot(index="city", columns="day_type")
    wide.columns = [f"{stat}_{dt}" for stat, dt in wide.columns]
    wide = wide.reset_index()
    # Add weekend uplift % based on medians if both columns exist
    if "median_weekday" in wide.columns and "median_weekend" in wide.columns:
        wide["weekend_uplift_pct"] = (
            (wide["median_weekend"] - wide["median_weekday"])
            / wide["median_weekday"]
            * 100
        ).round(1)
    return wide


def room_type_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """realSum statistics by room_type."""
    return (
        df.groupby("room_type")[PRICE_COL]
        .agg(count="count", median="median", mean="mean", p95=lambda x: x.quantile(0.95))
        .round(1)
        .reset_index()
        .sort_values("median", ascending=False)
    )


def outlier_scan(df: pd.DataFrame) -> pd.DataFrame:
    """Add outlier flags to a copy of df. Does NOT delete any rows.

    Two flags are computed:
      - is_price_outlier_global: True if realSum > global 99th percentile.
      - is_price_outlier_city: True if realSum > per-city upper fence
        (Q3 + 3*IQR), which is more sensitive to city-specific price ranges.

    These become the Silver layer's outlier columns (Phase 3).
    """
    result = df.copy()

    # Global flag
    global_fence = df[PRICE_COL].quantile(GLOBAL_OUTLIER_QUANTILE)
    result["is_price_outlier_global"] = df[PRICE_COL] > global_fence

    # Per-city flag
    city_fences = (
        df.groupby("city")[PRICE_COL]
        .apply(lambda g: g.quantile(0.75) + CITY_IQR_MULTIPLIER * (g.quantile(0.75) - g.quantile(0.25)))
        .rename("city_fence")
        .reset_index()
    )
    result = result.merge(city_fences, on="city", how="left")
    result["is_price_outlier_city"] = result[PRICE_COL] > result["city_fence"]
    result.drop(columns=["city_fence"], inplace=True)

    return result


def outlier_summary(df_flagged: pd.DataFrame) -> pd.DataFrame:
    """Summarise outlier flag counts per city.

    Input must be the result of outlier_scan().
    """
    return (
        df_flagged.groupby("city")
        .agg(
            total=("realSum", "count"),
            outlier_global=("is_price_outlier_global", "sum"),
            outlier_city=("is_price_outlier_city", "sum"),
            max_realSum=("realSum", "max"),
        )
        .assign(
            pct_global=lambda d: (d["outlier_global"] / d["total"] * 100).round(1),
            pct_city=lambda d: (d["outlier_city"] / d["total"] * 100).round(1),
        )
        .sort_values("total", ascending=False)
        .reset_index()
    )


def validate_price_bands(df: pd.DataFrame, bands: list[float] | None = None) -> pd.DataFrame:
    """Show how rows fall into the configured price bands.

    The bands match config.yaml silver.bands.price_eur.
    Returns a DataFrame with row counts and percentages per band.
    """
    if bands is None:
        bands = DEFAULT_PRICE_BANDS

    labels = []
    for i in range(len(bands) - 1):
        lo, hi = bands[i], bands[i + 1]
        hi_str = f"{int(hi)}" if hi != float("inf") else "∞"
        labels.append(f"€{int(lo)}–€{hi_str}")

    s = df[PRICE_COL]
    cut = pd.cut(s, bins=bands, labels=labels, right=False)
    counts = cut.value_counts(sort=False)
    pct = (counts / len(df) * 100).round(1)
    return pd.DataFrame(
        {"price_band": labels, "count": counts.values, "pct": pct.values}
    )
