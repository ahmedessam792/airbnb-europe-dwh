---
title: Power BI Desktop — Manual Build Steps
tags:
  - phase-6
  - power-bi
  - runbook
date: 2026-07-05
---

# Manual Build Steps — `AirbnbEuropeDWH.pbix`

Exact click-path for Power BI Desktop (current monthly release). Companions:
[[powerbi/model_relationships|model_relationships]] (what to load/hide/relate),
[[powerbi/dax_measures|dax_measures]] (what to paste),
[[powerbi/dashboard_spec|dashboard_spec]] (what to build per page),
[[powerbi/pbi_toolkit|pbi_toolkit]] (slicer panel, bookmarks, drill-through,
tooltip patterns). Expected time: ~30 min model + ~3 h report pages +
interactions.

> [!warning] Prerequisites
> SQL Server Express running at `localhost\SQLEXPRESS` with `AirbnbEuropeDWH`
> loaded and quality scripts 50–57 all PASS ([[docs/sql_runbook|sql_runbook]]).
> Power BI Desktop installed. Nothing here writes to the database — Power BI
> only reads.

## Step 1 — Options (once, before connecting)

1. Open Power BI Desktop → blank report.
2. **File → Options and settings → Options → Current file → Data Load**:
   - Untick **Autodetect new relationships after data is loaded**.
   - (Optional) untick *Auto date/time* — there is no Date table in this model.
3. OK.

## Step 2 — Connect and select objects

1. **Home → Get data → SQL Server**.
2. Server: `localhost\SQLEXPRESS` · Database: `AirbnbEuropeDWH` ·
   Data connectivity mode: **Import** → OK.
3. If prompted for credentials: **Windows → Use my current credentials** →
   Connect (accept the encryption warning for the local instance).
4. In the Navigator, tick exactly these **14 objects** (all under `gold`):
   `FactListing`, `FactCurrentMarketSampleEur`, `ListingLocationContext`
   (Phase 4G), `DimCity`, `DimRoomType`, `DimHostProfile`, `DimDayType`,
   `DimLocationBand`, `DimDatasetSnapshot`, `DimCurrentSampleSnapshot`,
   `vw_city_context`, `vw_historical_vs_current_city_price_eur`,
   `vw_row_count_audit`, `vw_context_coverage_audit`.
   **Do not tick** `FactCurrentMarketSample`, `vw_listing_location_context`,
   or any other view/table — the EGP sample stays out of the model (A-017)
   and the context view would duplicate FactListing prices.
5. Click **Load** (no Power Query transforms needed — Gold is already clean).

## Step 3 — Relationships (Model view)

1. Switch to **Model view**. Delete any relationship Power BI created on its
   own (there should be none with autodetect off).
2. Create the **12 relationships** by dragging key → key, exactly per the table
   in [[powerbi/model_relationships#Relationships (12 — all single filter direction, no bidirectional)|model_relationships]].
   For each: Cardinality as listed, **Cross-filter direction: Single**,
   *Make this relationship active* ticked.
3. The two view relationships (`DimCity[city]` → `vw_city_context[city]` and
   → `vw_historical_vs_current_city_price_eur[city]`) will be detected as
   **One to one** — keep 1:1 but set cross-filter to **Single** (DimCity
   filters the view).
4. **Phase 4G:** `FactListing[listing_sk]` → `ListingLocationContext[listing_sk]`
   — detected **One to one**; set cross-filter **Single** with FactListing
   filtering the context table (dim slicers then flow DimCity → FactListing →
   context automatically).
5. Verify: `vw_row_count_audit` and `vw_context_coverage_audit` have **no**
   relationship lines; there is **no** line between `FactListing` and
   `FactCurrentMarketSampleEur`, and none between `ListingLocationContext`
   and either current-sample fact.

## Step 4 — Hide columns, set summarization

In Model view, per [[powerbi/model_relationships#Hiding rules|hiding rules]]:

1. Hide every `*_sk` column (all tables, both sides).
2. Hide `FactListing[source_file]`, `[source_row_id]`;
   `FactCurrentMarketSampleEur[source_url_hash]`, `[listing_title_hash]`.
3. Hide the whole tables `DimDatasetSnapshot`, `DimCurrentSampleSnapshot`,
   `vw_row_count_audit`, `vw_context_coverage_audit` (their fields stay
   usable while authoring).
4. **Phase 4G — on `ListingLocationContext` hide:** `listing_sk`,
   `ia_context_nearest_listing_m`, `ia_context_median_price_local_current`,
   `ia_context_price_currency`, `ia_context_radius_m`,
   `ia_context_median_min_nights_current`. The other 10 context columns stay
   visible.
5. Select every numeric column on both facts **and on
   `ListingLocationContext`** → Properties → Advanced →
   **Summarize by: None**.
5. Format the date columns (`scrape_date`, `check_in_date`, `check_out_date`,
   `wiki_fetch_date`) as `yyyy-mm-dd`.

## Step 5 — Measures

1. **Home → Enter data** → leave the single empty column, name the table
   `_Measures` → Load. Hide its placeholder column.
2. Right-click `_Measures` → **New measure**; paste measures **1 → 40 in
   order** from [[powerbi/dax_measures|dax_measures]] (later ones reference
   earlier ones; 30–40 are the Phase 4G `Location Context (Current IA)`
   folder).
3. After each: set **Format string**, **Display folder**, **Description**
   (Properties pane) exactly as listed there.
4. Sanity: drop `[Historical Listing Count]` on a blank canvas card —
   must read **51,707**. Delete the test card.

## Step 6 — Field parameter

1. Open **Report view → Modeling → New parameter → Fields**.
2. Name `Price metric`; add in order: `Historical Median Total Price €`,
   `Historical Median Price/Night €`, `Historical Median Price/Guest €`,
   `Historical Median Price/Guest/Night €`, `Historical Avg Satisfaction`.
3. Tick *Add slicer to this page* while Page 2 is active (or move the slicer
   there afterwards).

## Step 7 — Theme

Review [[powerbi/design_system|design_system]] first — it is the source of truth
for the visual tokens (colours, typography, cards, layout, logo rules) that
`theme.json` implements.

1. **View → Themes → Browse for themes** → select `powerbi/theme.json`.
2. Confirm data colors: color 1 blue `#2A78D6` (historical), color 2 amber
   `#EDA100` (current sample), color 3 slate `#6B7A8F` (context). These
   assignments are semantic — see
   [[powerbi/dashboard_spec#Global conventions|global conventions]].
3. **Header logo:** while building each page's header band, **Insert → Image**
   → the Airbnb logo, ~24 px, header-left, one instance per page. Coral
   `#FF5A5F` stays **inside the glyph only** — never add it to the theme data
   colors or any series/KPI/conditional format. Add the trademark/education
   disclaimer somewhere in the report (e.g. the audit-page footer).
4. **Page titles are manual text boxes** (no theme text class exists for them):
   **20 px Segoe UI Semibold, color `#1A1A1A`**, placed in the 64 px header band
   per [[powerbi/design_system|design_system]] §4/§15.

## Step 8 — Build the pages

Build in this order (each page fully specified in
[[powerbi/dashboard_spec|dashboard_spec]]):

1. **Page 2 · Historical Airbnb Market** — largest page; building it first
   settles the layout rhythm. Wire the outlier toggle: slicer on
   `FactListing[is_price_outlier_global]`, relabel values via slicer header
   "Include outliers". Place all Page 2 slicers loose for now — Step 9 moves
   them into the collapsible panel.
2. **Page 3 · Current EUR Market Sample** — provenance cards read the hidden
   `DimCurrentSampleSnapshot`; add a visual-level filter
   `sample_version = "Phase 4D EUR full"` on each card so the EGP snapshot row
   (sk=1) never bleeds in.
3. **Page 4 · City Context & Enrichment** — **one page, two internal tabs**
   (pattern: [[powerbi/pbi_toolkit#8. Internal tab pattern (bookmark subpages)|toolkit §8]];
   layout: [[powerbi/dashboard_spec#Page 4 · City Context & Enrichment|dashboard_spec Page 4]]).
   - **Tab 1 — Economy & Tourism:** slim `vw_city_context` table + callout,
     then the four bars (population, density, Eurostat nights, WB arrivals),
     then the **source footer**. Leave London/Paris blanks visible. Group all
     of these as `grp_EconomyTourism`.
   - **Tab 2 — Location Context (Phase 4G):** 4 KPI cards
     (`[IA Context Coverage %]`, `[IA Context Avg Superhost Share]`,
     `[IA Context Avg Entire Home Share]`, `[IA Context Median Price Index]`),
     scatter (`[IA Context Median Price Index]` × `[Historical Median
     Price/Night €]`), `[IA Context Median Rating]` by-city bar, optional
     supporting bar, and the **IA Context Caveat footer** bound to
     `[IA Context Caveat]`. Group as `grp_LocationContext`.
   - Add the header **tab pill** (two buttons) and build
     `BM_Page4_EconomyTourism` / `BM_Page4_LocationContext` with
     **Selected-visuals** scope + **Data unticked** (§8). Default: Economy &
     Tourism visible, Location Context hidden.
4. **Page 5 · Historical vs Current EUR Comparison** — add the caveat banner
   (card bound to `[Comparison Caveat]`) **before** any other visual. City
   slicer only.
5. **Page 1 · Executive Overview** — reuses measures already proven on 2/3/5.
6. **Page 6 · Data Quality / Audit** — status cards + `vw_row_count_audit`
   table; conditional formatting: green `#0CA30C` / red `#D03B3B`, icon + word.
   **Phase 4G:** add the context-audit row — 3 cards (`[IA Context Rows OK]`,
   `[IA Context Insufficient Rows]`, `[IA Context Coverage %]`), the
   city × coverage-status matrix (via the relationship), the
   `vw_context_coverage_audit` table beside it (numbers must match — that IS
   the 1:1 relationship check), and the audit note text from the spec.
7. **Page 7 · City Detail** — configure as a drill-through page
   ([[powerbi/pbi_toolkit#4. Drill-through (City Detail)|toolkit §4]]):
   1. With the page open, in the **Visualizations pane → Drill through**
      bucket, drag **`DimCity[city]`** into *Add drill-through fields here*.
   2. Set **Keep all filters = On** (recommended — the drilled city arrives
      with the source page's panel filters, so the detail matches what the
      user was looking at).
   3. Power BI auto-adds the **Back button** top-left — keep it (style
      `#52514E`).
   4. Right-click the page tab → **Hide page**.
   5. **Test now:** on Page 2, right-click any city bar → *Drill through →
      City Detail*; verify the page filters to that city; Ctrl+Click the Back
      button to return.
   6. **Phase 4G:** add Row 4 "IA location context" per the spec — 6 context
      KPI cards, top-5 `ia_context_neighbourhood` bar (Top N filter), the
      compact availability/min-nights table, and the City-Detail note text.
8. **Slicer sync**: select the City slicer on Page 1 → **View → Sync slicers**
   → tick Sync+Visible for Pages 1–5 only.
9. **Page navigator**: Insert → Buttons → Navigator → Page navigator on the
   header band of each visible page; exclude hidden Page 7.
10. Add each page's **caveat footer** text box (muted `#52514E`, 9 pt) with the
    exact text from the spec.

## Step 9 — Collapsible slicer panel + bookmarks (Pages 1–5)

Full pattern: [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1–2]].
Per page (slicer contents per the toolkit table — Page 2 gets the full set;
Pages 1/3/4/5 City only):

> [!note] Page 4 carries two bookmark families
> Page 4 has **both** the slicer-panel bookmarks (`BM_SlicerPanel_Open/Close_P4`)
> **and** the internal-tab bookmarks (`BM_Page4_EconomyTourism` /
> `BM_Page4_LocationContext`, [[powerbi/pbi_toolkit#8. Internal tab pattern (bookmark subpages)|toolkit §8]]).
> Give **every** one **Selected-visuals** scope and **Data unticked** so the
> panel bookmarks touch only `grp_SlicerPanel` and the tab bookmarks touch only
> `grp_EconomyTourism` / `grp_LocationContext` (+ tab buttons) — the two
> families must never disturb each other.

1. **Insert → Shapes → Rectangle**: x 0, y 60, width 240, height 624; fill
   `#FCFCFB`, right border `#E1E0D9`. Drag the page's slicers onto it
   (vertical list style, 8 px gaps). Add a close button: **Insert → Buttons →
   Blank**, text "✕", top-right of the rectangle.
2. **View → Selection**: Ctrl-click the rectangle + slicers + ✕ button →
   right-click → **Group**; rename the group `grp_SlicerPanel`.
3. Panel visible → **View → Bookmarks → Add** → rename
   `BM_SlicerPanel_Open_P<n>` (e.g. `BM_SlicerPanel_Open_P2`).
4. Hide `grp_SlicerPanel` (eye icon in Selection pane) → **Add** →
   `BM_SlicerPanel_Close_P<n>`.
5. On **both** bookmarks: right-click → **untick Data**, keep *Display* and
   *Current page* ticked. (This is what preserves slicer selections across
   open/close — do not skip it.)
6. Header band: **Insert → Buttons → Blank**, text "☰" (or the Filter icon),
   left of the page title → **Action: Bookmark → `BM_SlicerPanel_Open_P<n>`**.
   ✕ button → **Action: Bookmark → `BM_SlicerPanel_Close_P<n>`**.
7. Leave the page with the panel **hidden** (closed is the default state).
8. Test with Ctrl+Click: ☰ opens, ✕ closes, a City selection made while open
   still filters after closing.

> [!warning] Sync after moving slicers
> Moving the City slicer into the panel does not break sync, but re-check
> **View → Sync slicers** afterwards: City synced+visible on Pages 1–5 only.

## Step 10 — Tooltip page (TT City Tooltip)

Spec: [[powerbi/dashboard_spec#Tooltip page · TT City Tooltip (hidden)|dashboard_spec]] ·
pattern: [[powerbi/pbi_toolkit#5. Tooltip page (city hover card)|toolkit §5]].

1. New page → rename `TT City Tooltip`.
2. Format pane (no visual selected) → **Page information → Allow use as
   tooltip: On**; **Canvas settings → Type: Tooltip** (320 × 240).
3. Build the card grid from the spec: the four measures, then the GDP and
   price-signal lines from `vw_city_context` (text columns on cards with the
   **First** aggregate), then the Phase 4G area-context line
   (`[IA Context Median Rating]` · `[IA Context Median Price Index]`), then
   the 7 pt footnote (which now ends *"Area context = current IA market near
   this location, not this listing"*).
4. Right-click the page tab → **Hide page**.
5. Attach: on Pages 1, 3, 5, select each city-grain visual (map, city bars,
   scatter) → **Format → General → Tooltips → Type: Report page → Page:
   TT City Tooltip**.
6. Test: hover a city bar — card shows that city's numbers **with** source
   and currency labels.

## Step 11 — Smoke checklist (acceptance test)

With **no slicer selections**:

- [ ] Page 1 cards: **51,707** · **10** · plausible medians · **2,752** ·
      scrape date **2026-07-04**.
- [ ] Page 2: weekend vs weekday bars differ modestly; outlier toggle removes
      771 rows when excluded.
- [ ] Page 3: every city shows ~261–285 sample rows; medians match
      [[docs/airbnb_current_price_sample_eur|the EUR sample doc]] (Amsterdam
      ~€152, Athens ~€74…).
- [ ] Page 4: London Eurostat bars blank; Paris price signal shows source
      `airbnb_playwright_eur_2026-07-04`, currency `EUR`; London GDP shows
      `World Bank country 2021`, `USD`.
- [ ] Page 4 tabs: **Economy & Tourism** shows on open; clicking **Location
      Context** swaps to the IA visuals (source footer → IA caveat footer) and
      restyles the tab buttons; a City selection **survives** the tab switch;
      switching tabs does **not** open/close the slicer panel (and ☰/✕ do not
      change the active tab). One ~24 px Airbnb logo in the header; no coral on
      any series/KPI.
- [ ] Page 5: caveat banner visible; diff table sensible; no room-type slicer
      anywhere on the page.
- [ ] Page 6: `Fact Listing Rows OK` = PASS · Real Sum Min/Max = **34.78 /
      18,545.45** · `Current EUR Rows OK` = PASS · `Current Cities OK` = PASS ·
      `Audit Status` = PASS.
- [ ] Right-click Amsterdam on Page 1 map → Drill through → City Detail works,
      back button returns.
- [ ] City slicer on Page 1 changes Pages 2–5 (sync) but not Page 6.
- [ ] On each of Pages 1–5: ☰ opens the slicer panel, ✕ closes it, and a City
      selection survives the close (bookmarks have Data unticked).
- [ ] Hover a city bar on Pages 1/3/5: `TT City Tooltip` appears and shows
      GDP + price-signal values **with** their source/currency labels.
- [ ] Page navigator shows only the 6 visible pages (City Detail and
      TT City Tooltip hidden).

**Phase 4G — location-context checks:**

- [ ] `ListingLocationContext` loads **51,707** rows; `[IA Context Rows OK]`
      card = PASS.
- [ ] `[IA Context Coverage %]` ≈ **99.7%**; `[IA Context Insufficient Rows]`
      = **172**.
- [ ] Page 6 audit matrix shows only ok_300m / ok_500m / ok_1000m /
      insufficient_neighbors and its numbers **match the
      `vw_context_coverage_audit` table** (this proves the 1:1 relationship).
- [ ] Select Paris in the City slicer: `[IA Context Median Price Index]` and
      `[IA Context Above-City-Price Share]` go blank; rating/superhost/
      amenity context stays populated.
- [ ] Price-index values are positive; **no visual anywhere** shows
      `ia_context_median_price_local_current` or `ia_context_price_currency`,
      and nothing formats the index as €.
- [ ] The synced City slicer filters the Page 4 Row-4 context visuals; ☰/✕
      panel bookmarks still toggle with selections surviving.
- [ ] Drill-through to City Detail shows the Row-4 context strip for the
      drilled city; Back returns.
- [ ] Tooltip still fits with the added area-context line.

## Step 12 — Save and export

1. **File → Save as** → `powerbi/AirbnbEuropeDWH.pbix` (inside the repo).
2. Optional for the README: **File → Export → Export to PDF**, and per-page
   screenshots (Win+Shift+S) saved to `docs/img/powerbi/` —
   `page1_executive.png` … `page6_audit.png`.
3. Whether the PBIX is committed is decided at the Phase 6 gate
   (recommendation: commit — it opens standalone for reviewers).

> [!failure] If a smoke check fails
> Do not patch numbers in Power BI. Re-run the SQL quality scripts
> ([[docs/sql_runbook#Step 3 — Quality checks (run, scan for FAIL)|runbook Step 3]])
> to locate the layer at fault, fix upstream, then **Home → Refresh** in
> Desktop. The model must mirror Gold exactly.
