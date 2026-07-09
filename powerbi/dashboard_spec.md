---
title: Power BI Dashboard Spec — 7 Pages + City Tool
tags:
  - phase-6
  - power-bi
  - dashboard-spec
date: 2026-07-05
---

# Dashboard Spec — `AirbnbEuropeDWH.pbix`

Eight pages (6 visible + hidden City Detail drill-through + hidden city
tooltip page). Canvas **1280 × 720**, 16:9,
12-column mental grid (1 col ≈ 106 px). Measures from
[[powerbi/dax_measures|dax_measures]]; model from
[[powerbi/model_relationships|model_relationships]]; theme
`powerbi/theme.json`; build order in [[powerbi/manual_build_steps|manual_build_steps]].

Visual language and design tokens (colours, typography, cards, chart/table
styles, layout, logo rules) are governed by
[[powerbi/design_system|design_system]] — this spec covers page *content*.

## Global conventions

- **Header band** (full width, 60 px): filter button (☰, opens the slicer
  panel) + small Airbnb logo (~24 px, one instance) + page title left;
  page-navigator buttons right (Pages 1–6).
- **Collapsible slicer panel** on every visible page except the audit page:
  240 px left overlay, opened/closed by bookmarks
  (`BM_SlicerPanel_Open_P<n>` / `BM_SlicerPanel_Close_P<n>`, Data unticked so
  selections survive). Per-page slicer contents and the exact build recipe:
  [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1–2]]. Default
  state: closed.
- **Caveat footer strip** (full width, 36 px, muted text on every page): the
  page-specific honesty note listed per page below.
- **Series colors are semantic and fixed**: Historical/Kaggle 2021 = blue
  `#2A78D6` (theme color 1); Current EUR sample = amber `#EDA100` (theme
  color 3). Never swap them between pages. Context/other series take the next
  theme colors in order.
- **Direct data labels ON** for any amber, teal, or pink series (theme colors
  2/3/7 sit below 3:1 contrast on the light canvas — labels are the relief).
- **Tooltips**: every visual showing a price gets a tooltip note stating the
  price definition in play (e.g. *"realSum = EUR total, 2 guests/2 nights"*).
- **Slicer sync**: the City slicer is synced across Pages 1–5 (not the audit
  page) even though it lives inside each page's panel. Room-type / day-type /
  band / host slicers are page-local (Page 2 only).
- **City hover tooltip**: city-grain visuals on Pages 1, 3, and 5 use the
  hidden `TT City Tooltip` report-page tooltip (spec below,
  [[powerbi/pbi_toolkit#5. Tooltip page (city hover card)|toolkit §5]]).
- **Header brand cue (updated):** a single small Airbnb logo/icon (~24 px,
  header-left, one instance only) is allowed as a brand cue. Coral `#FF5A5F`
  is permitted **only inside the logo glyph** — never as a data-series color,
  KPI accent, or conditional-format color. Data colors stay blue = historical,
  amber = current sample. A trademark/education disclaimer must appear in the
  report (e.g. *"Airbnb® is a trademark of Airbnb, Inc.; independent
  educational project, not affiliated with Airbnb."*). No logo repetition on
  individual visuals.

---

## Page 1 · Executive Overview

**Business question:** What does the European Airbnb market look like — 2021
baseline and current EUR sample — at a glance?

| Zone (12-col grid) | Visual | Fields / measures |
|---|---|---|
| Row 1 (cols 1–12, h 110) | 5 KPI cards | `[Historical Listing Count]` · `[Historical City Count]` · `[Historical Median Price/Night €]` · `[Current EUR Median Price/Night]` · `[Current EUR Sample Count]` + `[Current EUR Scrape Date]` as sub-label |
| Row 2 left (cols 1–5) | Map (bubble) | Location = `DimCity[city_lat]` / `DimCity[city_lng]`, legend = `DimCity[city]`, size = `[Historical Listing Count]` |
| Row 2 right (cols 6–12) | Clustered bar — *Median €/night by city, 2021 vs current sample* | Axis `DimCity[city]`; values `[Historical Median Price/Night €]` (blue), `[Current EUR Median Price/Night]` (amber, data labels on); sorted by historical median desc |
| Row 3 (cols 1–12) | Table — compact directional signal | `DimCity[city]`, `[Historical Median Price/Night €]`, `[Current EUR Median Price/Night]`, `[Current vs Hist Median Diff €]` with arrow icons |
| Left overlay (collapsible) | Slicer panel — **City** | build per [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]]; opens via header ☰ button |

Tooltip: map and clustered bar use `TT City Tooltip`.

```text
+------------------------- header: Executive Overview ---------------------+
| 51,707 | 10 cities | hist med €/n | curr med €/n | 2,752 @ 2026-07-04    |
+--------------------+------------------------------------------------------+
|  city bubble map   |  clustered bar: median €/night by city (2021 vs now) |
|  (cols 1-5)        |  (cols 6-12)                                          |
+--------------------+------------------------------------------------------+
|  table: city · hist median · current median · diff € (arrows)            |
+---------------------------- caveat footer -------------------------------+
(☰ opens the 240px City slicer panel as a left overlay)
```

**Caveat footer:** *Historical = Kaggle 2021 EUR. Current = Airbnb EUR sample
(2026-07-04), city-level directional only — no listing matching. See Page 5
for the caveated comparison.*

> [!note] The diff column here is intentionally € only, with arrows — the %
> measure stays on Pages 5/7 next to the full caveat banner.

---

## Page 2 · Historical Airbnb Market

**Business question:** What drove 2021 prices — city, room type, weekday vs
weekend, host profile, location?

| Zone | Visual | Fields / measures |
|---|---|---|
| Left overlay (collapsible) | Slicer panel — **City · Room Type · Day Type · Price Band (`FactListing[price_band]`) · Distance Band (`DimLocationBand[dist_band]`) · Host Type (`DimHostProfile[profile_label]`) · Include-outliers toggle (`FactListing[is_price_outlier_global]`)** | [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]]; all page-local except City (synced) |
| Row 1 (cols 9–12) | **Price metric** field-parameter slicer (single-select, stays on-canvas — it switches the view, it does not filter) | switches the 4 price definitions + satisfaction |
| Row 2 left (cols 1–6) | Bar — *Selected metric by city* | Axis `DimCity[city]`; value = field parameter |
| Row 2 right (cols 7–12) | Clustered column — *Weekday vs weekend by city* | Axis `DimCity[city]`; values `[Median Price/Night Weekday €]`, `[Median Price/Night Weekend €]`; tooltip `[Weekend Premium %]` |
| Row 3 left (cols 1–4) | Bar — *Selected metric by room type* | Axis `DimRoomType[room_type]` |
| Row 3 mid (cols 5–8) | Column — *Listing count by price band* | Axis `FactListing[price_band]`, value `[Historical Listing Count]` |
| Row 3 right (cols 9–12) | Scatter — *Price vs satisfaction (city level)* | X `[Historical Median Price/Night €]`, Y `[Historical Avg Satisfaction]`, details `DimCity[city]`, size `[Historical Listing Count]` |
| Row 4 left (cols 1–6) | Matrix heat — *Median €/night by dist band × metro band* | Rows `DimLocationBand[dist_band]`, cols `DimLocationBand[metro_band]`, value `[Historical Median Price/Night €]`, background sequential blue |
| Row 4 right (cols 7–12) | Bar — *Median €/night by host profile* | Axis `DimHostProfile[profile_label]` |

**Caveat footer:** *Kaggle 2021 EUR snapshot — no dates, no temporal analysis
(A-003). Outliers flagged, never removed (A-006); toggle includes/excludes the
771 flagged rows. Averages are outlier-sensitive — headline uses medians.*

---

## Page 3 · Current EUR Market Sample

**Business question:** What does the current Airbnb EUR sample show per city,
and exactly how was it collected?

| Zone | Visual | Fields / measures |
|---|---|---|
| Row 1 (cols 1–12) | 5 provenance cards | `[Current EUR Scrape Date]` · stay window (from hidden `DimCurrentSampleSnapshot[check_in_date]`/`[check_out_date]`, filtered `sample_version` = "Phase 4D EUR full") · `DimCurrentSampleSnapshot[guests]` & `[nights]` ("2 guests · 2 nights") · `DimCurrentSampleSnapshot[natural_site_page_ceiling]` ("≤15 pages/city") · `[Current EUR Sample Count]` |
| Row 2 left (cols 1–7) | Bar — *Median displayed €/night by city* (amber, data labels on) | Axis `DimCity[city]`, value `[Current EUR Median Price/Night]`; tooltip `[Current EUR Avg Price/Night]` |
| Row 2 right (cols 8–12) | Bar — *Sample size by city* | Axis `DimCity[city]`, value `[Current EUR Sample Count]` (expected ~261–285/city) |
| Row 3 (cols 1–12) | Text panel — collection method | Playwright + BeautifulSoup, display currency forced EUR, headed single-pass, no login/evasion; dedup on `source_url_hash`; room_type ≈ all `unknown` — search results don't expose it reliably (A-014), so **no room-type analysis on this sample** |
| Left overlay (collapsible) | Slicer panel — **City** | [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]] |

Tooltip: the median-€/night bar uses `TT City Tooltip`.

```text
+--------------------- header: Current EUR Market Sample -------------------+
| scraped 2026-07-04 | stay 08-03→08-05 | 2 gst · 2 nts | ≤15 pages | 2,752 |
+---------------------------------------+------------------------------------+
| bar: median displayed €/night by city | bar: sample size by city           |
+---------------------------------------+------------------------------------+
| text: how this sample was collected (method, dedup, room_type note)       |
+----------------------------- caveat footer -------------------------------+
(☰ opens the City slicer panel as a left overlay)
```

**Caveat footer:** *Sample-based: displayed search prices, one future stay
window, first ≤15 result pages per city (ranking bias). Not bookings, not the
full market — a directional current-market signal (A-014, A-017).*

---

## Page 4 · City Context & Enrichment

**Business question:** How do the 10 cities differ in economic, tourism, and
size context — with every value's source and unit visible?

> [!important] One page, two internal tabs (not two report pages)
> Page 4 stays a **single report page** named *City Context & Enrichment*. Its
> content is split across **two bookmark-driven internal tabs** that share the
> header and slicer panel — the macro context and the Phase 4G location context
> are different grains with different caveats, so they never sit on-screen at
> once. Pattern: [[powerbi/pbi_toolkit#8. Internal tab pattern (bookmark subpages)|toolkit §8]].
>
> - **Tab selector** (header pill, two buttons): *Economy & Tourism* ‖
>   *Location Context*. Selected = blue `#2A78D6` fill / white Semibold text;
>   unselected = `#FCFCFB` / `#52514E` / hairline `#E1E0D9` border.
> - **Selection-pane groups:** `grp_EconomyTourism`, `grp_LocationContext`
>   (content), `grp_SlicerPanel` (the City panel).
> - **Bookmarks** (all **Selected-visuals** scope, **Data unticked**):
>   `BM_Page4_EconomyTourism`, `BM_Page4_LocationContext`,
>   `BM_SlicerPanel_Open_P4`, `BM_SlicerPanel_Close_P4`. Tab bookmarks must not
>   touch the panel; panel bookmarks must not touch the tabs.
> - **Default on save:** Economy & Tourism visible, Location Context hidden,
>   slicer panel closed.

### Tab 1 · Economy & Tourism — `grp_EconomyTourism`

| Zone | Visual | Fields / measures |
|---|---|---|
| Row 1 left (cols 1–7) | Slim table — *labeled context from `vw_city_context`* | `city`, `gdp_per_capita_display_value` + `_source` + `_currency`, `current_price_signal_value` + `_source` + `_currency` — source/currency **directly beside** their value; conditional icon on non-primary sources. (Population/density are **bars**, not table columns.) |
| Row 1 right (cols 8–12) | Callout text panel | London GDP = World Bank **USD country** fallback (A-004) · Paris price signal = our own **EUR sample** median, labeled `airbnb_playwright_eur_2026-07-04` (A-013/A-016) · units differ across sources — never compare EUR/inhabitant with USD/capita directly |
| Row 2 (cols 1–3) | Bar — *Wikidata population (city-proper)* | `vw_city_context[city]`, `[wiki_city_population]` |
| Row 2 (cols 4–6) | Bar — *Wikidata density /km²* | `[wiki_population_density]`; tooltip `[wiki_city_area_km2]`, `[wiki_data_qid]`, `[wiki_fetch_date]` |
| Row 2 (cols 7–9) | Bar — *Eurostat tourism nights 2021* | `DimCity[city]`, `DimCity[eurostat_tourism_nights_2021]` — London renders blank: **honest gap, keep it visible** |
| Row 2 (cols 10–12) | Bar — *World Bank tourism arrivals 2019 (country)* | `DimCity[country]`, `DimCity[wb_tourism_arrivals_2019]` |
| Footer (full width) | **Source footer** (member of this group) | *OSM (fetched 2026-07-03) · Eurostat 2021 · World Bank 2021/2019 · Inside Airbnb current (local currency — A-011) · Wikidata city-proper "today" (A-018). Fetch dates from DimDatasetSnapshot.* |

### Tab 2 · Location Context (current Inside Airbnb, Phase 4G) — `grp_LocationContext`

| Zone | Visual | Fields / measures |
|---|---|---|
| Row 1 (cols 1–12) | 4 KPI cards | `[IA Context Coverage %]` · `[IA Context Avg Superhost Share]` · `[IA Context Avg Entire Home Share]` · `[IA Context Median Price Index]` (unitless, format `0.00` — **never €**) |
| Row 2 left (cols 1–7) | Scatter — *2021 median €/night vs current neighborhood price index* | X `[IA Context Median Price Index]`, Y `[Historical Median Price/Night €]`, details `DimCity[city]`, size `[Historical Listing Count]` — Paris blank stays visible |
| Row 2 right (cols 8–12) | Bar — *IA Context Median Rating by city* | Axis `DimCity[city]`, value `[IA Context Median Rating]` |
| Row 3 (cols 1–12) | *Optional* supporting bar — only if it improves the design | `[IA Context Above-City-Price Share]` by `DimCity[city]`, **or leave whitespace** |
| Footer (full width) | **IA Context Caveat footer** (member of this group, bind `[IA Context Caveat]`) | *"Location context: current Inside Airbnb listings within 300 m of each 2021 listing's coordinates (widened to 500/1000 m where fewer than 5 exist; tier recorded per row). Describes today's market around the location — not attributes of the 2021 listing, and no same-listing match exists (A-022)."* |

**Shared (both tabs):** header (☰ · logo · title · tab pill · page navigator) and
the collapsible **City** slicer panel (`grp_SlicerPanel`,
[[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]]). The source
footer belongs to **Tab 1** and the IA caveat footer to **Tab 2**, so each
shows only with its tab — the IA caveat is never hidden while IA visuals show.

> [!warning] Never hide the honest NULLs
> London Eurostat and Paris IA-price gaps stay visibly blank in source-specific
> visuals; only the `vw_city_context` display columns show labeled fallbacks.
> No cross-source fill exists anywhere (A-016).

---

## Page 5 · Historical vs Current EUR Comparison

**Business question:** Directionally, how has each city's price level moved
between the 2021 Kaggle snapshot and the current EUR sample?

| Zone | Visual | Fields / measures |
|---|---|---|
| Row 1 (cols 1–12, 56 px, amber-tinted background) | **Caveat banner** — card bound to `[Comparison Caveat]` | mandatory; never remove |
| Row 2 left (cols 1–7) | Clustered bar — *Median €/night: 2021 vs current, by city* | Axis `DimCity[city]`; `[Historical Median Price/Night €]` (blue) + `[Current EUR Median Price/Night]` (amber, data labels on); sorted by historical desc |
| Row 2 right (cols 8–12) | Scatter — *Rank order 2021 vs now* | X `[Historical Median Price/Night €]`, Y `[Current EUR Median Price/Night]`, details `DimCity[city]`, constant line X=Y styled as identity diagonal |
| Row 3 (cols 1–9) | Table — per-city deltas | `DimCity[city]`, `[Historical Median Price/Night €]`, `[Current EUR Median Price/Night]`, `[Current vs Hist Median Diff €]`, `[Current vs Hist Median Diff %]` — diff cells with diverging blue↔red font conditional formatting, arrow icons |
| Row 3 (cols 10–12) | Note card | *"Sample sizes: 51,707 vs 2,752 — see* [[powerbi/dashboard_spec#Page 6 · Data Quality / Audit|Page 6]]*"* |
| Left overlay (collapsible) | Slicer panel — **City only** | [[powerbi/pbi_toolkit#1. Collapsible slicer panel|toolkit §1]] |

Tooltip: clustered bar and scatter use `TT City Tooltip`.

```text
+------------- header: Historical vs Current EUR Comparison ----------------+
| !! CAVEAT BANNER: city-level directional · 2021 vs 2026 · no matching !!  |
+---------------------------------------+------------------------------------+
| clustered bar: 2021 vs current median | scatter: 2021 vs now + identity    |
| €/night per city (blue vs amber)      | diagonal (above line = pricier now)|
+---------------------------------------+---------------+--------------------+
| table: city · 2021 med · curr med · diff € · diff %   | note card          |
+----------------------------- caveat footer -------------------------------+
(☰ opens the City-only slicer panel as a left overlay)
```

**Slicers:** the panel holds City **only**. **No room-type slicer and no
day-type slicer** on this page — the current sample's room_type is ~100 %
`unknown` and it has no day-type, so those filters would silently empty or
skew one side of the comparison.

**Caveat footer:** *Both sides EUR — currency consistent (A-017). Still 2021 vs
2026-07, different listings, not inflation-adjusted, no same-listing matching.
The reference SQL view (`vw_historical_vs_current_city_price_eur`) exposes MEAN
columns and no delta by design; deltas here are labeled DAX medians (A-020).*

---

## Page 6 · Data Quality / Audit

**Business question:** Can these numbers be trusted — do all layers reconcile
and do the invariants hold?

| Zone | Visual | Fields / measures |
|---|---|---|
| Row 1 (cols 1–12) | 6 status cards | `[Fact Listing Rows OK]` · `[Real Sum Min €]` (34.78) · `[Real Sum Max €]` (18,545.45) · `[Current EUR Rows OK]` · `[Current Cities OK]` · `[Audit Status]` — green `#0CA30C` on PASS, red `#D03B3B` on FAIL (icon + word, never color alone) |
| Row 2 (cols 1–7) | Table — `vw_row_count_audit` | `layer_object`, `row_count`, `expected_row_count`, delta conditional-formatted; caption notes the view predates the EUR fact, whose reconciliation is the `[Current EUR Rows OK]` card |
| Row 2 (cols 8–12) | Card group — outliers | `[Historical Outlier Count]` (771) · `[Historical Outlier Rate]` (~1.5 %) — *flagged, never removed (A-006)* |
| **Row 3 (cols 1–12) — IA location-context audit (Phase 4G)** | 3 status cards | `[IA Context Rows OK]` (PASS) · `[IA Context Insufficient Rows]` (172) · `[IA Context Coverage %]` (≈99.7%) (cols 1–4) |
| | Matrix — coverage by city (via relationship) | rows `DimCity[city]`, columns `ListingLocationContext[ia_context_coverage_status]`, values count of `ia_context_coverage_status` (cols 5–8) |
| | Table — `vw_context_coverage_audit` (disconnected ground truth) | `city`, `ia_context_coverage_status`, `row_count` — **matching the matrix proves the 1:1 relationship works** (cols 9–12) |
| | Text note | *"172 rows have insufficient current listings within 1 km — honest gaps, shown as blank, never filled. Paris price/currency/index are blank because Inside Airbnb's Paris export has no prices (A-013). Local-currency prices are loaded for audit only and are never displayed as EUR."* |
| Row 4 (cols 1–12) | Text panel — audit notes | EGP sample (`FactCurrentMarketSample`, 2,685, snapshot 2026-07-03) is **audit-only and not loaded into this model** (A-017); pipeline: 163 pytest green, SQL quality scripts 50–57 + 59 all PASS; lineage hashes stored, raw titles/URLs never persisted; provenance: [[docs/sql_runbook|sql_runbook]], [[docs/data_dictionary|data_dictionary]] |

**Caveat footer:** *Quality gates run at every phase; see
assumptions_and_limitations.md (A-001…A-020) for the full register.*

---

## Page 7 · City Detail (hidden — drill-through)

**Drill-through field:** `DimCity[city]` (from any city visual on Pages 1–5;
keep "Cross-report" off, back button on).

**Business question:** Everything the warehouse knows about one city, honestly
labeled.

| Zone | Visual | Fields / measures |
|---|---|---|
| Header | City name title (drill value) + back button | |
| Row 1 (cols 1–12) | 6 KPI cards | `[Historical Listing Count]` · `[Historical Median Price/Night €]` · `[Historical Avg Satisfaction]` · `[Current EUR Median Price/Night]` · `[Current EUR Sample Count]` · `[Current vs Hist Median Diff %]` (with caveat sub-label) |
| Row 2 left (cols 1–4) | Bar — room-type split (historical) | `DimRoomType[room_type]`, `[Historical Listing Count]` |
| Row 2 mid (cols 5–8) | Column — weekday vs weekend | `[Median Price/Night Weekday €]`, `[Median Price/Night Weekend €]`, tooltip `[Weekend Premium %]` |
| Row 2 right (cols 9–12) | Column — price-band distribution | `FactListing[price_band]`, `[Historical Listing Count]` |
| Row 3 (cols 1–12) | Context strip from `vw_city_context` (auto-filtered via DimCity) | GDP display value + source + currency · price signal value + source + currency · wiki population / area / density |
| **Row 4 (cols 1–12) — IA location context (Phase 4G, filtered to the drilled city)** | 6 KPI cards | `[IA Context Median Rating]` · `[IA Context Median Review Count]` · `[IA Context Avg Superhost Share]` · `[IA Context Avg Entire Home Share]` · `[IA Context Median Amenity Count]` · `[IA Context Median Price Index]` (cols 1–7) |
| | Bar — *top 5 neighbourhoods* | Axis `ListingLocationContext[ia_context_neighbourhood]`, value count, Top N filter = 5 (cols 8–10) |
| | Compact table | `[IA Context Coverage %]` + median availability/min-nights via `ia_context_median_availability_365_current` / `ia_context_median_min_nights_current` (Don't-summarize columns on a 2-row table) (cols 11–12) |
| | Note text | *"Context values are medians/shares of current Inside Airbnb listings near this city's 2021 locations. The price index is unitless (neighborhood ÷ citywide median) — not a EUR price and not comparable to real_sum."* |

**Caveat footer:** same text as Page 5 (`[Comparison Caveat]`).

---

## Tooltip page · TT City Tooltip (hidden)

**Purpose:** hover card for city-grain visuals on Pages 1, 3, and 5 — the
quick per-city read with sources attached. Canvas type **Tooltip**
(320 × 240); *Allow use as tooltip* = On; page hidden. Setup:
[[powerbi/pbi_toolkit#5. Tooltip page (city hover card)|toolkit §5]].

| Element | Content |
|---|---|
| Title | `DimCity[city]` (First) — bold, 12 pt |
| Card row 1 | `[Historical Median Price/Night €]` (blue accent) · `[Current EUR Median Price/Night]` (amber accent) |
| Card row 2 | `[Historical Listing Count]` · `[Current EUR Sample Count]` |
| Label line 1 | GDP: `vw_city_context[gdp_per_capita_display_value]` (First) + `[gdp_per_capita_display_source]` (First) + `[gdp_per_capita_display_currency]` (First) |
| Label line 2 | Price signal: `vw_city_context[current_price_signal_value]` (First) + `[current_price_signal_source]` (First) + `[current_price_signal_currency]` (First) |
| Label line 3 (Phase 4G) | Area context (current IA): `[IA Context Median Rating]` · price index `[IA Context Median Price Index]` |
| Footnote (7 pt, muted) | *Hist = Kaggle 2021 (€/night = realSum/2) · Current = EUR sample 2026-07-04 · directional only · Area context = current IA market near this location, not this listing* |

> [!note] Text columns use the **First** aggregate on cards — exact because
> the tooltip context is always a single city. Sources/currencies are shown
> **beside** their values, never dropped (A-016).

---

## Visual-level honesty checklist (apply while building)

- [ ] Every price visual's tooltip states which of the four definitions it shows.
- [ ] Blue = historical, amber = current — on every page.
- [ ] Amber/teal/pink series always carry direct data labels (contrast relief).
- [ ] `[Current vs Hist Median Diff %]` appears only on Pages 5/7, beside the banner.
- [ ] No room-type or day-type slicer on Page 5.
- [ ] London/Paris source gaps visible in source-specific visuals; labeled fallbacks only via `vw_city_context` columns.
- [ ] No visual mixes EGP anything (the EGP objects are not even loaded).
- [ ] Status cards use icon + word, never color alone.
- [ ] Slicer-panel bookmarks follow `BM_SlicerPanel_Open/Close_P<n>` with
      **Data unticked** (selections must survive open/close).
- [ ] `TT City Tooltip` shows source + currency labels beside every value and
      is attached only to city-grain visuals.
- [ ] Every IA-context visual group carries `[IA Context Caveat]`; the
      comparison page (P5) contains **no** context field.
- [ ] `ia_context_median_price_local_current` / `ia_context_price_currency`
      appear in **no** visual anywhere; the unitless price index is the only
      context price signal. Paris context price/index blanks stay visible.
- [ ] Page 4's two internal tabs (`grp_EconomyTourism` / `grp_LocationContext`)
      toggle via `BM_Page4_*` bookmarks with **Selected-visuals** scope and
      **Data unticked**; a City selection survives a tab switch, and switching
      tabs never opens/closes the slicer panel (and vice versa).
- [ ] Source footer shows only on the Economy & Tourism tab; the
      `[IA Context Caveat]` footer shows only on the Location Context tab.
- [ ] Exactly one Airbnb logo (~24 px) sits in the header; coral `#FF5A5F`
      appears **only** inside that glyph — never on a series, KPI, or
      conditional format; the trademark/education disclaimer is present.
