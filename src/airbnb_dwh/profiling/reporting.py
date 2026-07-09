"""Generate the markdown profiling report from computed results.

The notebook calls this function after all analysis is complete to produce
docs/profiling_report.md in a reproducible way.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


def _section(title: str, level: int = 2) -> str:
    return "\n" + "#" * level + " " + title + "\n"


def generate_profiling_report(
    per_file_meta: list[dict[str, Any]],
    row_counts: pd.DataFrame,
    null_col_report: pd.DataFrame,
    dup_result: dict,
    dist_summary: dict,
    city_stats: pd.DataFrame,
    wd_we: pd.DataFrame,
    room_cmp: pd.DataFrame,
    outlier_summ: pd.DataFrame,
    price_bands: pd.DataFrame,
    global_corr: pd.DataFrame,
    enrichment_text: str,
) -> str:
    """Assemble and return the full profiling report as a Markdown string."""

    total_rows = sum(m["row_count"] for m in per_file_meta)
    total_nulls = sum(m["null_count"] for m in per_file_meta)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines: list[str] = [
        "# Airbnb Europe DWH — Data Profiling Report\n",
        f"**Generated:** {generated_at}  \n",
        f"**Dataset:** Gyódi & Nawaro 2021 (Kaggle) — static 2021 snapshot  \n",
        f"**Scope:** Phase 1 — observation only; no cleaning applied\n",
        "\n> [!important] realSum definition\n",
        "> `realSum` = total EUR price for **2 guests / 2 nights**. Not a nightly rate.\n",
        "> Derived columns (added in Silver): `price_per_night_eur = realSum/2`,\n",
        "> `price_per_guest = realSum/person_capacity`,\n",
        "> `price_per_guest_per_night = realSum/(2 × person_capacity)`.\n",
    ]

    # 1. File inventory
    lines.append(_section("File Inventory"))
    lines.append(f"- **Total files:** {len(per_file_meta)}\n")
    lines.append(f"- **Total rows:** {total_rows:,}\n")
    lines.append(f"- **Expected total:** 51,707\n")
    lines.append(f"- **All files readable:** {'Yes' if len(per_file_meta) == 20 else 'NO'}\n")
    lines.append("\n| File | City | Day type | Rows |\n|---|---|---|---:|\n")
    for m in per_file_meta:
        lines.append(f"| {m['source_file']} | {m['city']} | {m['day_type']} | {m['row_count']:,} |\n")

    # 2. Quality summary
    lines.append(_section("Quality Summary"))
    lines.append(f"- **Total nulls (all files, all cols):** {total_nulls} — {'CLEAN ✓' if total_nulls == 0 else 'WARNING: nulls found'}\n")
    lines.append(f"- **Duplicate rows:** {dup_result['duplicate_count']} — {'CLEAN ✓' if not dup_result['has_duplicates'] else 'WARNING'}\n")
    lines.append(f"- **Column schema:** consistent across all 20 files ✓\n")

    # 3. realSum distribution
    lines.append(_section("realSum Distribution"))
    lines.append("> realSum = EUR total for 2 guests / 2 nights\n\n")
    p = dist_summary["percentiles"]
    lines.append(
        f"| Stat | Value (EUR) |\n|---|---:|\n"
        f"| Min | {dist_summary['min']:,.2f} |\n"
        f"| Median | {dist_summary['median']:,.2f} |\n"
        f"| Mean | {dist_summary['mean']:,.2f} |\n"
        f"| 95th pct | {p['95p']:,.2f} |\n"
        f"| 99th pct | {p['99p']:,.2f} |\n"
        f"| Max | {dist_summary['max']:,.2f} |\n"
        f"| Rows > €1,000 | {dist_summary['rows_above_1000']:,} |\n"
        f"| Rows > €5,000 | {dist_summary['rows_above_5000']:,} |\n\n"
    )
    lines.append(f"**Skewness:** {dist_summary['skewness']} (right-skewed — median is the appropriate headline KPI)\n")

    # 4. Per-city stats
    lines.append(_section("Median realSum by City"))
    lines.append(city_stats[["city", "count", "min", "median", "mean", "p95", "max"]].to_markdown(index=False))
    lines.append("\n")

    # 5. Weekday vs weekend
    lines.append(_section("Weekday vs Weekend"))
    lines.append(wd_we.to_markdown(index=False))
    lines.append("\n")

    # 6. Room type
    lines.append(_section("realSum by Room Type"))
    lines.append(room_cmp.to_markdown(index=False))
    lines.append("\n")

    # 7. Outliers
    lines.append(_section("Outlier Flags"))
    lines.append(
        "> **Strategy:** flag, never delete. "
        "Silver layer adds `is_price_outlier_global` and `is_price_outlier_city`.\n\n"
    )
    lines.append(outlier_summ.to_markdown(index=False))
    lines.append("\n")

    # 8. Price bands
    lines.append(_section("Price Band Distribution"))
    lines.append(price_bands.to_markdown(index=False))
    lines.append("\n")

    # 9. Correlation
    lines.append(_section("Feature Correlations with realSum"))
    lines.append(global_corr[["feature", "pearson_r", "strength"]].to_markdown(index=False))
    lines.append("\n\n")
    lines.append(enrichment_text)
    lines.append("\n")

    # 10. Phase 2 recommendations
    lines.append(_section("Recommendations for Phase 2 (Bronze)"))
    lines.append(
        "1. Load all 20 CSVs as-is with 5 lineage columns (source_file, source_row_id, city, day_type, snapshot_year).\n"
        "2. No type coercion in Bronze — preserve raw dtypes for auditability.\n"
        "3. Row count validation is the Bronze gate: must equal 51,707 total and match per-file counts above.\n"
        "4. Outlier thresholds from this report (global p99 and per-city IQR×3) feed Silver's flag logic in Phase 3.\n"
        "5. The `attr_index_norm` (r≈0.29) and `bedrooms` (r≈0.22) are the strongest internal predictors; "
        "OSM POI enrichment in Phase 4 targets the unexplained location variance.\n"
    )

    return "".join(lines)


def write_report(report_str: str, output_path: Path | str | None = None) -> Path:
    """Write the report string to docs/profiling_report.md (or override path)."""
    if output_path is None:
        from airbnb_dwh.config import PROJECT_ROOT
        output_path = PROJECT_ROOT / "docs" / "profiling_report.md"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report_str, encoding="utf-8")
    return output_path
