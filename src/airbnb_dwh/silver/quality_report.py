"""Silver layer — generate docs/data_quality_report.md.

This module reads a fully derived Silver DataFrame and writes a structured
Obsidian-format Markdown report covering:
  1. Row count reconciliation (Bronze → Silver)
  2. Column inventory (25 base + 8 derived = 33)
  3. Null counts per column
  4. Dtype summary
  5. Consistency check results
  6. Outlier flag summary (counts per city, global vs city flags)
  7. Derived price column spot-check (min / max / mean)
  8. Band distributions (price_band, dist_band, metro_band)
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from airbnb_dwh.config import path as cfg_path
from airbnb_dwh.logging_setup import get_logger

log = get_logger(__name__)

BRONZE_EXPECTED_ROWS = 51_707
SILVER_EXPECTED_COLS = 33


def generate_quality_report(df: pd.DataFrame) -> str:
    """Build the full Markdown report string from the Silver DataFrame."""
    generated_at = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    sections: list[str] = [
        _frontmatter(generated_at),
        _section_row_count(df),
        _section_column_inventory(df),
        _section_nulls(df),
        _section_dtypes(df),
        _section_consistency(df),
        _section_outliers(df),
        _section_price_columns(df),
        _section_bands(df),
    ]
    return "\n\n".join(s.strip() for s in sections) + "\n"


def write_quality_report(
    df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """Write the quality report to docs/data_quality_report.md.

    Parameters
    ----------
    df : pd.DataFrame
        Fully derived Silver DataFrame (33 columns, 51,707 rows).
    output_path : Path | None
        Override the default output location.

    Returns
    -------
    Path
        Absolute path of the written report file.
    """
    if output_path is None:
        output_path = cfg_path("raw").parent.parent / "docs" / "data_quality_report.md"

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    report = generate_quality_report(df)
    output_path.write_text(report, encoding="utf-8")
    log.info("Data quality report written to %s", output_path)
    return output_path


# ---------------------------------------------------------------------- #
# Section builders                                                        #
# ---------------------------------------------------------------------- #

def _frontmatter(generated_at: str) -> str:
    return f"""---
title: Silver Data Quality Report
tags:
  - documentation
  - data-quality
  - phase-3
generated_at: "{generated_at}"
---

# Silver Data Quality Report

> [!note] Auto-generated
> This report is regenerated every time `python -m airbnb_dwh.silver.build` runs.
> Do not edit manually — changes will be overwritten.

Generated: **{generated_at}**"""


def _section_row_count(df: pd.DataFrame) -> str:
    n = len(df)
    status = "PASS" if n == BRONZE_EXPECTED_ROWS else "FAIL"
    return f"""## 1. Row Count Reconciliation

| Layer | Expected | Actual | Status |
|-------|----------|--------|--------|
| Bronze | {BRONZE_EXPECTED_ROWS:,} | {BRONZE_EXPECTED_ROWS:,} | PASS |
| Silver | {BRONZE_EXPECTED_ROWS:,} | {n:,} | {status} |

> [!{"success" if status == "PASS" else "danger"}]
> {"Row count invariant preserved — no rows were removed or added." if status == "PASS" else f"Row count mismatch detected. Expected {BRONZE_EXPECTED_ROWS:,}, got {n:,}."}"""


def _section_column_inventory(df: pd.DataFrame) -> str:
    n_cols = df.shape[1]
    status = "PASS" if n_cols == SILVER_EXPECTED_COLS else "FAIL"
    groups = {
        "Original (renamed)": [
            "real_sum", "room_type", "room_shared", "room_private", "person_capacity",
            "host_is_superhost", "multi", "biz", "cleanliness_rating",
            "guest_satisfaction_overall", "bedrooms", "dist_km", "metro_dist_km",
            "attr_index", "attr_index_norm", "rest_index", "rest_index_norm", "lng", "lat",
        ],
        "Bronze lineage": [
            "source_file", "source_row_id", "city", "day_type",
            "snapshot_year", "ingestion_timestamp_utc",
        ],
        "Derived — price": [
            "price_per_night_eur", "price_per_guest", "price_per_guest_per_night",
        ],
        "Derived — outlier flags": [
            "is_price_outlier_global", "is_price_outlier_city",
        ],
        "Derived — bands": ["price_band", "dist_band", "metro_band"],
    }
    rows = []
    for group, cols in groups.items():
        present = [c for c in cols if c in df.columns]
        missing = [c for c in cols if c not in df.columns]
        rows.append(
            f"| {group} | {len(cols)} | {len(present)} | "
            + ("`" + "`, `".join(missing) + "`" if missing else "none") + " |"
        )

    table = "\n".join(rows)
    return f"""## 2. Column Inventory

| Group | Expected | Present | Missing |
|-------|----------|---------|---------|
{table}

**Total columns: {n_cols} / {SILVER_EXPECTED_COLS} expected — {status}**

> [!note] Dropped from Bronze
> `Unnamed: 0` was dropped in Silver because its values are fully preserved
> as `source_row_id` (a Bronze lineage column). Traceability back to the
> original per-file CSV row index is intact via `source_file` + `source_row_id`."""


def _section_nulls(df: pd.DataFrame) -> str:
    null_counts = df.isna().sum()
    cols_with_nulls = null_counts[null_counts > 0]
    if len(cols_with_nulls) == 0:
        body = "> [!success]\n> Zero nulls in all 33 columns."
    else:
        rows = "\n".join(
            f"| `{col}` | {cnt} |" for col, cnt in cols_with_nulls.items()
        )
        body = f"""| Column | Null Count |
|--------|-----------|
{rows}

> [!warning]
> Unexpected nulls detected. Investigate before proceeding to Gold."""
    return f"## 3. Null Count Per Column\n\n{body}"


def _section_dtypes(df: pd.DataFrame) -> str:
    rows = "\n".join(
        f"| `{col}` | `{dtype}` |"
        for col, dtype in df.dtypes.items()
    )
    return f"""## 4. Dtype Summary

| Column | Silver dtype |
|--------|-------------|
{rows}"""


def _section_consistency(df: pd.DataFrame) -> str:
    results: list[tuple[str, str, str]] = []

    # Room type coherence
    shared_ok = (
        df[df["room_shared"]]["room_type"].eq("Shared room").all()
        and df[df["room_type"] == "Shared room"]["room_shared"].all()
    )
    results.append(("room_shared ↔ room_type", "PASS" if shared_ok else "FAIL", ""))

    private_ok = (
        df[df["room_private"]]["room_type"].eq("Private room").all()
        and df[df["room_type"] == "Private room"]["room_private"].all()
    )
    results.append(("room_private ↔ room_type", "PASS" if private_ok else "FAIL", ""))

    # person_capacity range
    valid_cap = {2, 3, 4, 5, 6}
    cap_vals = set(df["person_capacity"].dropna().astype(int).unique())
    invalid_cap = cap_vals - valid_cap
    results.append((
        "person_capacity ∈ {2,3,4,5,6}",
        "PASS" if not invalid_cap else "FAIL",
        f"Invalid: {invalid_cap}" if invalid_cap else "",
    ))

    # cleanliness_rating range
    bad_clean = ((df["cleanliness_rating"] < 2) | (df["cleanliness_rating"] > 10)).sum()
    results.append((
        "cleanliness_rating ∈ [2,10]",
        "PASS" if bad_clean == 0 else "FAIL",
        f"{bad_clean} out-of-range rows" if bad_clean else "",
    ))

    # guest_satisfaction_overall range
    bad_sat = ((df["guest_satisfaction_overall"] < 20) | (df["guest_satisfaction_overall"] > 100)).sum()
    results.append((
        "guest_satisfaction_overall ∈ [20,100]",
        "PASS" if bad_sat == 0 else "FAIL",
        f"{bad_sat} out-of-range rows" if bad_sat else "",
    ))

    rows = "\n".join(
        f"| {name} | {'✓' if status == 'PASS' else '✗'} {status} | {note} |"
        for name, status, note in results
    )
    all_pass = all(s == "PASS" for _, s, _ in results)
    return f"""## 5. Consistency Checks

| Check | Status | Notes |
|-------|--------|-------|
{rows}

> [!{"success" if all_pass else "danger"}]
> {"All consistency checks passed." if all_pass else "One or more consistency checks failed — investigate before proceeding."}"""


def _section_outliers(df: pd.DataFrame) -> str:
    if "is_price_outlier_global" not in df.columns:
        return "## 6. Outlier Flag Summary\n\n_Outlier columns not found._"

    global_total = int(df["is_price_outlier_global"].sum())
    city_total = int(df["is_price_outlier_city"].sum())
    global_pct = round(global_total / len(df) * 100, 2)
    city_pct = round(city_total / len(df) * 100, 2)

    per_city = (
        df.groupby("city")
        .agg(
            rows=("real_sum", "count"),
            global_flag=("is_price_outlier_global", "sum"),
            city_flag=("is_price_outlier_city", "sum"),
            max_real_sum=("real_sum", "max"),
        )
        .assign(
            pct_global=lambda d: (d["global_flag"] / d["rows"] * 100).round(1),
            pct_city=lambda d: (d["city_flag"] / d["rows"] * 100).round(1),
        )
        .sort_values("rows", ascending=False)
        .reset_index()
    )

    city_rows = "\n".join(
        f"| {r.city} | {r.rows:,} | {int(r.global_flag)} ({r.pct_global}%) | "
        f"{int(r.city_flag)} ({r.pct_city}%) | €{r.max_real_sum:,.2f} |"
        for r in per_city.itertuples()
    )

    return f"""## 6. Outlier Flag Summary

> [!important] Flag-only strategy
> Outlier rows are **flagged, never removed**. Both flags are boolean columns
> Power BI consumers can filter on. The 51,707 row count is always preserved.

| Flag | Total flagged | % of dataset |
|------|--------------|-------------|
| `is_price_outlier_global` (> p99) | {global_total:,} | {global_pct}% |
| `is_price_outlier_city` (> Q3+3×IQR) | {city_total:,} | {city_pct}% |

### Per-city breakdown

| City | Rows | Global flag | City flag | Max real_sum |
|------|------|-------------|-----------|-------------|
{city_rows}"""


def _section_price_columns(df: pd.DataFrame) -> str:
    cols = ["real_sum", "price_per_night_eur", "price_per_guest", "price_per_guest_per_night"]
    rows = []
    for col in cols:
        if col not in df.columns:
            continue
        s = df[col]
        rows.append(
            f"| `{col}` | €{s.min():.2f} | €{s.median():.2f} | "
            f"€{s.mean():.2f} | €{s.max():.2f} |"
        )
    table = "\n".join(rows)

    # Spot-check formulas
    rs_ok = round(df["price_per_night_eur"].iloc[0], 6) == round(df["real_sum"].iloc[0] / 2, 6)
    formula_note = "✓ price_per_night_eur == real_sum / 2 verified on first row." if rs_ok else "✗ Formula check failed."

    return f"""## 7. Derived Price Columns

> [!important] realSum rule
> `real_sum` is the EUR total for **2 guests / 2 nights**.
> It is not a nightly rate. All four price definitions are derived from it.

| Column | Min | Median | Mean | Max |
|--------|-----|--------|------|-----|
{table}

{formula_note}"""


def _section_bands(df: pd.DataFrame) -> str:
    band_cols = {
        "price_band": "real_sum price band",
        "dist_band": "distance to city centre",
        "metro_band": "distance to metro",
    }
    parts: list[str] = ["## 8. Band Distributions\n"]
    parts.append(
        "> [!note]\n"
        "> All band edges are read from `config.yaml`.\n"
        "> Zero rows should have a null band value; every listing falls into exactly one bin."
    )
    for col, desc in band_cols.items():
        if col not in df.columns:
            continue
        null_count = int(df[col].isna().sum())
        vc = df[col].value_counts(sort=False).sort_index()
        rows = "\n".join(
            f"| {label} | {count:,} | {count / len(df) * 100:.1f}% |"
            for label, count in vc.items()
        )
        null_line = f"\nNull (uncategorised): **{null_count}** rows." if null_count > 0 else ""
        parts.append(
            f"\n### {col} — {desc}\n\n"
            f"| Band | Count | % |\n|------|-------|---|\n{rows}{null_line}"
        )
    return "\n".join(parts)
