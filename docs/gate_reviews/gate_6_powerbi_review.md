---
title: Gate 6 Review — Power BI Dashboard (Docs + Manual Build)
tags:
  - documentation
  - phase-6
  - gate-review
  - power-bi
date: 2026-07-05
status: implemented — awaiting commit approval
---

# Gate 6 Review — Phase 6

> [!info] Scope
> Phase 6 delivers the Power BI dashboard **layer** as documentation: a
> semantic-model spec, 29 DAX measures, an 8-page report spec (incl. two
> hidden pages), an interaction toolkit (slicer panel, bookmarks,
> drill-through, tooltip page), a theme, and exact Power BI Desktop build
> steps. **No PBIP/TMDL is auto-generated** — the user builds the model and
> report manually in Desktop from these specs. This phase created
> documentation and a theme file only: no SQL was run, no data was reloaded,
> no scraping happened, nothing has been committed.

Plan file: `~/.claude/plans/start-phase-6-power-luminous-micali.md`. Prior
gate: [[docs/gate_reviews/gate_4e_review.md|Gate 4E]] (`026c34f`,
Phase 4E enrichment refresh — last committed state).

---

## 1. Phase 6 scope

Build the Power BI dashboard layer over the completed Phase 5 / 5-EUR / 4E
Gold warehouse:

1. **Docs + fully manual build** (confirmed 2026-07-05, supersedes the
   2026-07-02 hybrid-PBIP locked decision for this phase specifically) — all
   outputs are markdown specs plus `theme.json`; no PBIP/TMDL is generated.
2. **6 core pages + 2 hidden pages** (City Detail drill-through, City
   Tooltip) — 8 total, not the original 8-visible-page locked spec.
3. **Audit page with no EGP objects loaded** — `vw_row_count_audit` + DAX
   invariant cards; the EGP sample appears only as a text note.
4. A follow-up refinement pass added the approved interaction layer: a
   collapsible slicer panel, open/close bookmarks, a confirmed drill-through
   configuration, a city tooltip page, and a dedicated toolkit doc.

---

## 2. Files created / modified

**New folder `powerbi/` (7 files, 1,271 lines):**

| File | Lines | Purpose |
|---|---|---|
| `README.md` | 58 | folder guide, connection info, build order, honesty digest |
| `model_relationships.md` | 141 | connection strategy, load/exclude/hide lists, 11 relationships, mermaid diagram |
| `dax_measures.md` | 312 | 29 measures (DAX, format, folder, description) + field parameter |
| `dashboard_spec.md` | 279 | 8 page specs (6 visible + City Detail + City Tooltip), layouts, caveats |
| `pbi_toolkit.md` | 152 | slicer panel, bookmark convention, nav buttons, drill-through, tooltip, measure org, theme/layout |
| `manual_build_steps.md` | 239 | 12-step Desktop click-path + smoke checklist |
| `theme.json` | 90 | PBI theme — validated palette, no Airbnb branding |

**New file:**
- `docs/learning_notes/phase_6_powerbi_walkthrough.md` — teaching walkthrough
  of the modelling decisions (Import vs DirectQuery, two-star conformed-dim
  pattern, median-first, delta-only-in-DAX, honest-gap display).
- `docs/gate_reviews/gate_6_powerbi_review.md` — this file.

**Modified:**
- `docs/assumptions_and_limitations.md` — new **A-020**: historical-vs-current
  % deltas exist only as labeled DAX measures, never in SQL views.

**Pre-existing untracked file carried into this gate (see §14):**
- `docs/gate_reviews/gate_4e_commit_report.md` — a post-commit report for
  Phase 4E (`026c34f`) that was written after that commit and has been
  sitting untracked since; it documents history, not Phase 6 work.

No SQL files, no Python source, no data files, no `.pbix` were created or
changed (the PBIX itself does not exist yet — it is a user deliverable from
following `manual_build_steps.md`).

---

## 3. Power BI connection strategy

| Setting | Value |
|---|---|
| Connector | SQL Server database |
| Server | `localhost\SQLEXPRESS` |
| Database | `AirbnbEuropeDWH` |
| Connectivity mode | **Import** (not DirectQuery) |
| Authentication | Windows (current credentials) |

**Why Import:** total model data is <60k rows; MEDIAN/percentile DAX is
unrestricted in Import; the saved PBIX opens standalone for a reviewer without
a live SQL Server.

---

## 4. Semantic model summary

Two fact tables (historical Kaggle 2021 EUR; current Playwright EUR sample)
sharing two conformed dimensions (`DimCity`, `DimRoomType`) but with **no
relationship to each other** — the shared-dimension cross-filter is the only
comparison mechanism, matching the project's no-row-level-match rule (A-014).
All relationships single-direction, dim → fact/view. No bidirectional
filters. No time intelligence (no dates in the historical data — A-003); the
only time-like axis is `DimDayType`. Measures live in one disconnected
`_Measures` table, organized into 6 display folders. A field parameter
("Price metric") switches the four sacred price definitions + satisfaction on
Page 2 without duplicating visuals.

---

## 5. Tables / views to load (12 objects)

| Object | Rows | Role |
|---|---|---|
| `gold.FactListing` | 51,707 | historical fact, EUR 2021 |
| `gold.FactCurrentMarketSampleEur` | 2,752 | **canonical** current fact, `snapshot_sk=2` |
| `gold.DimCity` | 10 | conformed dim |
| `gold.DimRoomType` | 4 | conformed dim |
| `gold.DimHostProfile` | 8 | historical only |
| `gold.DimDayType` | 2 | historical only |
| `gold.DimLocationBand` | 24 | historical only |
| `gold.DimDatasetSnapshot` | 1 | historical provenance |
| `gold.DimCurrentSampleSnapshot` | 2 | current-sample provenance |
| `gold.vw_city_context` | 10 | labeled GDP + price-signal display fields |
| `gold.vw_historical_vs_current_city_price_eur` | 10 | canonical EUR-vs-EUR reference table |
| `gold.vw_row_count_audit` | 4 | Silver↔Gold reconciliation, disconnected |

Excluded as redundant: `gold.vw_current_market_sample_eur`,
`gold.vw_fact_listing_full`, `gold.vw_city_summary` (each would duplicate
data already covered by the base fact/dims or by DAX), all `silver.*` staging
tables.

---

## 6. EGP audit-only objects excluded

`gold.FactCurrentMarketSample` (EGP, 2,685 rows), `gold.vw_current_market_sample`,
and `gold.vw_historical_vs_current_city_price` (EUR-vs-EGP) are **not loaded
into the Power BI model at all**. The EGP sample is mentioned only as a text
note on Page 6 (Data Quality / Audit) — its row count and audit-only status,
never its values, never in a visual. This matches
[[docs/assumptions_and_limitations#A-017|A-017]]: the EUR sample is canonical
for the dashboard; EGP is retained for audit only.

---

## 7. Relationships summary (11, all single-direction dim→fact/view)

| From (1) | To (*) | Key |
|---|---|---|
| DimCity, DimRoomType, DimHostProfile, DimDayType, DimLocationBand, DimDatasetSnapshot | FactListing | respective `*_sk` |
| DimCity, DimRoomType, DimCurrentSampleSnapshot | FactCurrentMarketSampleEur | respective `*_sk` |
| DimCity | vw_city_context | `city` (1:1, single direction) |
| DimCity | vw_historical_vs_current_city_price_eur | `city` (1:1, single direction) |

Disconnected: `vw_row_count_audit`, `_Measures`. Relationship autodetect is
turned off before loading so Power BI cannot infer joins from column names.

---

## 8. DAX measures summary (29, in 6 folders)

| Folder | Count | Examples |
|---|---|---|
| Historical Pricing | 7 | Listing Count, City Count, 4 median price definitions, Avg Price/Night |
| Historical Quality | 2 | Avg Satisfaction, Avg Cleanliness |
| Weekday vs Weekend | 3 | Median €/night Weekday/Weekend, Weekend Premium % |
| Current Sample (EUR) | 5 | Sample Count, Median/Avg Price/Night, City Count, Scrape Date |
| Comparison (Directional) | 3 | Comparison Caveat (text), Median Diff €, Median Diff % |
| Data Quality & Audit | 7 | Real Sum Min/Max, Fact Listing Rows OK, Current EUR Rows OK, Current Cities OK, Audit Row Delta, Audit Status |
| Historical Outliers | 2 | Outlier Count, Outlier Rate |

Every measure has a format string, a display folder, and a description
stating its price definition or caveat. Comparison measures are restricted by
convention to Pages 5 and 7, always beside the `[Comparison Caveat]` banner
(A-020).

---

## 9. Pages included (8 total: 6 visible + 2 hidden)

1. **Executive Overview** — KPI band, city map, median-by-city bar, compact
   directional table, City slicer panel.
2. **Historical Airbnb Market** — Price-metric switcher, weekday/weekend,
   room type, price band, satisfaction scatter, location-band heat matrix,
   host-profile bar; full slicer panel (City, Room Type, Day Type, Price
   Band, Distance Band, Host Type, outlier toggle).
3. **Current EUR Market Sample** — median/sample-size by city, provenance
   cards, collection-method text panel; City slicer panel.
4. **City Context & Enrichment** — `vw_city_context` labeled table, Wikidata
   bars, Eurostat/World Bank bars, fallback callouts; City slicer panel.
5. **Historical vs Current EUR Comparison** — mandatory caveat banner,
   paired bars, rank-order scatter, delta table; City-only slicer panel (no
   room-type/day-type slicer).
6. **Data Quality / Audit** — status cards, `vw_row_count_audit` table,
   outlier cards, EGP-audit-only text note. No slicer panel needed.
7. **City Detail** *(hidden, drill-through on `DimCity[city]`)* — full
   per-city profile: context, historical KPIs, weekday/weekend, room-type
   split, current-sample KPIs, comparison caveat footer.
8. **TT City Tooltip** *(hidden, report-page tooltip)* — hover card for
   city-grain visuals on Pages 1, 3, 5.

---

## 10. Interaction features

| Feature | Summary |
|---|---|
| **Slicer panel** | Collapsible 240 px left-overlay panel on Pages 1–5, holding page-appropriate slicers (City everywhere; Room Type/Day Type/Price Band/Distance Band/Host Type/outlier toggle added on Page 2 only). Built as a grouped rectangle + slicers + close button. |
| **Bookmarks** | Exactly two per page: `BM_SlicerPanel_Open_P<n>` / `BM_SlicerPanel_Close_P<n>`. **Data unticked** on both so slicer selections survive panel toggling. Default state: closed. No other bookmark use in this report. |
| **Drill-through** | Page 7 (City Detail) configured with `DimCity[city]` in the Drill-through field bucket, **Keep all filters = On**, auto Back button, page hidden. Test: right-click any city visual → Drill through. |
| **Tooltip page** | Page TT (City Tooltip), *Allow use as tooltip* on, canvas type Tooltip (320×240), attached to city-grain visuals on Pages 1/3/5. Shows historical median €, current median €, historical listing count, current sample count, GDP source/currency, price-signal source/currency. |
| **Navigation buttons** | Page-navigator control on the header band of every visible page; hidden pages excluded automatically. |
| **Toolkit** | `powerbi/pbi_toolkit.md` documents all of the above plus measure-table organization and theme/layout guidelines as reusable patterns. |

---

## 11. Data honesty rules (enforced in the spec, not just narrated)

- `real_sum` never modified; headline KPIs use **MEDIAN** (max real_sum
  €18,545.45 makes averages misleading); any average is paired with the
  outlier rate.
- Current EUR sample is the **canonical** comparison source; the EGP sample
  is **not loaded** — audit-only, mentioned as text only (A-017).
- Historical-vs-current comparison is **city-level directional only**: no
  listing-level match (Kaggle has no listing id/url), not inflation-adjusted,
  different years. The % delta exists **only** as a labeled DAX measure
  beside the caveat banner — the SQL views intentionally expose no delta
  (A-015/A-017/A-020).
- No room-type or day-type slicer on the Comparison page (current sample's
  room_type is ~100% `unknown`, no day-type exists for it).
- Honest source-specific NULLs (London Eurostat, Paris IA price) stay visible
  in source-specific visuals; only `vw_city_context`'s labeled display
  columns show a fallback, always with `_source` and `_currency` (A-016).
- Tooltip page and Page 4 always show source + currency **beside** every
  context value, never bare.
- No Airbnb branding, logo, or coral anywhere in the theme.

---

## 12. Manual Power BI Desktop build steps (summary)

Full detail: [[powerbi/manual_build_steps.md]]. Twelve steps: (1) disable
relationship autodetect, (2) connect + load the 12 objects, (3) create the 11
relationships, (4) hide columns/tables + set Don't-summarize, (5) paste the
29 measures in order into `_Measures`, (6) create the Price-metric field
parameter, (7) apply `theme.json`, (8) build the 8 pages in a settled order
(Page 2 → 3 → 4 → 5 → 1 → 6 → 7 → TT), (9) build the slicer panel +
bookmarks per page, (10) build the tooltip page and attach it, (11) run the
smoke checklist, (12) save `powerbi/AirbnbEuropeDWH.pbix` and optionally
export screenshots/PDF.

---

## 13. Smoke test / acceptance checklist

With no slicer selections:

- [ ] Page 1 cards read **51,707** · **10** cities · plausible medians ·
      **2,752** · scrape date **2026-07-04**.
- [ ] Page 2 outlier toggle removes 771 rows when excluded.
- [ ] Page 3 city sample sizes ~261–285 each; medians match
      [[docs/airbnb_current_price_sample_eur.md]].
- [ ] Page 4: London Eurostat bars blank; Paris price signal labeled
      `airbnb_playwright_eur_2026-07-04` / EUR; London GDP labeled
      `World Bank country 2021` / USD.
- [ ] Page 5 caveat banner visible; no room-type/day-type slicer present.
- [ ] Page 6: `Fact Listing Rows OK` = PASS · Real Sum Min/Max =
      **34.78 / 18,545.45** · `Current EUR Rows OK` = PASS ·
      `Current Cities OK` = PASS · `Audit Status` = PASS.
- [ ] Drill-through from any city visual reaches City Detail; Back returns.
- [ ] ☰ opens / ✕ closes the slicer panel on Pages 1–5; a City selection
      survives the close.
- [ ] Hovering a city bar on Pages 1/3/5 shows the `TT City Tooltip` card
      with source/currency labels.
- [ ] Page navigator shows only the 6 visible pages.

This checklist **is** the Phase 6 acceptance test — the phase is not "done"
until every box is checked in the built PBIX.

---

## 14. Files/actions not touched — and the one carried-forward exception

Confirmed for Phase 6 work:

- **No SQL executed** — no script in `sql/` was run against
  `AirbnbEuropeDWH`.
- **No scraping run** — no Playwright/Selenium collector was invoked.
- **No data reload** — `python -m airbnb_dwh.gold.build_gold` was not run;
  Gold row counts are unchanged (51,707 / 2,752 / 2,685 / 10 cities).
- **No data files changed** — no parquet, CSV, or cache under `data/` was
  touched.
- **Nothing committed** — working tree only, per your instruction.

**Exception carried into this gate, at your request:**
`docs/gate_reviews/gate_4e_commit_report.md` is untracked despite being a
*post-commit* report for Phase 4E (`026c34f`) — it documents that commit and
should have been tracked alongside it, but was written after and never
staged. It is unrelated to Phase 6 work; it is included here only because it
is the one other untracked file in the tree and you asked it be surfaced
before any commit. No other unrelated files are included.

---

## 15. Commit recommendation

Two independent concerns, one suggested commit:

- **Phase 6 (new):** `powerbi/` (7 files), `docs/learning_notes/phase_6_powerbi_walkthrough.md`,
  `docs/assumptions_and_limitations.md` (A-020), this review file.
- **Phase 4E carry-forward (pre-existing, unrelated to Phase 6):**
  `docs/gate_reviews/gate_4e_commit_report.md`.

Recommend **one commit** covering both, since both are documentation-only and
the carry-forward file is small and self-contained — but this is your call;
they can be split into two commits if you'd rather keep Phase 6 and the
Phase 4E paperwork separate.

Suggested message (if combined):

```
Phase 6: Power BI dashboard spec, DAX measures, interaction toolkit

Also commits the untracked Phase 4E post-commit report.
```

Not committed — awaiting your approval.
