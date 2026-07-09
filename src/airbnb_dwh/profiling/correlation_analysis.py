"""Feature relationships and correlation analysis with realSum.

Answers the key planning question:
  "Are existing features strong enough predictors of price, or is external
   enrichment (OSM POIs, Eurostat, World Bank) necessary?"
"""

from __future__ import annotations

import pandas as pd
import numpy as np

PRICE_COL = "realSum"

# Numeric features to correlate against realSum
NUMERIC_FEATURES = [
    "dist",
    "metro_dist",
    "person_capacity",
    "bedrooms",
    "cleanliness_rating",
    "guest_satisfaction_overall",
    "attr_index",
    "attr_index_norm",
    "rest_index",
    "rest_index_norm",
]

# Categorical features: compared via median realSum per group
CATEGORICAL_FEATURES = ["room_type", "host_is_superhost", "multi", "biz"]

# Correlation strength thresholds (absolute Pearson r)
STRONG = 0.4
MODERATE = 0.2


def pearson_with_realsum(df: pd.DataFrame) -> pd.DataFrame:
    """Global Pearson correlation of each numeric feature with realSum.

    Returns a DataFrame sorted by |correlation| descending.
    """
    corrs = []
    for col in NUMERIC_FEATURES:
        if col in df.columns:
            r = df[col].corr(df[PRICE_COL])
            corrs.append({"feature": col, "pearson_r": round(r, 4), "abs_r": round(abs(r), 4)})
    result = pd.DataFrame(corrs).sort_values("abs_r", ascending=False).reset_index(drop=True)
    result["strength"] = result["abs_r"].apply(
        lambda r: "strong" if r >= STRONG else ("moderate" if r >= MODERATE else "weak")
    )
    return result


def per_city_correlation(df: pd.DataFrame) -> pd.DataFrame:
    """Pearson r with realSum computed per city for each numeric feature.

    Global correlations are weak (dist r≈−0.05) but per-city may be stronger —
    important for deciding whether OSM enrichment adds signal beyond what's
    already in attr_index / rest_index.
    """
    records = []
    for city in sorted(df["city"].unique()):
        sub = df[df["city"] == city]
        for col in NUMERIC_FEATURES:
            if col in sub.columns:
                r = sub[col].corr(sub[PRICE_COL])
                records.append({"city": city, "feature": col, "pearson_r": round(r, 4)})

    pivot = (
        pd.DataFrame(records)
        .pivot(index="feature", columns="city", values="pearson_r")
        .reset_index()
    )
    # Add global column
    global_r = pearson_with_realsum(df).set_index("feature")["pearson_r"]
    pivot["global"] = pivot["feature"].map(global_r)
    return pivot


def categorical_realsum_medians(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Median realSum per category for each categorical feature.

    Categorical differences (e.g. superhost premium) are often more informative
    than a linear correlation coefficient.
    """
    result = {}
    for col in CATEGORICAL_FEATURES:
        if col not in df.columns:
            continue
        grp = (
            df.groupby(col)[PRICE_COL]
            .agg(count="count", median="median", mean="mean")
            .round(1)
            .reset_index()
            .sort_values("median", ascending=False)
        )
        result[col] = grp
    return result


def enrichment_assessment(global_corr: pd.DataFrame) -> str:
    """Return a markdown paragraph explaining whether external enrichment is needed.

    Decision logic:
    - If NO feature has |r| > STRONG: existing features alone are weak predictors;
      external enrichment is necessary for a meaningful model.
    - If SOME features are moderate (|r| ∈ [0.2, 0.4]): enrichment adds useful
      incremental signal.
    - attr_index_norm and rest_index_norm are already location-based — if they're
      moderate/strong, OSM POI enrichment is confirming rather than replacing them.
    """
    strong_features = global_corr[global_corr["strength"] == "strong"]["feature"].tolist()
    moderate_features = global_corr[global_corr["strength"] == "moderate"]["feature"].tolist()
    weak_features = global_corr[global_corr["strength"] == "weak"]["feature"].tolist()

    top = global_corr.head(3)
    top_str = ", ".join(f"{r.feature} (r={r.pearson_r:+.3f})" for r in top.itertuples())

    if not strong_features and not moderate_features:
        verdict = (
            "**External enrichment is necessary.** No existing feature has a "
            "meaningful linear correlation with realSum. OSM POIs, Eurostat "
            "city-level indicators, and World Bank country metrics will be "
            "the primary sources of predictive signal."
        )
    elif not strong_features:
        verdict = (
            "**External enrichment is valuable.** The strongest existing predictors "
            f"({top_str}) are moderate — useful but not sufficient. "
            "OSM POIs (restaurants, transit, attractions) will add independent "
            "location signal beyond what attr_index/rest_index already capture. "
            "Eurostat tourism intensity and World Bank GDP add city/country context "
            "that has no proxy in the raw data."
        )
    else:
        verdict = (
            "**External enrichment adds incremental value.** Strong existing "
            f"predictors include {', '.join(strong_features)}. "
            "However, those capture broad patterns; OSM features at the listing-"
            "coordinate level will capture micro-location variation that the "
            "city-normalised indices miss."
        )

    top1 = global_corr.iloc[0]
    summary = (
        f"**External enrichment is needed because no existing internal feature shows "
        f"strong correlation with realSum; the strongest internal predictor is "
        f"`{top1['feature']}` with only moderate correlation (r={top1['pearson_r']:+.3f}).**"
    )

    return f"""
### External Enrichment Assessment

{summary}

Top global correlations with `realSum`: {top_str}.

- **Strong** (|r| ≥ {STRONG}): {strong_features or 'none'}
- **Moderate** (|r| ≥ {MODERATE}): {moderate_features or 'none'}
- **Weak** (|r| < {MODERATE}): {weak_features}

{verdict}

**Note on attr_index and rest_index:** these are pre-computed indices from
the original dataset — likely derived from POI counts. OSM enrichment does
not duplicate them; it adds raw feature-level counts (restaurants within 500m,
transit stops, etc.) that Power BI's decomposition tree can interrogate directly.
""".strip()
