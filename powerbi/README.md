---
title: Power BI Layer — Airbnb Europe DWH
tags:
  - phase-6
  - power-bi
date: 2026-07-05
---

# Power BI Layer (Phase 6)

Dashboard layer over the `AirbnbEuropeDWH` Gold warehouse
(`localhost\SQLEXPRESS`, Import mode, Windows auth). The semantic model and
report are **built manually in Power BI Desktop** from the specs in this
folder — nothing is auto-generated.

## Files & build order

| Order | File | What it gives you |
|---|---|---|
| 1 | [[powerbi/model_relationships|model_relationships]] | which 14 objects to load, what NOT to load, 12 relationships, hiding rules, model diagram |
| 2 | [[powerbi/dax_measures|dax_measures]] | 40 copy-paste measures with format strings, folders, descriptions + the Price-metric field parameter |
| 3 | [[powerbi/design_system|design_system]] | **visual-language source of truth** — colour & typography tokens, card / chart / table styles, grid & layout system, Page-4 tab system, Airbnb logo rules, Figma build blueprint |
| 4 | `theme.json` | report theme implementing the design-system tokens — blue = historical, amber = current sample; small Airbnb header logo, coral brand-only |
| 5 | [[powerbi/dashboard_spec|dashboard_spec]] | 8 page specs (6 visible + hidden city drill-through + hidden city tooltip): visuals, fields, slicers, layouts, caveats |
| 6 | [[powerbi/pbi_toolkit|pbi_toolkit]] | interaction patterns — collapsible slicer panel, bookmark naming (`BM_SlicerPanel_Open/Close_P<n>`), navigation buttons, drill-through, tooltip page, measure-table organization, theme/layout rules |
| 7 | [[powerbi/manual_build_steps|manual_build_steps]] | exact Desktop click-path + smoke checklist |
| — | `AirbnbEuropeDWH.pbix` | the built report (created by you in Desktop, saved here) |
| — | `images/` | screenshots referenced by the root README — see [[powerbi/images/README|images/README]] |

> [!note] Status
> The dashboard is **in progress**. The semantic model, warehouse, measures and page specs are
> complete; final report polishing is future work.

## Data honesty digest

> [!important] Rules every visual obeys
> - **Historical** = Kaggle 2021 EUR; `real_sum` (EUR total, 2 guests/2 nights
>   — A-001) is never modified. Headline KPIs use **medians** (max real_sum
>   €18,545 makes averages mislead).
> - **Current** = our Playwright **EUR** sample (2,752 rows, scraped
>   2026-07-04) — the **canonical** comparison source (A-017).
> - The **EGP sample (2,685) is audit-only and not loaded** into the model at
>   all.
> - Historical-vs-current is **city-level directional**: different listings,
>   2021 vs 2026, not inflation-adjusted, **no same-listing matching** (Kaggle
>   has no listing id/url). The % delta exists only as a labeled DAX measure
>   beside a caveat banner (A-020) — never in SQL.
> - External context (OSM, Eurostat, World Bank, Inside Airbnb, Wikidata) is
>   always shown with its **source and currency labels**; honest NULLs
>   (London Eurostat, Paris IA price) stay visible (A-016).
> - **Location context (Phase 4G)**: `gold.ListingLocationContext` holds
>   current Inside Airbnb aggregates around each 2021 listing's coordinates
>   (tiered 300/500/1000 m, 1:1 key extension of FactListing) — location
>   context, never a same-listing match (A-022). The mixed-currency local
>   price is loaded audit-only and hidden; the **unitless price index** is
>   the only context price signal in visuals; 172 insufficient-neighbor rows
>   and Paris price blanks are honest gaps.

Full register: [[docs/assumptions_and_limitations]] · schema:
[[docs/data_dictionary]] · load/quality runbook: [[docs/sql_runbook]].

## Prerequisites

1. Gold warehouse loaded (`python -m airbnb_dwh.gold.build_gold --load`) and
   quality scripts 50–57 all PASS — see [[docs/sql_runbook|sql_runbook]].
2. Power BI Desktop (free) on the same machine as SQLEXPRESS.

Then follow [[powerbi/manual_build_steps|manual_build_steps]] end to end; its
Step 11 smoke checklist is the Phase 6 acceptance test.
