---
title: Figma Handoff — Background Frames for Power BI
tags:
  - phase-6
  - design
  - figma
  - handoff
date: 2026-07-10
---

# Figma Handoff

Exact rectangles, layer names, Power BI safe areas, and the PNG export list for
the eight background frames (the P0 landing/Home cover is HTML-produced — see
§3 "Landing page"). Tokens: [[design/tokens|tokens]]. Visual language:
[[powerbi/design_system|design_system]]. Page content:
[[powerbi/dashboard_spec|dashboard_spec]]. Builder: `design/figma_build.js`.

Every coordinate is in canvas space (1280 × 720, origin top-left), and matches
the 12-column grid in [[design/tokens#3. Geometry|tokens §3]].

> [!danger] Figma draws no data. Ever.
> Cards carry a container and a title. Every visual area is **empty**. No bars, no
> bubbles, no scatter points, no map, no KPI numerals, no table rows, no slicer
> values. Power BI overlays the real visuals. A frame containing a chart mark is a
> failed frame.

## 1. The rule that shapes everything

A Power BI **page background is a static image and cannot be changed by a
bookmark**. Anything that toggles must ship as a *separate transparent PNG*,
placed as an **Image visual inside its bookmark group**.

| Element | Ships as | Why |
|---|---|---|
| Canvas, header, glyph, nav, footer, always-visible cards | page background PNG | never toggles |
| Floating filter panel (Pages 1–5) | transparent PNG **inside `grp_SlicerPanel`** | ☰/✕ must hide it |
| Page 4 Tab A / Tab B card chrome | two transparent PNGs, one per tab group | tabs have different card layouts |
| Page 5 caveat banner | page background PNG | always visible |
| Tab pills | **real Power BI buttons** | bookmarks restyle them |
| ☰ · ✕ · Back | drawn in artwork; **transparent blank buttons on top** | artwork gives fidelity, button gives the action |

Bake the panel into a page background and it is visible forever, and ☰/✕ toggle
nothing.

## 2. Shared chrome (every frame)

| Layer | Rect `x, y, w, h` | Style |
|---|---|---|
| `grp_Header` | `0, 0, 1280, 64` | fill `#FFFFFF`, 1 px bottom hairline `#E1E0D9` |
| `img_Logo` | `24, 20, 22.3, 24` | Belo glyph, fill `#FF5A5F`, **aspect 0.9292 — not square** |
| `txt_PageTitle` | `60, 22` | 20 px Semibold `#1A1A1A` |
| `grp_PageNav` | right-aligned, ends `x = 1208` | 12 px; active `#1A1A1A` + 2 px ink underline; inactive `#52514E` |
| `btn_Filter` | `1224, 16, 32, 32` | ☰ glyph `#52514E`, radius 6, hairline border |
| `grp_Footer` | `0, 688, 1280, 32` | caveat text 10 px `#898781`, inset `x = 24`, vertically centred |

Content band: **y 88 → 664** (576 tall), `x 24 → 1256`.

## 3. Frames

### Landing page (Home) — HTML pipeline, NOT a Figma frame

The P0 landing background is v2 **"Dusk over Europe"** — a cinematic dusk hero
produced by **`design/landing/landing_page.html`** (self-contained HTML/CSS,
Fraunces + Inter via Google Fonts) and screenshotted to PNG. It is **not**
built by `figma_build.js` (v1's `frame_P0_Landing` was removed; a plugin
re-run deletes any leftover v1 frame and does not rebuild it).

**Standalone opener** — Home is NOT in the page navigator and does not use the
shared header/footer chrome. Existing pages untouched. Power BI places
**6 transparent buttons** on top (rects in §6b).

Key layout (canvas space 1280 × 720; source of truth is the HTML itself):

| Element | Rect / position | Style |
|---|---|---|
| Airbnb lockup (belo + wordmark) | `64, 40`, h 24 | user-provided SVG recolored **`#FF5A5F`** + "EUROPE DWH · CASE STUDY" 9 px tracked `#8FA3BF` |
| Headline | `64, 118` | Fraunces 64 px: *Airbnb Europe* warm-white `#F7F3EC`; *Market Intelligence* italic, warm gradient `#F7F3EC → #E8A87C` |
| Support line | `64, 296` | 15 px Inter, `#CDE2FB` @ 85 % — one line |
| Glass chips ×3 | `64, 356`, h 32, r 16 | white 7 % fill, white 17 % hairline, blur — 51,707 · 2,752 · directional |
| **CTA** | **`64, 468, 232, 48`**, r 24 | warm-white 94 % fill, navy text *Start exploring →*, warm glow |
| City constellation | 10 glow dots in `660..1230, 80..330` | **equal-size**, real lat/lng (equirectangular), unlabeled — locations only |
| Skyline | bottom `0, 460 → 1280, 720` | 3 silhouette layers (mist 8 % / slate 30 % / `#061831`) — decorative architecture |
| **Arch roadmap ×5** | arch `x = 516/664/812/960/1108`, `top 508`, `132 × 152`, radius 66/66/10/10; label `y 668` | gold-blush rim `rgba(240,201,168,.42)`, glass dusk vignette + landmark silhouette; labels `01 Overview … 05 Comparison` 9 px caps `#A9BBD6`. **No Audit stop.** |
| Caveat | `64, 691` | 9.5 px `#8FA3BF`, directional-only line |

> [!danger] Honesty rules on this page
> No fake charts, no fake values. The constellation encodes location only
> (equal-size dots); skyline + arch landmarks are decoration. The chips bake
> ground-truth constants; **2,752 is soft** — regenerate the PNG after any
> re-scrape. Coral appears only in the brand lockup. The warm gold glow is a
> **landing-only tonal extension** (atmosphere) — never a data series and not
> the caveat-amber semantics.

**Export (repeatable):**

1. Serve the folder (`python -m http.server` in `design/landing/`) — Chromium
   blocks `file://` in the automation profile.
2. Chromium viewport **2560 × 1440**, add class `export` on `<html>`
   (`html.export { zoom: 2 }`), screenshot the viewport →
   `docs/img/figma_bg/p0_landing_bg.png` (2560 × 1440 = crisp 2×).
3. Power BI Home page: background **Fit**, transparency 0 %.

### `frame_P1_Executive_Overview` — *Executive Overview*

| Layer | Rect | Title in artwork |
|---|---|---|
| `card_KPI_Listings` | `24, 88, 232, 96` | — (Power BI card supplies label + value) |
| `card_KPI_Cities` | `274, 88, 232, 96` | — |
| `card_KPI_HistMedian` | `524, 88, 232, 96` | — |
| `card_KPI_CurrentMedian` | `774, 88, 232, 96` | — |
| `card_KPI_CurrentSample` | `1024, 88, 232, 96` | — |
| `card_Map_HistListingsByCity` | `24, 200, 504, 252` | *Historical listings by city — 2021* |
| `card_Chart_MedianByCity` | `544, 200, 712, 252` | *Median €/night by city — 2021 vs current* |
| `card_Table_DirectionalSignal` | `24, 468, 1232, 196` | *City directional signal* |

Vertical: `96 + 16 + 252 + 16 + 196 = 576` ✓

- `card_Map_…` carries a sub-caption at `(40, 438)`, 10 px `#898781`:
  *"Bubble size = 2021 listing count · 10-city Kaggle sample"*. Bubble size is the
  only encoding, so it must be stated.
- `card_Table_…` carries a sub-caption at `(40, 650)`:
  *"Top 5 by absolute Δ€ — all 10 cities on Page 5"*.
- Footer: *Historical = Kaggle 2021 EUR. Current = Airbnb EUR sample scraped
  2026-07-04, city-level directional only — no listing matching.*

> [!note] Why the table shows five cities
> Ten rows at the 28–32 px row height need ~300 px of body. The table card's safe
> area is `196 − 36 − 12 = 148` px = header 28 + **5 rows × 24**. Ten rows do not
> fit without shrinking type or margins, which the anti-crowding rule forbids. The
> current build shows 4 of 10 behind a scrollbar; five plus an honest caption beats
> four plus a scrollbar.

### `frame_P2_Historical_Market` — *Historical Airbnb Market*

| Layer | Rect | Title |
|---|---|---|
| `card_Slicer_PriceMetric` | `856, 88, 400, 44` | *Price metric* (field-parameter pill, on-canvas) |
| `card_Chart_MetricByCity` | `24, 148, 608, 200` | *Selected metric by city* |
| `card_Chart_WeekdayWeekend` | `648, 148, 608, 200` | *Weekday vs weekend by city* |
| `card_Chart_MetricByRoomType` | `24, 364, 400, 140` | *Selected metric by room type* |
| `card_Chart_ListingCountByBand` | `440, 364, 400, 140` | *Listing count by price band* |
| `card_Chart_PriceVsSatisfaction` | `856, 364, 400, 140` | *Price vs satisfaction* |
| `card_Chart_DistMetroHeat` | `24, 520, 608, 144` | *Median €/night by distance × metro band* |
| `card_Chart_ByHostProfile` | `648, 520, 608, 144` | *Median €/night by host profile* |

Vertical: `44 + 16 + 200 + 16 + 140 + 16 + 144 = 576` ✓

Slicer panel slots: City · Room Type · Day Type · Price Band · Distance Band ·
Host Type · Include outliers (7 slots — labels only, **no values**).

Footer: *Kaggle 2021 EUR snapshot — no dates, no temporal analysis. Outliers
flagged, never removed; medians are preferred for headlines.*

### `frame_P3_Current_EUR_Sample` — *Current EUR Market Sample*

| Layer | Rect | Title |
|---|---|---|
| `card_KPI_ScrapeDate` | `24, 88, 232, 96` | — |
| `card_KPI_StayWindow` | `274, 88, 232, 96` | — |
| `card_KPI_GuestsNights` | `524, 88, 232, 96` | — |
| `card_KPI_PageCeiling` | `774, 88, 232, 96` | — |
| `card_KPI_SampleCount` | `1024, 88, 232, 96` | — |
| `card_Chart_MedianDisplayedByCity` | `24, 200, 712, 252` | *Median displayed €/night by city* |
| `card_Chart_SampleSizeByCity` | `752, 200, 504, 252` | *Sample size by city* |
| `card_Text_CollectionMethod` | `24, 468, 1232, 196` | *Collection method* |

Slicer panel: City only. Footer: *Sample-based: displayed search prices, one future
stay window, first ≤15 result pages per city. Not bookings, not the full market.*

### `frame_P4_City_Context` — *City Context & Enrichment*

> [!warning] This frame's background carries **no content cards**
> `p4_city_context_bg.png` = canvas + header + footer only. The two tabs' card
> chrome ships as two transparent PNGs at `24, 88, 1232, 576`.

Tab pills sit in the header and are **real Power BI buttons** — not artwork:

| Pill | Rect | Selected | Unselected |
|---|---|---|---|
| *Economy & Tourism* | `340, 16, 140, 32` | fill `#14406F`, white Semibold | `#FFFFFF`, `#52514E`, hairline |
| *Location Context* | `488, 16, 140, 32` | " | " |

#### `grp_EconomyTourism` → `p4_tabA_cards.png`

| Layer | Rect | Title |
|---|---|---|
| `card_Table_CityContextValues` | `24, 88, 712, 200` | *City context values with source/currency* |
| `card_Text_ReadBeforeComparing` | `752, 88, 504, 200` | *Read this before comparing* |
| `card_Chart_Population` | `24, 304, 296, 280` | *Population* |
| `card_Chart_Density` | `336, 304, 296, 280` | *Density* |
| `card_Chart_TourismNights` | `648, 304, 296, 280` | *Tourism nights* |
| `card_Chart_Arrivals` | `960, 304, 296, 280` | *International arrivals* |
| `card_Text_SourceFooter` | `24, 600, 1232, 64` | *Sources* |

Vertical: `200 + 16 + 280 + 16 + 64 = 576` ✓

#### `grp_LocationContext` → `p4_tabB_cards.png`

| Layer | Rect | Title |
|---|---|---|
| `card_KPI_IACoverage` | `24, 88, 296, 96` | — |
| `card_KPI_SuperhostShare` | `336, 88, 296, 96` | — |
| `card_KPI_EntireHomeShare` | `648, 88, 296, 96` | — |
| `card_KPI_PriceIndex` | `960, 88, 296, 96` | — |
| `card_Chart_IndexVsHistMedian` | `24, 200, 712, 248` | *IA price index vs historical median €/night* |
| `card_Chart_MedianIARating` | `752, 200, 504, 248` | *Median IA rating by city* |
| `card_Chart_SupportingSignal` | `24, 464, 1232, 112` | *Location context supporting signal* |
| `card_Text_IACaveatFooter` | `24, 592, 1232, 72` | *IA context caveat* |

Vertical: `96 + 16 + 248 + 16 + 112 + 16 + 72 = 576` ✓

### `frame_P5_Comparison` — *Historical vs Current EUR Comparison*

| Layer | Rect | Title |
|---|---|---|
| `banner_Caveat` | `24, 88, 1232, 56` | amber tint `#FDF5E0`, 1 px `#EDA100`, ink text |
| `card_Chart_MedianComparison` | `24, 160, 712, 268` | *Median €/night: 2021 vs current, by city* |
| `card_Chart_RankOrder` | `752, 160, 504, 268` | *Rank order 2021 vs now* |
| `card_Table_PerCityDeltas` | `24, 444, 920, 220` | *Per-city deltas* |
| `card_Text_SampleSizeNote` | `960, 444, 296, 220` | *Sample size note* |

Vertical: `56 + 16 + 268 + 16 + 220 = 576` ✓

Banner text (baked in): *City-level directional only. Kaggle 2021 EUR vs Airbnb EUR
sample scraped 2026-07-04 — different listings, not inflation-adjusted, no
same-listing matching.*

Slicer panel: **City only** — no Room Type, no Day Type.

### `frame_P6_Audit` — *Data Quality / Audit*

**No slicer panel.** Six status cards use a 6-up split: `w = 192`, pitch `208`.

| Layer | Rect | Title |
|---|---|---|
| `card_KPI_Status_1…6` | `24 / 232 / 440 / 648 / 856 / 1064, 88, 192, 88` | — |
| `card_Table_RowCountAudit` | `24, 192, 712, 200` | *Row count audit* |
| `card_KPI_Outliers` | `752, 192, 504, 200` | *Outliers* |
| `card_KPI_IARowsOK` | `24, 408, 400, 44` | — |
| `card_KPI_IAInsufficient` | `24, 462, 400, 44` | — |
| `card_KPI_IACoverage` | `24, 516, 400, 44` | — |
| `card_Chart_CityCoverageMatrix` | `440, 408, 400, 152` | *City × coverage status* |
| `card_Table_ContextCoverageAudit` | `856, 408, 400, 152` | *Context coverage audit* |
| `card_Text_AuditNotes` | `24, 576, 1232, 88` | *Audit notes* |

Vertical: `88 + 16 + 200 + 16 + 152 + 16 + 88 = 576` ✓

Footer: *Quality gates run at every phase.* Plus the trademark/education
disclaimer: *Airbnb® is a trademark of Airbnb, Inc.; independent educational
project, not affiliated with Airbnb.*

### `frame_P7_City_Detail_Hidden` — *City Detail*

Header differs: `btn_Back` `24, 16, 32, 32`; `txt_CityTitle` placeholder at `x = 68`
(the drilled city name is supplied by Power BI, **not** baked in). No page nav.

| Layer | Rect | Title |
|---|---|---|
| `card_KPI_Detail_1…6` | `24 / 232 / 440 / 648 / 856 / 1064, 88, 192, 96` | — |
| `card_Chart_Historical` | `24, 200, 400, 180` | *Historical* |
| `card_Chart_CurrentEUR` | `440, 200, 400, 180` | *Current EUR* |
| `card_Chart_DirectionalComparison` | `856, 200, 400, 180` | *Directional comparison* |
| `card_Text_CityContextStrip` | `24, 396, 1232, 96` | *City context* |
| `card_KPI_IAContextRow` | `24, 508, 712, 156` | *IA location context* |
| `card_Chart_TopNeighbourhoods` | `752, 508, 296, 156` | *Top neighbourhoods* |
| `card_Table_IACompact` | `1064, 508, 192, 156` | *Coverage* |

Vertical: `96 + 16 + 180 + 16 + 96 + 16 + 156 = 576` ✓

### `frame_TT_City_Tooltip_Hidden` — 320 × 240

Single card `0, 0, 320, 240`, surface `#FFFFFF`, radius 8, hairline border.

| Layer | Rect |
|---|---|
| `txt_CityTitle` (placeholder) | `16, 14, 180, 18` |
| `slot_HistMedian` | `16, 44, 136, 44` |
| `slot_CurrentMedian` | `168, 44, 136, 44` |
| `slot_ListingCount` | `16, 96, 136, 36` |
| `slot_SampleCount` | `168, 96, 136, 36` |
| `slot_GDPSource` | `16, 140, 288, 16` |
| `slot_PriceSignalSource` | `16, 160, 288, 16` |
| `slot_IAContext` | `16, 180, 288, 16` |
| `txt_Footnote` | `16, 204, 288, 24` (9 px `#898781`) |

## 4. Floating filter panel (Pages 1–5)

A modern floating **filter drawer** — rounded, shadowed, opens near the
header-right ☰ — replaces the old 240 px full-height left rail. It ships as a
transparent PNG inside `grp_SlicerPanel` (the group and bookmark names are
unchanged; only the artwork and geometry changed).

> [!info] Two sizes, one pattern
> The drawer opens from the header-right ☰, not the far left, so it reads as
> attached to the button that opens it. It deliberately does **not** span the
> full canvas height — it is a temporary overlay the user opens, filters, and
> closes. While open it may cover the upper charts; that is intended.

### 4a. Page 2 — full drawer (`overlay_P2_FilterPanel` → `p2_filterpanel.png`)

**Panel placed at `520, 88, 720, 328`** (absolute canvas coords). Rounded
corners **12 px**, white surface, 1 px hairline `#E1E0D9`, subtle drop shadow
(black 12 %, y-offset 8, blur 24). All coordinates below are **local to the
panel origin** — add `(520, 88)` for absolute canvas positions.

| Layer | Local rect | Style |
|---|---|---|
| `bg_Panel` | `0, 0, 720, 328` | surface `#FFFFFF`, radius 12, hairline, drop shadow |
| `txt_FiltersHeading` | `24, 20` | *Filters*, 14 px Semibold `#1A1A1A` |
| `txt_FiltersHelper` | `24, 42` | *Refine the current page*, 10 px `#898781` |
| `btn_Close` | `672, 16, 32, 32` | ✕ `#52514E`, radius 8, hairline (abs `1192, 104`) |
| `lbl_<Field>` | col-x, row-y | field label, 11 px `#52514E` |
| `slot_<Field>` | col-x, row-y + 20, `300 × 34` | empty box, radius 8, hairline |
| `cx_<Field>` | slot-right − 20, +9 | *▾* caret placeholder, 12 px `#898781` |
| `txt_ClearFilters` | `370, 316` region | *Clear filters* text button (optional) |

**Two-column grid:** left column `x = 24`, right column `x = 370`, field width
**300**, field height **34**, first row `y = 72`, vertical pitch **64**.

| Row (local y of label / slot) | Left column (`x=24`) | Right column (`x=370`) |
|---|---|---|
| Row 1 — `72 / 92` | City | Room Type |
| Row 2 — `136 / 156` | Day Type | Price Band |
| Row 3 — `200 / 220` | Distance Band | Host Type |
| Row 4 — `264 / 284` | Include outliers | *Clear filters* (text button) |

### 4b. Pages 1/3/4/5 — compact drawer (`overlay_P<n>_FilterPanel` → `p<n>_filterpanel.png`)

**Panel placed at `880, 88, 360, 180`.** Same chrome, one wide City field. The
close button sits at the same absolute x as Page 2 (`1192, 104`) so the drawer
feels like one component at two sizes.

| Layer | Local rect | Style |
|---|---|---|
| `bg_Panel` | `0, 0, 360, 180` | surface `#FFFFFF`, radius 12, hairline, drop shadow |
| `txt_FiltersHeading` | `24, 20` | *Filters*, 14 px Semibold |
| `txt_FiltersHelper` | `24, 42` | *Refine the current page*, 10 px `#898781` |
| `btn_Close` | `312, 16, 32, 32` | ✕ `#52514E`, radius 8 (abs `1192, 104`) |
| `lbl_City` | `24, 72` | *City*, 11 px `#52514E` |
| `slot_City` | `24, 92, 312, 34` | empty box, radius 8, hairline |
| `cx_City` | `316, 101` | *▾* caret placeholder |
| `txt_ClearFilters` | `24, 148` | *Clear filters* text (optional) |

> [!danger] The slots are empty boxes only
> No slicer values are drawn in Figma. Power BI drops the real slicer visuals
> on top of these boxes (see §6a).

## 5. Export list

Export at **2×** (PNG) for crisp text on high-DPI displays; Power BI scales to fit.
Target directory `docs/img/figma_bg/`.

**Opaque page backgrounds** — set via *Format → Canvas background → Browse*,
Transparency 0 %, Image fit **Fit**:

```
p0_landing_bg.png          1280 x 720   (Home — HTML-produced, design/landing/landing_page.html; not a Figma frame)
p1_executive_bg.png        1280 x 720
p2_historical_bg.png       1280 x 720
p3_current_eur_bg.png      1280 x 720
p4_city_context_bg.png     1280 x 720   (header + footer only — no content cards)
p5_comparison_bg.png       1280 x 720   (includes the caveat banner)
p6_audit_bg.png            1280 x 720
p7_city_detail_bg.png      1280 x 720
tt_city_tooltip_bg.png      320 x 240
```

**Transparent overlays** — inserted as *Image visuals inside their bookmark group*:

```
p1_filterpanel.png   360 x 180  @ (880, 88)   inside grp_SlicerPanel
p2_filterpanel.png   720 x 328  @ (520, 88)   inside grp_SlicerPanel (full drawer)
p3_filterpanel.png   360 x 180  @ (880, 88)   inside grp_SlicerPanel
p4_filterpanel.png   360 x 180  @ (880, 88)   inside grp_SlicerPanel
p5_filterpanel.png   360 x 180  @ (880, 88)   inside grp_SlicerPanel
p4_tabA_cards.png   1232 x 576  @ (24, 88)    inside grp_EconomyTourism
p4_tabB_cards.png   1232 x 576  @ (24, 88)    inside grp_LocationContext
```

> [!note] Export bounds include the shadow
> Figma extends a frame's export bounds to fit the drop shadow, so the exported
> PNG is a few px larger than the panel rect. Place the Image visual at the
> panel origin above and let the transparent margin bleed — or crop the shadow
> in export settings if you prefer a tight PNG. Either reads correctly.

## 6. Power BI overlay contract

`theme.json` now ships `title`, `background`, and `border` **off** for every
visual, so a placed visual is bare by default. Snap each visual to its card's
**safe area**:

```
chart / map / table card:   (x+12, y+36)  ->  (x+w-12, y+h-12)
KPI card:                   (x+12, y+12)  ->  (x+w-12, y+h-12)
```

The card title lives in the artwork. Never re-enable a visual title — you would
print it twice.

### 6a. Placing the real slicers on the filter drawer

The drawer PNG is chrome only; the real Power BI slicers sit **on top of each
empty `slot_` box**, all inside `grp_SlicerPanel`:

1. Insert the drawer PNG as an **Image visual** at its panel origin (§5) —
   Page 2 `(520, 88)`, single-City pages `(880, 88)`.
2. For each field, drop a **slicer visual** aligned to the slot box.
   - Page 2 grid — snap the slicer to the slot's absolute rect
     (local slot + panel origin), i.e. left column at `x = 544`, right column at
     `x = 890`, width `300`, height `34`, rows at `y = 180 / 244 / 308 / 372`.
   - Single-City pages — one slicer at `x = 904, y = 180, w = 312, h = 34`.
   - Set each slicer to **Dropdown** style so it matches the ▾ caret in the art
     (Format → Slicer settings → Style: Dropdown). City stays a dropdown too.
   - *Include outliers* is a single-select slicer (or toggle) on
     `FactListing[is_price_outlier_global]`.
3. Add a **Blank button** over `btn_Close` (abs `1192, 104, 32, 32`) →
   Action → Bookmark → `BM_SlicerPanel_Close_P<n>`.
4. *Clear filters* (optional): a Blank button over `txt_ClearFilters`. Wire it
   to a bookmark that captures the **cleared** slicer state (**Data ticked on
   that one bookmark only**), or leave the text as decoration and omit the
   button. Power BI bookmarks cannot "clear" without a captured state — do not
   imply functionality that is not wired.
5. **Group** the Image visual + every slicer + close button (+ optional clear
   button) in the Selection pane → rename `grp_SlicerPanel`. Bookmarks toggle
   the whole group. Build recipe and bookmark rules:
   [[powerbi/pbi_toolkit#1. Floating filter panel|toolkit §1]].

The header ☰ (`btn_Filter`, abs `1224, 16`) stays in the artwork with a
transparent Blank button on top → `BM_SlicerPanel_Open_P<n>`. It opens the
drawer near itself, top-right.

### 6b. Landing page (Home) transparent buttons — v2 rects

`p0_landing_bg.png` is the **page background** (Fit, 0 % transparency) of the
first page `Home`. Six transparent Blank buttons (no fill, no text — the
artwork carries the visuals), each **Action → Type: Page navigation**. Each
arch button covers the arch **and** its label:

| Button over | Rect | Destination |
|---|---|---|
| CTA *Start exploring →* | `64, 468, 232, 48` | Executive Overview |
| Arch 01 Overview | `516, 508, 132, 174` | Executive Overview |
| Arch 02 Historical | `664, 508, 132, 174` | Historical Airbnb Market |
| Arch 03 Current EUR | `812, 508, 132, 174` | Current EUR Market Sample |
| Arch 04 City Context | `960, 508, 132, 174` | City Context & Enrichment |
| Arch 05 Comparison | `1108, 508, 132, 174` | Historical vs Current EUR Comparison |

No button for Audit (not a journey stop) and no bookmark wiring — this page has
no slicer panel, no data visuals, and is not in the page navigator.

## 7. Running the builder

Figma seat check: `whoami` reports **View seat / Starter plan** → 6 MCP calls per
month and **no write access**, so the MCP write path (`use_figma`,
`generate_figma_design`) is unavailable. `design/figma_build.js` bypasses MCP
entirely.

1. Figma → **Plugins → Development → New plugin → Figma design → Empty**.
2. Replace `code.js` with `design/figma_build.js`; set `"editorType": ["figma"]` in
   `manifest.json`.
3. Run it. It creates/updates pages `Foundations`, `Components`, `Frames`.
4. Re-runs are **idempotent**: the script deletes only nodes whose names it owns
   (the `frame_*`, `cmp_*`, `sty_*` prefixes) and rebuilds them. Anything you added
   under a different name is untouched.

To unlock the MCP path later, upgrade to a **Full or Dev seat** (Starter Full seats
get 200 tool calls/day). Nothing in this handoff depends on that.

## 8. Checklist before export

- [ ] No frame contains a bar, bubble, scatter point, map tile, numeral, table row,
      or slicer value.
- [ ] Every card's safe area is empty.
- [ ] `p4_city_context_bg.png` has **no content cards**.
- [ ] Filter-drawer PNGs are transparent outside the panel rect (720×328 for
      Page 2, 360×180 for single-City pages); the panel has a 12 px radius and a
      subtle shadow, and every `slot_` box is empty.
- [ ] The glyph is `#FF5A5F`, 24 px tall, bare, one instance, header-left.
- [ ] Tab pills are **absent** from all artwork (they are Power BI buttons).
- [ ] Footer text matches [[powerbi/dashboard_spec|dashboard_spec]] verbatim, per page.
- [ ] Page 1 map card carries the "bubble size = listing count" caption.
