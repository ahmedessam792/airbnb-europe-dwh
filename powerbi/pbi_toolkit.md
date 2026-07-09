---
title: Power BI Toolkit — Reusable Interaction Patterns
tags:
  - phase-6
  - power-bi
  - toolkit
date: 2026-07-05
---

# Power BI Toolkit

Reusable how-to patterns for this report: slicer panel, bookmarks, navigation,
drill-through, tooltip pages, measure organization, theme/layout. Page-specific
placement lives in [[powerbi/dashboard_spec|dashboard_spec]]; the end-to-end
build sequence in [[powerbi/manual_build_steps|manual_build_steps]].

## 1. Collapsible slicer panel

One pattern, applied per visible page (Pages 1–5; the audit page needs no
slicers):

- A **panel group** parked on the left edge: a rectangle (240 px wide, full
  canvas height below the header, fill `#FCFCFB`, hairline right border
  `#E1E0D9`), the page's slicers stacked on it (vertical list style, 8 px
  gaps), and an **X close button** top-right of the panel.
- A **filter button** (hamburger/filter icon, `#52514E`) in the header band
  that opens the panel.
- Two bookmarks per page toggle the panel (naming in §2). Buttons get their
  **Action → Type: Bookmark** pointing at the right one.

Build recipe (per page):

1. Insert the rectangle; drag the page's slicers onto it; add the X button
   (Insert → Buttons → Blank, text "✕").
2. **View → Selection pane**: group the rectangle + slicers + X button
   (Ctrl-click → right-click → *Group*), rename the group `grp_SlicerPanel`.
3. With the panel **visible**: View → Bookmarks → Add → rename
   `BM_SlicerPanel_Open_P<n>`.
4. Hide `grp_SlicerPanel` in the Selection pane (eye icon) → Add bookmark →
   `BM_SlicerPanel_Close_P<n>`.
5. **On both bookmarks**: right-click → untick **Data**, keep **Display** and
   **Current page** ticked. Unticking Data is what makes the bookmark toggle
   *only* visibility — slicer selections survive open/close.
6. Wire the header filter button → `BM_SlicerPanel_Open_P<n>`; the X button →
   `BM_SlicerPanel_Close_P<n>`. (Ctrl+Click follows actions in Desktop.)
7. Default state: panel **closed** (page saved on the Close bookmark).

Slicer content per page (only dimensions that honestly filter that page):

| Page | Slicers in panel |
|---|---|
| 1 Executive Overview | City |
| 2 Historical Market | City · Room Type · Day Type · Price Band (`FactListing[price_band]`) · Distance Band (`DimLocationBand[dist_band]`) · Host Type (`DimHostProfile[profile_label]`) · Include outliers toggle |
| 3 Current EUR Sample | City |
| 4 City Context | City |
| 5 Comparison | City **only** — never Room Type / Day Type (A-017; the current sample has no usable room type and no day type) |

> [!warning] The panel is display-only convenience
> The City slicer stays **synced** across Pages 1–5 (View → Sync slicers)
> regardless of which page's panel it sits on. Page 2's extra slicers are
> page-local — do not sync them onto pages where the dimension doesn't apply
> to both facts.

## 2. Bookmark naming convention

`BM_<Feature>_<State>_P<page#>` — sortable, self-describing, one feature per
bookmark:

| Bookmark | Purpose |
|---|---|
| `BM_SlicerPanel_Open_P1` … `_P5` | show `grp_SlicerPanel` on that page |
| `BM_SlicerPanel_Close_P1` … `_P5` | hide it |
| `BM_Page4_EconomyTourism` | show `grp_EconomyTourism`, hide `grp_LocationContext` (Page 4 tab) |
| `BM_Page4_LocationContext` | show `grp_LocationContext`, hide `grp_EconomyTourism` (Page 4 tab) |

A second, display-only bookmark family — `BM_<Page>_<TabState>` — drives
**internal tabs** (see §8). It follows the same discipline as the panel
bookmarks.

Rules: bookmarks are used **only** for visibility/navigation in this report —
the slicer panel (`BM_SlicerPanel_*`) and internal tab states
(`BM_Page4_*`). There are still **no data-state bookmarks** (slicer state must
always be user-controlled and visible); every bookmark has **Data unticked**
and uses **Selected-visuals** scope so it touches only its own group; groups in
the Selection pane carry the `grp_` prefix so the bookmark's scope is obvious.

## 3. Navigation buttons

- **Insert → Buttons → Navigator → Page navigator** on the header band of
  every visible page.
- Hidden pages (City Detail, the tooltip page) are excluded automatically —
  verify under Format → Pages → *Show hidden pages* = Off.
- Style: text-only, `#52514E`, selected state `#2A78D6`; no per-page manual
  buttons (the navigator stays correct if pages are renamed).

## 4. Drill-through (City Detail)

Target page: **Page 7 · City Detail** ([[powerbi/dashboard_spec#Page 7 · City Detail (hidden — drill-through)|spec]]).

1. On the City Detail page, open the **Build/Visualizations pane → Drill
   through** bucket and drag **`DimCity[city]`** into *Add drill-through
   fields here*.
2. Keep **Keep all filters = On** — recommended: the drilled city arrives
   *with* whatever panel filters the source page had, so the detail matches
   what the user was looking at. (The comparison caveat still applies — the
   page shows both facts side by side, city-level only.)
3. Power BI auto-adds a **Back button** top-left when the drill-through field
   is set; keep it, style `#52514E`.
4. Right-click the page tab → **Hide page**.
5. **Test:** on Page 1, right-click the Amsterdam bubble (or any city bar on
   Pages 2/3/5) → *Drill through → City Detail*; verify the title shows
   Amsterdam and every KPI reflects one city; Ctrl+Click Back returns.

## 5. Tooltip page (city hover card)

Target: **Page TT · City Tooltip** ([[powerbi/dashboard_spec#Tooltip page · TT City Tooltip (hidden)|spec]]).

1. New page, rename `TT City Tooltip`. Format pane → **Page information →
   Allow use as tooltip = On**; **Canvas settings → Type: Tooltip**
   (320 × 240 default — keep it).
2. Build the card grid from the spec (measures + `vw_city_context` label
   columns; for text columns on cards use the **First** aggregate — with the
   tooltip filtered to one city, First is exact).
3. Hide the page.
4. Attach to source visuals (city bars/map/scatter on Pages 1, 3, 5): select
   visual → Format → **General → Tooltips → Type: Report page → Page: TT City
   Tooltip**.
5. Test: hover any city bar — the card must show the labeled GDP source and
   price-signal source, not bare numbers.

> [!note] Tooltips are part of the honesty layer
> The hover card always carries `_source` / `_currency` labels next to values,
> and states the price definition. Never attach the tooltip to a visual whose
> axis isn't city — the First-aggregate labels are only exact at city grain.

## 6. Measure table organization

- All measures in the disconnected **`_Measures`** table (Enter-Data, hidden
  placeholder column) — see [[powerbi/dax_measures|dax_measures]].
- Display folders: `Historical Pricing` · `Historical Quality` · `Weekday vs
  Weekend` · `Current Sample (EUR)` · `Comparison (Directional)` · `Data
  Quality & Audit`.
- Every measure has a **format string** and a **description**; comparison
  measures embed their caveat in the description so it surfaces as a field
  tooltip.
- Order matters when pasting: 1 → 29 (dependents last).

## 7. Theme & layout guidelines

> [!info] Tokens live in the design system
> [[powerbi/design_system|design_system]] is the source of truth for all visual
> tokens and reusable styling (colours, typography, cards, chart/table styles,
> logo rules). `theme.json` implements it; the notes below are the working
> summary.

- Theme: `powerbi/theme.json` — canvas `#F9F9F7`, visuals `#FCFCFB`, hairline
  borders `#E1E0D9`, radius 6, no shadows; Segoe UI.
- Semantic series colors, fixed on every page: **blue `#2A78D6` = historical
  Kaggle 2021**, **amber `#EDA100` = current EUR sample**. Diverging
  formatting uses blue↔red with neutral `#F0EFEC`; status green `#0CA30C` /
  red `#D03B3B` always with icon + word.
- Amber/teal/pink series always show direct data labels (contrast relief on
  the light canvas).
- Canvas 1280 × 720; 12-column grid (~106 px/col); header band 60 px; caveat
  footer 36 px on every page.
- **Header logo (updated):** one small Airbnb logo/icon (~24 px, header-left,
  single instance) is allowed as a brand cue — Insert → Image, embedded. Coral
  `#FF5A5F` may appear **only inside that glyph**; it must never be a
  data-series color, KPI accent, or conditional-format color (those stay blue
  historical / amber current, status green/red). No logo repetition on
  individual visuals. Include a trademark/education disclaimer in the report
  (*"Airbnb® is a trademark of Airbnb, Inc.; independent educational project,
  not affiliated with Airbnb."*).

## 8. Internal tab pattern (bookmark subpages)

Simulated subpages **inside one report page** — used on Page 4 (*City Context &
Enrichment*) to hold two stories (Economy & Tourism, Location Context) without
adding a visible page. The two content sets share the header and slicer panel
and never appear on-screen together.

Building blocks:

- **Content groups** (Selection pane → group → `grp_` prefix): one per tab,
  e.g. `grp_EconomyTourism`, `grp_LocationContext`. Each group owns **its own
  footer** so the footer hides with its tab. They occupy the **same body
  region** (only one is visible at a time; overlap in edit mode is expected —
  toggle with the eye icons).
- **Tab pill** (header): two Blank buttons, each **Action → Bookmark** → its
  tab bookmark. Selected = blue `#2A78D6` fill / white Semibold text;
  unselected = `#FCFCFB` / `#52514E` / hairline `#E1E0D9`. (Selected state also
  uses Semibold so it reads active without relying on color alone.)
- **Tab bookmarks** `BM_<Page>_<TabState>` (§2): each shows its group + hides
  the other + sets the two button styles.

Build recipe (per page):

1. Lay out both tab states in their final positions; **group** each set and
   rename `grp_<TabName>`. Keep the header (☰, logo, title, tab buttons,
   navigator) and `grp_SlicerPanel` **outside** both content groups.
2. Show tab 1's group, hide tab 2's; style tab-1 button selected, tab-2
   unselected. **View → Bookmarks → Add** → rename `BM_<Page>_<Tab1>`.
3. With that bookmark selected, Ctrl-click **only** the two content groups +
   the two tab buttons → right-click the bookmark → **Selected visuals**;
   right-click → **untick Data**; **Update**.
4. Flip visibility + button styles → **Add** → `BM_<Page>_<Tab2>` → same
   **Selected visuals** + **Data unticked** → **Update**.
5. Wire each tab button's Action to its bookmark.
6. **Default state:** leave the page on tab 1 with the slicer panel closed,
   then Save (there is no "run bookmark on page load" — the saved visibility
   *is* the default).

> [!warning] Keep tab and panel bookmarks independent
> Both the tab bookmarks and the `BM_SlicerPanel_*` bookmarks live on the same
> page. **Every** bookmark must use **Selected-visuals** scope: tab bookmarks
> select only the content groups + tab buttons; panel bookmarks select only
> `grp_SlicerPanel` (+ ☰/✕). With **Data unticked** on all four, switching tabs
> never opens/closes the panel, opening the panel never changes tabs, and a
> City selection survives every toggle. New visuals land ungrouped and
> visible — add them to the right group and **re-Update both tab bookmarks**.
