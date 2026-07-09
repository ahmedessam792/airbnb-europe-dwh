"""Build 01_data_profiling.ipynb programmatically.

Run from repo root: python notebooks/_build_notebook.py
"""
import json
from pathlib import Path


def md(*lines):
    return {"cell_type": "markdown", "metadata": {}, "source": list(lines)}


def code(*lines):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": list(lines)}


cells = []

# ── Header ───────────────────────────────────────────────────────────────────
cells.append(md(
    "# Airbnb Prices in European Cities — Data Profiling\n",
    "**Phase 1 | Status: observation only — no cleaning applied**\n",
    "\n",
    "> **realSum definition**: `realSum` = total EUR price for **2 guests / 2 nights**.\n",
    "> It is NOT a nightly rate.\n",
    "> Silver derived columns: `price_per_night_eur = realSum/2`,\n",
    "> `price_per_guest = realSum/person_capacity`,\n",
    "> `price_per_guest_per_night = realSum/(2 x person_capacity)`.\n",
    "\n",
    "## Contents\n",
    "1. Imports & setup\n",
    "2. Load raw CSVs + row counts\n",
    "3. Column consistency\n",
    "4. Data types\n",
    "5. City & day_type derivation\n",
    "6. Null counts\n",
    "7. Duplicate scan\n",
    "8. realSum distribution\n",
    "9. Per-city price distribution\n",
    "10. Weekday vs weekend\n",
    "11. Room type comparison\n",
    "12. Outlier scan\n",
    "13. Price band validation\n",
    "14. Feature relationships & correlation\n",
    "15. Enrichment assessment\n",
    "16. Generate profiling report\n",
    "17. Conclusions & Phase 2 recommendations\n",
))

# ── 1. Imports ────────────────────────────────────────────────────────────────
cells.append(md("## 1. Imports & Setup"))
cells.append(code(
    "import sys, warnings\n",
    "sys.path.insert(0, '../src')  # add src so airbnb_dwh package is found\n",
    "warnings.filterwarnings('ignore')\n",
    "\n",
    "import pandas as pd\n",
    "import matplotlib.pyplot as plt\n",
    "import seaborn as sns\n",
    "\n",
    "# --- project modules ---\n",
    "from airbnb_dwh.profiling.load_raw import load_all, EXPECTED_COLUMNS\n",
    "from airbnb_dwh.profiling.schema_checks import (\n",
    "    check_column_consistency, dtype_summary, validate_city_daytype\n",
    ")\n",
    "from airbnb_dwh.profiling.quality_checks import (\n",
    "    row_count_report, null_report, null_report_per_file, duplicate_scan\n",
    ")\n",
    "from airbnb_dwh.profiling.price_analysis import (\n",
    "    realsum_distribution, per_city_stats, weekday_weekend_comparison,\n",
    "    room_type_comparison, outlier_scan, outlier_summary, validate_price_bands\n",
    ")\n",
    "from airbnb_dwh.profiling.correlation_analysis import (\n",
    "    pearson_with_realsum, per_city_correlation,\n",
    "    categorical_realsum_medians, enrichment_assessment\n",
    ")\n",
    "from airbnb_dwh.profiling.reporting import generate_profiling_report, write_report\n",
    "\n",
    "sns.set_theme(style='whitegrid', palette='Blues_d')\n",
    "plt.rcParams.update({'figure.dpi': 120, 'figure.figsize': (10, 4)})\n",
    "pd.set_option('display.max_columns', 30)\n",
    "pd.set_option('display.float_format', '{:.2f}'.format)\n",
    "\n",
    "RAW_DIR = '../data/raw'\n",
    "print('Setup complete')\n",
))

# ── 2. Load ───────────────────────────────────────────────────────────────────
cells.append(md(
    "## 2. Load Raw CSVs + Row Counts\n",
    "\n",
    "We load all 20 CSV files and add four lineage columns\n",
    "(`source_file`, `city`, `day_type`, `snapshot_year`). The raw data itself is\n",
    "NOT modified — this is purely additive metadata.\n",
))
cells.append(code(
    "df, per_file_meta = load_all(RAW_DIR)\n",
    "print(f'Total rows loaded: {len(df):,}')\n",
    "print(f'Total files: {len(per_file_meta)}')\n",
))
cells.append(code(
    "rc = row_count_report(per_file_meta)\n",
    "rc\n",
))

# ── 3. Column consistency ─────────────────────────────────────────────────────
cells.append(md(
    "## 3. Column Consistency\n",
    "\n",
    "All 20 files must share the identical 20-column schema.\n",
))
cells.append(code(
    "per_file_dfs = [df[df['source_file'] == m['source_file']] for m in per_file_meta]\n",
    "consistency = check_column_consistency(per_file_dfs)\n",
    "print('Consistent:', consistency['consistent'])\n",
    "print('Mismatches:', consistency['mismatches'] or 'none')\n",
))

# ── 4. Data types ─────────────────────────────────────────────────────────────
cells.append(md(
    "## 4. Data Types\n",
    "\n",
    "Understanding the raw dtype of each column tells us what coercions Silver needs\n",
    "(e.g. `person_capacity` is float64 but is always a whole number).\n",
))
cells.append(code("dtype_summary(df)\n"))

# ── 5. City / day_type ────────────────────────────────────────────────────────
cells.append(md(
    "## 5. City & day_type Derivation from Filenames\n",
    "\n",
    "Neither `city` nor `day_type` exists as a column in the raw CSVs.\n",
    "They are derived ONLY from the filename in `load_raw.load_all()`.\n",
))
cells.append(code(
    "val = validate_city_daytype(df)\n",
    "print('Cities found:', val['city_values'])\n",
    "print('Day types found:', val['day_type_values'])\n",
    "print('Unexpected cities:', val['unexpected_cities'] or 'none')\n",
    "print('Unexpected day types:', val['unexpected_day_types'] or 'none')\n",
    "val['files_per_city_day']\n",
))

# ── 6. Nulls ──────────────────────────────────────────────────────────────────
cells.append(md(
    "## 6. Null Counts\n",
    "\n",
    "The raw dataset has ZERO nulls. Any null introduced downstream is a pipeline bug.\n",
))
cells.append(code(
    "nr = null_report(df)\n",
    "print(f'Total nulls across all columns: {nr[\"null_count\"].sum()}')\n",
    "nr\n",
))
cells.append(code("null_report_per_file(per_file_meta)\n"))

# ── 7. Duplicates ─────────────────────────────────────────────────────────────
cells.append(md("## 7. Duplicate Row Scan"))
cells.append(code(
    "dup = duplicate_scan(df)\n",
    "print(f'Total rows: {dup[\"total_rows\"]:,}')\n",
    "print(f'Duplicate rows (excl. source index): {dup[\"duplicate_count\"]}')\n",
    "print(f'Has duplicates: {dup[\"has_duplicates\"]}')\n",
))

# ── 8. realSum distribution ───────────────────────────────────────────────────
cells.append(md(
    "## 8. realSum Distribution\n",
    "\n",
    "Remember: `realSum` = EUR total for **2 guests / 2 nights**.\n",
    "The distribution is heavily right-skewed (max = 18,545 EUR).\n",
    "**Use MEDIAN as the headline price KPI, not mean.**\n",
))
cells.append(code(
    "dist_summary = realsum_distribution(df)\n",
    "for k, v in dist_summary.items():\n",
    "    if isinstance(v, dict):\n",
    "        for pk, pv in v.items():\n",
    "            print(f'  {pk}: EUR {pv:,.2f}')\n",
    "    else:\n",
    "        print(f'{k}: {v}')\n",
))
cells.append(code(
    "fig, axes = plt.subplots(1, 2, figsize=(12, 4))\n",
    "\n",
    "axes[0].hist(df['realSum'], bins=80, color='#2c7bb6', edgecolor='none')\n",
    "axes[0].axvline(df['realSum'].median(), color='orange', lw=2,\n",
    "                label=f'Median EUR {df[\"realSum\"].median():.0f}')\n",
    "axes[0].axvline(df['realSum'].mean(), color='red', lw=1.5, ls='--',\n",
    "                label=f'Mean EUR {df[\"realSum\"].mean():.0f}')\n",
    "axes[0].set_xlabel('realSum (EUR, 2 guests/2 nights)')\n",
    "axes[0].set_title('realSum distribution (all listings)')\n",
    "axes[0].legend()\n",
    "\n",
    "p99 = df['realSum'].quantile(0.99)\n",
    "axes[1].hist(df[df['realSum'] <= p99]['realSum'], bins=60, color='#2c7bb6', edgecolor='none')\n",
    "axes[1].axvline(df['realSum'].median(), color='orange', lw=2, label='Median')\n",
    "axes[1].set_xlabel('realSum (EUR)')\n",
    "axes[1].set_title(f'Zoomed to p99 <= EUR {p99:.0f}')\n",
    "axes[1].legend()\n",
    "\n",
    "plt.tight_layout()\n",
    "import pathlib; pathlib.Path('../reports').mkdir(exist_ok=True)\n",
    "plt.savefig('../reports/realsum_distribution.png', bbox_inches='tight')\n",
    "plt.show()\n",
))

# ── 9. Per-city ───────────────────────────────────────────────────────────────
cells.append(md(
    "## 9. Per-City Price Distribution\n",
    "\n",
    "Amsterdam is the most expensive (median EUR 460), Athens the cheapest (median EUR 128).\n",
))
cells.append(code(
    "city_stats = per_city_stats(df)\n",
    "city_stats\n",
))
cells.append(code(
    "city_order = city_stats.sort_values('median')['city'].tolist()\n",
    "fig, ax = plt.subplots(figsize=(12, 5))\n",
    "data_ordered = [df.loc[df['city'] == c, 'realSum'].values for c in city_order]\n",
    "ax.boxplot(\n",
    "    data_ordered,\n",
    "    tick_labels=city_order,\n",
    "    showfliers=False,\n",
    "    patch_artist=True,\n",
    "    boxprops=dict(facecolor='#abd9e9'),\n",
    "    medianprops=dict(color='#e87b14', lw=2),\n",
    ")\n",
    "ax.set_title('realSum by city (IQR box, no extreme outliers shown)')\n",
    "ax.set_xlabel('City')\n",
    "ax.set_ylabel('realSum (EUR, 2 guests/2 nights)')\n",
    "plt.tight_layout()\n",
    "plt.savefig('../reports/realsum_by_city.png', bbox_inches='tight')\n",
    "plt.show()\n",
))

# ── 10. Weekday vs Weekend ────────────────────────────────────────────────────
cells.append(md(
    "## 10. Weekday vs Weekend\n",
    "\n",
    "Weekend listings tend to be priced higher in tourist cities.\n",
    "The `weekend_uplift_pct` column shows the median premium percentage.\n",
))
cells.append(code(
    "wd_we = weekday_weekend_comparison(df)\n",
    "wd_we\n",
))
cells.append(code(
    "plot_data = (\n",
    "    df.groupby(['city', 'day_type'])['realSum']\n",
    "    .median().reset_index()\n",
    "    .pivot(index='city', columns='day_type', values='realSum')\n",
    "    .sort_values('weekday', ascending=True)\n",
    ")\n",
    "plot_data.plot(kind='barh', figsize=(10, 5), color=['#74add1', '#f46d43'])\n",
    "plt.xlabel('Median realSum (EUR, 2 guests/2 nights)')\n",
    "plt.title('Median price: weekday vs weekend by city')\n",
    "plt.legend(title='day_type')\n",
    "plt.tight_layout()\n",
    "plt.savefig('../reports/weekday_vs_weekend.png', bbox_inches='tight')\n",
    "plt.show()\n",
))

# ── 11. Room type ─────────────────────────────────────────────────────────────
cells.append(md(
    "## 11. Room Type Comparison\n",
    "\n",
    "'Entire home/apt' dominates (63%) and commands significantly higher prices.\n",
))
cells.append(code(
    "room_cmp = room_type_comparison(df)\n",
    "print(room_cmp.to_string(index=False))\n",
    "print()\n",
    "(df['room_type'].value_counts() / len(df) * 100).round(1)\n",
))

# ── 12. Outlier scan ──────────────────────────────────────────────────────────
cells.append(md(
    "## 12. Outlier Scan\n",
    "\n",
    "**Strategy: flag, never delete.**\n",
    "\n",
    "Two flags are added:\n",
    "- `is_price_outlier_global`: realSum > global 99th percentile\n",
    "- `is_price_outlier_city`: realSum > per-city Q3 + 3xIQR\n",
    "\n",
    "These become Silver layer columns in Phase 3. All 51,707 rows survive.\n",
))
cells.append(code(
    "df_flagged = outlier_scan(df)\n",
    "summ = outlier_summary(df_flagged)\n",
    "summ\n",
))
cells.append(code(
    "df_flagged.nlargest(10, 'realSum')[\n",
    "    ['city', 'day_type', 'room_type', 'person_capacity', 'bedrooms',\n",
    "     'realSum', 'is_price_outlier_global', 'is_price_outlier_city']\n",
    "]\n",
))

# ── 13. Price bands ───────────────────────────────────────────────────────────
cells.append(md(
    "## 13. Price Band Distribution\n",
    "\n",
    "Bands from `config.yaml` (`silver.bands.price_eur`).\n",
    "Most listings fall in EUR 100-350.\n",
))
cells.append(code(
    "price_bands = validate_price_bands(df)\n",
    "print(price_bands.to_string(index=False))\n",
    "\n",
    "fig, ax = plt.subplots(figsize=(9, 3))\n",
    "ax.barh(price_bands['price_band'], price_bands['pct'], color='#4575b4')\n",
    "ax.set_xlabel('% of listings')\n",
    "ax.set_title('realSum price band distribution')\n",
    "for i, row in price_bands.iterrows():\n",
    "    ax.text(row['pct'] + 0.3, i,\n",
    "            f\"{row['pct']:.1f}% ({row['count']:,})\", va='center', fontsize=9)\n",
    "plt.tight_layout()\n",
    "plt.savefig('../reports/price_bands.png', bbox_inches='tight')\n",
    "plt.show()\n",
))

# ── 14. Feature relationships ─────────────────────────────────────────────────
cells.append(md(
    "## 14. Feature Relationships with realSum\n",
    "\n",
    "### 14a. Numeric features - Pearson correlation (global)\n",
    "\n",
    "No single feature is a strong predictor (|r| > 0.4) globally.\n",
    "Top predictors: `attr_index_norm` (r=0.29), `bedrooms` (r=0.22), `person_capacity` (r=0.20).\n",
))
cells.append(code(
    "global_corr = pearson_with_realsum(df)\n",
    "global_corr\n",
))
cells.append(code(
    "fig, ax = plt.subplots(figsize=(9, 5))\n",
    "colors = ['#d73027' if r < 0 else '#4575b4' for r in global_corr['pearson_r']]\n",
    "ax.barh(global_corr['feature'][::-1], global_corr['pearson_r'][::-1], color=colors[::-1])\n",
    "ax.axvline(0, color='black', lw=0.8)\n",
    "ax.set_xlabel('Pearson r with realSum')\n",
    "ax.set_title('Feature correlations with realSum (global)')\n",
    "plt.tight_layout()\n",
    "plt.savefig('../reports/correlation_global.png', bbox_inches='tight')\n",
    "plt.show()\n",
))
cells.append(md("### 14b. Per-city correlations"))
cells.append(code(
    "per_city_corr = per_city_correlation(df)\n",
    "per_city_corr\n",
))
cells.append(code(
    "city_cols = [c for c in per_city_corr.columns if c not in ('feature', 'global')]\n",
    "heat_data = per_city_corr.set_index('feature')[city_cols]\n",
    "fig, ax = plt.subplots(figsize=(12, 6))\n",
    "sns.heatmap(\n",
    "    heat_data, annot=True, fmt='.2f', cmap='RdBu_r',\n",
    "    center=0, vmin=-0.6, vmax=0.6, ax=ax, linewidths=0.5\n",
    ")\n",
    "ax.set_title('Pearson r with realSum: per-city breakdown')\n",
    "plt.tight_layout()\n",
    "plt.savefig('../reports/correlation_per_city.png', bbox_inches='tight')\n",
    "plt.show()\n",
))
cells.append(md("### 14c. Categorical features - median realSum per group"))
cells.append(code(
    "cat_medians = categorical_realsum_medians(df)\n",
    "for feat, tbl in cat_medians.items():\n",
    "    print(f'--- {feat} ---')\n",
    "    print(tbl.to_string(index=False))\n",
    "    print()\n",
))

# ── 15. Enrichment assessment ─────────────────────────────────────────────────
cells.append(md("## 15. External Enrichment Assessment"))
cells.append(code(
    "print(enrichment_assessment(global_corr))\n",
))

# ── 16. Generate report ───────────────────────────────────────────────────────
cells.append(md(
    "## 16. Generate Profiling Report\n",
    "\n",
    "This cell writes `docs/profiling_report.md` using all computed results.\n",
))
cells.append(code(
    "report_str = generate_profiling_report(\n",
    "    per_file_meta=per_file_meta,\n",
    "    row_counts=rc,\n",
    "    null_col_report=null_report(df),\n",
    "    dup_result=duplicate_scan(df),\n",
    "    dist_summary=realsum_distribution(df),\n",
    "    city_stats=per_city_stats(df),\n",
    "    wd_we=weekday_weekend_comparison(df),\n",
    "    room_cmp=room_type_comparison(df),\n",
    "    outlier_summ=outlier_summary(outlier_scan(df)),\n",
    "    price_bands=validate_price_bands(df),\n",
    "    global_corr=pearson_with_realsum(df),\n",
    "    enrichment_text=enrichment_assessment(pearson_with_realsum(df)),\n",
    ")\n",
    "out_path = write_report(report_str)\n",
    "print(f'Report written to: {out_path}')\n",
))

# ── 17. Conclusions ───────────────────────────────────────────────────────────
cells.append(md(
    "## 17. Conclusions & Phase 2 Recommendations\n",
    "\n",
    "### What we confirmed\n",
    "| Check | Result |\n",
    "|---|---|\n",
    "| All 20 files readable | OK |\n",
    "| Total row count = 51,707 | OK |\n",
    "| Per-file counts match expectations | OK |\n",
    "| Consistent 20-column schema | OK |\n",
    "| Zero nulls | OK |\n",
    "| Zero duplicate rows | OK |\n",
    "| city & day_type correctly derivable from filenames | OK |\n",
    "\n",
    "### Key findings\n",
    "- realSum is right-skewed (max EUR 18,545) — use MEDIAN as headline KPI.\n",
    "- Amsterdam is the most expensive city (median EUR 460), Athens cheapest (EUR 128).\n",
    "- No single existing feature is a strong predictor (all |r| < 0.4).\n",
    "- `attr_index_norm` (r=0.29) is strongest internal predictor — already location-based;\n",
    "  OSM POI features add raw ingredient-level detail for drill-down.\n",
    "- 771 rows (1.5%) exceed EUR 1,000 — flagged, never deleted.\n",
    "- **Eurostat note**: UK/London data is structurally absent for 2019+ (post-Brexit);\n",
    "  World Bank country-level is the fallback (see docs/external_data_registry.md).\n",
    "\n",
    "### Phase 2 checklist (Bronze ingestion)\n",
    "- [ ] Load all 20 CSVs with 5 lineage columns.\n",
    "- [ ] No type coercion in Bronze — raw dtypes preserved.\n",
    "- [ ] Gate: total rows = 51,707 and per-file counts match.\n",
    "- [ ] Output: `data/bronze/listings.parquet`.\n",
))

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12.5"},
    },
    "cells": cells,
}

out = Path(__file__).parent / "01_data_profiling.ipynb"
out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Notebook written to: {out}")
