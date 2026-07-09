---
title: Power BI Design System — AirbnbEuropeDWH
tags:
  - phase-6
  - power-bi
  - design-system
date: 2026-07-09
---

# Design System — `AirbnbEuropeDWH.pbix`

The single source of truth for the **visual language** of the report: tokens,
components, and the page-by-page design intent. It sits above the functional
specs and governs *how things look and feel*; what each visual shows and which
measures it binds stays in [[powerbi/dashboard_spec|dashboard_spec]]. Companions:
[[powerbi/model_relationships|model_relationships]] ·
[[powerbi/dax_measures|dax_measures]] ·
[[powerbi/pbi_toolkit|pbi_toolkit]] ·
[[powerbi/manual_build_steps|manual_build_steps]] · theme file `theme.json`.

Inspiration references (adapt, never copy 1:1) live in
`powerbi/design_inspiration/`.

## 1. Design goals

- Move from "charts on a canvas" to a **coherent, premium analytics product**.
- **Clarity first:** strong hierarchy, generous whitespace, ≤ 6–7 visuals per
  page (the audit page may run denser).
- **Semantic, disciplined color** — never decorative.
- A **built-in honesty layer**: sources/currencies beside values, visible
  honest-nulls, unitless price index, directional badges, per-page caveats.
- **Accessible:** text contrast ≥ 4.5:1; status is always **icon + word**,
  never colour alone.
- Every component must be **Power BI-feasible** (native visual or standard
  formatting) — nothing the tool cannot reproduce.

## 2. Locked design decisions

> [!important] These three are fixed and drive every frame
> 1. **Top header navigation** — a slim 64 px header on every page (logo · title
>    · page navigator · ☰ filter). The **left edge is reserved for the
>    collapsible slicer panel** (no left nav rail).
> 2. **Coral = brand + thin accent only** — Airbnb coral `#FF5A5F` appears on
>    the header logo and as a thin brand accent (active-nav underline, focus
>    ring). **Never** a data-series, KPI, or conditional-format colour.
> 3. **Semantic chart palette** — **blue = historical (Kaggle 2021)**,
>    **amber = current EUR sample**, **slate = all context series** (population,
>    density, tourism, etc.), separated by title/label, not by rainbow colour.

## 3. Color tokens

| Token | Hex | Use |
|---|---|---|
| `canvas` | `#F9F9F7` | page background |
| `surface` | `#FFFFFF` | card background (crisper than the old `#FCFCFB`) |
| `surface-muted` | `#F4F3F0` | subtle fills, table header |
| `ink` | `#1A1A1A` | titles / primary text |
| `ink-secondary` | `#52514E` | secondary text, icons |
| `ink-muted` | `#898781` | captions, footers, neutral status |
| `border-hairline` | `#E1E0D9` | card & divider borders |
| `historical` | `#2A78D6` | Kaggle 2021 series (blue) |
| `historical-dark` | `#0D366B` | sequential max / emphasis |
| `current` | `#EDA100` | current EUR sample series (amber) |
| `context` | `#6B7A8F` | all context series (slate) |
| `brand-coral` | `#FF5A5F` | logo + active-nav underline + focus ring **only** |
| `seq-min` → `seq-max` | `#CDE2FB` → `#0D366B` | map / heat sequential ramp |
| `diverging-center` | `#F0EFEC` | neutral midpoint (blue ↔ red) |
| `status-good` | `#0CA30C` | PASS (with icon + word) |
| `status-bad` | `#D03B3B` | FAIL (with icon + word) |

> [!warning] Coral discipline
> `#FF5A5F` is **brand-only**. It must never colour a bar, line, KPI number,
> heat cell, or status. Diverging/heat use blue↔red; status uses green/red —
> both distinct from coral.

## 4. Typography tokens

Power BI renders **Segoe UI**; Figma uses **Inter** as the visual proxy (note
the substitution in handoff).

| Role | Font / weight | Size | Colour |
|---|---|---|---|
| Page title | Segoe UI Semibold | 20 | `ink` |
| Card / section title | Segoe UI Semibold | 13 | `ink` |
| KPI numeral | Segoe UI Semibold, tabular figures | 28–32 | `ink` |
| KPI label | Segoe UI | 11 | `ink-secondary` |
| Body / table | Segoe UI | 11–12 | `ink` / `ink-secondary` |
| Caption / footer | Segoe UI | 9–10 | `ink-muted` |
| Chip / micro | Segoe UI | 9 | `ink-secondary` |

## 5. Grid and spacing system

- Canvas **1280 × 720**; **24 px** outer margins; **16 px** gutters.
- **12-column** grid (~98 px/col inside the margins); **8 px** base spacing unit.
- **Header 64 px**; **caveat footer 32 px**.
- Vertical rhythm: header → content bands (24 px gap) → footer.

## 6. Card system

- `surface` `#FFFFFF`, radius **8**, **16 px** padding, `border-hairline`
  border, one **whisper shadow**
  (`0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06)`). No
  neumorphism, no heavy drop shadows.
- Title 13 Semibold top-left, optional 16 px muted line-icon.
- **KPI card:** 20 px tinted icon chip + big numeral + label (+ optional delta).
- **Hero KPI:** KPI card with an inline **sparkline** (used sparingly, e.g.
  Executive Overview headline).

## 7. Chart style system

- Flat; gridlines `diverging-center` `#F0EFEC`, minimal.
- **Direct data labels ON** for amber and slate series (contrast relief on the
  light canvas).
- Consistent city sort across the report; **bar / lollipop over pie**.
- Scatter carries a quadrant / identity guide where it aids reading.
- Map = **flat European choropleth**, blue sequential ramp (bubble optional).
- **Banned:** donut, gauge, 3D globe, rainbow categorical palettes.

## 8. Table style system

- Header fill `surface-muted` `#F4F3F0`, 12 Semibold; row height 28–32.
- Numerics **right-aligned, tabular figures**.
- Magnitude via **data bars**; pass/fail via **status dot / flag + word**.
- **Source / currency chips** inline beside values.
- **Honest-null** shown as a visible `—` with a tooltip naming the gap — never
  blanked away.

## 9. Slicer panel style

- **240 px left overlay**, `surface` `#FFFFFF`, hairline right border, header
  "Filters", labeled controls stacked at 8 px gaps.
- **Clear all** (neutral text link) + **✕ close**; opens via the header **☰**.
- Default **closed**. [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]].
- Page 2 groups its many slicers by category; Pages 1/3/4/5 hold City only.

## 10. Header / navigation style

- 64 px band: **left** = Airbnb logo (~24 px) + page title; **right** = page
  navigator + **☰** filter toggle.
- **Global page nav:** text tabs — active = `ink` + **coral 2 px underline**;
  inactive `ink-secondary`. (This is the *only* interactive use of coral.)
- Logo is most prominent on **Page 1 · Executive Overview**.

## 11. Page 4 internal tab system

Page 4 stays **one report page** with two **bookmark-driven in-page tabs**
(full mechanics: [[powerbi/pbi_toolkit#8. Internal tab pattern (bookmark subpages)|toolkit §8]]):

- **In-page content tabs** use a **blue `#2A78D6` filled pill** when active /
  `#FFFFFF` + `ink-secondary` + hairline when inactive — deliberately different
  from the coral-underline page nav so the two navigation *levels* read
  distinctly.
- Groups `grp_EconomyTourism` / `grp_LocationContext`; bookmarks
  `BM_Page4_EconomyTourism` / `BM_Page4_LocationContext`, both **Selected-visuals**
  scope + **Data unticked**, kept independent of the slicer-panel bookmarks.
- **Tab A · Economy & Tourism:** slim `vw_city_context` table + callout, then
  four **slate** context bars (population / density / Eurostat nights / WB
  arrivals), plus the source footer.
- **Tab B · Location Context:** 4 KPI cards (Coverage % · Superhost Share ·
  Entire-Home Share · Median Price Index) · scatter (price index × historical
  €/night) · median rating by city · optional supporting bar · **IA Context
  Caveat footer**.

## 12. Tooltip style

- Report-page tooltip **320 × 240** card: city title, mini KPI grid,
  source/currency chips, 9 pt footnote.
- Attached only to **city-grain** visuals (Pages 1, 3, 5).
  [[powerbi/pbi_toolkit#5. Tooltip page (city hover card)|toolkit §5]].

## 13. Drill-through style

- **City Detail** (hidden) = full page: back button top-left, big city title,
  KPI row + supporting charts + `vw_city_context` strip + Phase 4G context row,
  with a subtle "drill-through" badge.
  [[powerbi/pbi_toolkit#4. Drill-through (City Detail)|toolkit §4]].

## 14. Airbnb logo usage rules

> [!note] Approved brand cue (overrides the old "no branding" rule)
> - **One** small Airbnb logo/icon, **~24 px**, **header-left**, **one instance
>   per page**. No repetition on individual visuals.
> - **Coral `#FF5A5F` only inside the glyph** (and the thin brand accents in
>   §10) — never on data.
> - Include a trademark/education disclaimer in the report, e.g.
>   *"Airbnb® is a trademark of Airbnb, Inc.; independent educational project,
>   not affiliated with Airbnb."*
> - Prefer a monochrome glyph if any coral would otherwise land near data.

## 15. Page-by-page design summary

Structure & hierarchy only; fields/measures per
[[powerbi/dashboard_spec|dashboard_spec]].

1. **Executive Overview** — hero KPI row (5 cards) · European bubble map +
   "2021 vs current €/night" clustered bar · compact directional table. Logo
   most prominent.
2. **Historical Market** — deepest page, 4 tidy rows: field-parameter pill ·
   metric-by-city · weekday/weekend · room-type & price-band · price×satisfaction
   scatter · dist×metro heat · host-profile bar. Full slicer set.
3. **Current EUR Sample** — provenance KPI row · median €/night by city (amber,
   labels) · sample size by city · collection-method text panel.
4. **City Context & Enrichment** — one page, two in-page tabs (§11).
5. **Historical vs Current EUR Comparison** — mandatory caveat banner · 2021-vs-
   current clustered bar · rank scatter with identity line · per-city delta table
   (diverging format + directional badge). City slicer only.
6. **Data Quality / Audit** — status KPI row (icon+word) · `vw_row_count_audit`
   table · outlier cards · Phase 4G context-audit row. Density acceptable here.
7. **City Detail** (drill-through, hidden) — big city title + back button · 6 KPI
   cards · room-type / weekday-weekend / price-band · context strip · Phase 4G row.
8. **TT City Tooltip** (hidden) — 320 × 240 card per §12.

> [!tip] Anti-crowding rule
> If a page needs > 7 cards, split into a hero + supporting band or an in-page
> tab — **never** shrink type or margins.

## 16. Figma build blueprint

**Order:**
1. **Foundations** — colour styles, text styles, 12-col grid + 8 pt spacing,
   whisper-shadow effect style, icon set, Airbnb logo asset, disclaimer snippet.
2. **Components (with variants)** — nav-bar (active-underline), kpi-card +
   hero-kpi, chart-card, map-card, table + cell/{databar,status,chip},
   slicer-panel (+ Page-2 grouped variant), tab-pill, fieldparam-pill,
   tooltip-card, caveat-banner, caveat-footer, source-chip, status-pill,
   directional-badge, back-button, page-navigator.
3. **Page frames (1280 × 720)** — Page 1 first (sets rhythm), then 2, 3,
   **Page 4 as two tab states**, 5, 6, 7, Tooltip (320 × 240).
4. **Prototype** — page-nav, Page-4 tab toggle, slicer open/close, drill-through
   1→7, hover→tooltip.

**Figma build prompt (paste-ready):**

> Design a premium, light-theme analytics report, 1280×720 frames, for "Airbnb
> Europe DWH". Top header nav (logo left, page tabs with a coral #FF5A5F active
> underline, ☰ filter right) + 240 px left slicer-panel overlay. Tokens: canvas
> #F9F9F7, cards #FFFFFF radius 8 whisper shadow + #E1E0D9 hairline; text
> #1A1A1A/#52514E/#898781; historical blue #2A78D6, current amber #EDA100,
> context slate #6B7A8F; coral #FF5A5F brand/logo + active-nav only, never on
> data; status green #0CA30C / red #D03B3B icon+word. Type: Inter (proxy for
> Segoe UI) — title 20, card title 13, KPI numeral 28–32 tabular, label 11,
> caption 9. Build components first, then 8 page frames, Page 4 as two tab states
> (Economy & Tourism / Location Context). Honesty layer everywhere: source/
> currency chips beside values, visible honest-null "—", unitless price index
> (never €), directional badge on comparison deltas. Clean, spacious, ≤6–7
> visuals/page. Do not copy any reference 1:1.

## 17. Power BI implementation notes

- Fold approved tokens into `theme.json`: bump card surface to `#FFFFFF`, add the
  slate `context` colour, optionally enable the whisper shadow, keep coral out of
  `dataColors`. Confirm color 1 = blue, color 3 = amber remain semantic.
- Header logo: **Insert → Image** (embedded), ~24 px, one per page; disclaimer in
  the audit-page footer.
- Tabs, slicer panel, tooltip, drill-through: build per
  [[powerbi/pbi_toolkit|pbi_toolkit]] §1/§4/§5/§8 and
  [[powerbi/manual_build_steps|manual_build_steps]] Steps 7–10.
- Every component here maps to a native Power BI visual or standard formatting —
  no custom visual is required.

## 18. Design honesty rules

> [!important] Non-negotiable — inherited from the data contract
> - **Sources & currencies stay visible** beside every external-context value
>   (chips / adjacent columns), never dropped (A-016).
> - **Honest-nulls stay visible** — London Eurostat, Paris IA price/index render
>   as a visible `—`; no cross-source fill (A-016).
> - **IA price index is unitless** — format `0.00`, **never €**; the mixed-
>   currency local price never appears in any visual (A-022).
> - **Comparison deltas are directional** — city-level only, shown with the
>   `[Comparison Caveat]` banner and a directional badge (A-017/A-020).
> - **Blue = historical, amber = current** on every page; **coral is brand-only**.
> - **Status = icon + word**, never colour alone.
> - Each page carries its **caveat footer**; Page 4's source footer (Tab A) and
>   IA caveat footer (Tab B) belong to their tab groups.
