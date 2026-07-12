# Power BI Layer

`AirbnbEuropeDWH.pbix` — an Import-mode report built manually in Power BI Desktop over the Gold
views of the `AirbnbEuropeDWH` SQL Server warehouse. Nothing here is auto-generated.

| File | What it is |
|---|---|
| `AirbnbEuropeDWH.pbix` | The report: 14 SQL-sourced objects, 13 single-direction relationships, 45 DAX measures |
| `theme.json` | Report theme — navy = historical, Airbnb coral = current EUR sample |

Dashboard screenshots and the model-view/schema images used by the root README live in
[`../docs/img/`](../docs/img/).

## Connecting

The report connects to `localhost\SQLEXPRESS` with Windows auth, in Import mode. Load the warehouse
first (`python -m airbnb_dwh.gold.build_gold --load`) and confirm the checks in `sql/quality/` all
report PASS — see [`../docs/sql_runbook.md`](../docs/sql_runbook.md).

## Rules every visual obeys

- Headline KPIs use **medians**. The maximum `real_sum` is €18,545, which makes averages mislead.
- `real_sum` is a 2-guest / 2-night EUR total, never a nightly rate, and is never modified.
- The **EGP audit sample is not loaded into the model at all**, so it cannot leak into a visual.
- Historical-vs-current is **city-level directional** — different listings, five years apart, not
  inflation-adjusted. The % delta exists only as a labeled DAX measure beside a caveat banner.
- Honest NULLs stay visible rather than imputed: London has no 2021 Eurostat row, Paris has a null
  Inside Airbnb price.
- **Color is semantic, never decorative**: navy `#14406F` = historical 2021, Airbnb coral
  `#FF5A5F` = current EUR sample, slate `#6B7A8F` = external context. Coral is never a status
  color, and status is always shown as icon + word rather than color alone. The navy was chosen
  so the two series clear WCAG 3:1 against each other — see [`../design/tokens.md`](../design/tokens.md).

Full register: [`../docs/assumptions_and_limitations.md`](../docs/assumptions_and_limitations.md)

## Status

Complete: semantic model, warehouse, DAX measures, report pages, and the landing page.
