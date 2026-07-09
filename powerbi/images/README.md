---
title: Power BI Images
tags:
  - power-bi
  - screenshots
date: 2026-07-09
---

# Power BI Images

Screenshots referenced by the root [README.md](../../README.md). Drop the PNGs here using
**exactly** these filenames, or the README image links will break.

| Filename | What to capture |
|---|---|
| `sql_schema.png` | The star schema. Either the SQL Server Management Studio database diagram, or the ERD rendered from [`docs/erd/schema.dbml`](../../docs/erd/schema.dbml) at [dbdiagram.io](https://dbdiagram.io) |
| `model_view.png` | Power BI Desktop → **Model view**, showing the 14 loaded objects and 12 relationships |

## Optional dashboard screenshots

Add these as pages are finished. Number them to match the page order in
[`dashboard_spec.md`](../dashboard_spec.md):

```
01_executive_overview.png
02_historical_market.png
03_current_eur_sample.png
04_city_context.png
05_historical_vs_current.png
06_data_quality_audit.png
```

## Guidance

- Export at **1280×720** or larger — the report canvas is 1280×720.
- PNG, not JPEG. Charts and text stay crisp.
- Crop out the Power BI Desktop chrome (ribbon, panes) unless the chrome is the point,
  as it is for `model_view.png`.
- Keep each file under ~1 MB so the repo stays cloneable.

> [!NOTE]
> This folder is tracked via `.gitkeep` so the path exists before the screenshots do. The root
> README links to `sql_schema.png` and `model_view.png`; until those files are added, GitHub will
> show a broken-image icon there.
