---
title: Design Tokens — Airbnb Europe DWH
tags:
  - phase-6
  - design
  - figma
  - tokens
date: 2026-07-10
---

# Design Tokens

The measured source of truth for colour, type, and geometry. Power BI implements
these via `powerbi/theme.json`; Figma implements them via `design/figma_build.js`.
Visual language and page intent: [[powerbi/design_system|design_system]]. Page
content: [[powerbi/dashboard_spec|dashboard_spec]]. Frame rectangles and the PNG
export list: [[design/figma_handoff|figma_handoff]].

Every ratio below is a computed WCAG 2.x contrast ratio, not an estimate. Re-run
the script in [[#Verification]] after any colour change.

## 1. Colour

| Token | Hex | Role |
|---|---|---|
| `canvas` | `#F9F9F7` | page background |
| `surface` | `#FFFFFF` | card background |
| `surface-muted` | `#F4F3F0` | subtle fills, table header |
| `ink` | `#1A1A1A` | titles / primary text |
| `ink-secondary` | `#52514E` | secondary text, icons |
| `ink-muted` | `#898781` | captions, footers |
| `border-hairline` | `#E1E0D9` | card & divider borders |
| `historical` | `#14406F` | **Kaggle 2021 series (navy)** |
| `historical-dark` | `#0A2B57` | sequential max / emphasis |
| `current` | `#FF5A5F` | **current EUR sample series (Airbnb coral)**; also the header glyph |
| `context` | `#6B7A8F` | all context series (slate) |
| `warning-amber` | `#EDA100` | caveat-banner tint — **never a data series** |
| `seq-min` → `seq-max` | `#CDE2FB` → `#0A2B57` | heat-matrix ramp (Page 2 only) — **never on maps** |
| `diverging-center` | `#F0EFEC` | neutral midpoint (blue ↔ red) |
| `status-good` | `#0A7D0A` | PASS (icon + word) |
| `status-bad` | `#D03B3B` | FAIL (icon + word) |

### Measured contrast

| Pair | Ratio | Threshold | Verdict |
|---|---|---|---|
| `historical` vs white | 10.54 : 1 | ≥3 (graphic) | pass |
| `current` vs white | 3.05 : 1 | ≥3 (graphic) | pass, **thin** |
| `context` vs white | 4.37 : 1 | ≥3 (graphic) | pass |
| **`historical` vs `current`** | **3.45 : 1** | ≥3 (adjacent series) | **pass** |
| `historical` vs `context` | 2.41 : 1 | ≥3 if adjacent | see caveat |
| `status-good` vs white | 5.32 : 1 | ≥4.5 (text) | pass |
| `status-bad` vs white | 4.80 : 1 | ≥4.5 (text) | pass |
| `current` vs `status-bad` | 1.57 : 1 | — | why status needs icon + word |

### Why historical is navy, not `#1B5299`

Two series that sit side by side in a clustered bar must clear **3:1** (WCAG
1.4.11, non-text contrast). With historical at `#1B5299` (relative luminance
0.0857), a coral would need luminance **≥0.357** to clear 3:1 against the blue,
and **≤0.300** to clear 3:1 against white. That window is empty — **no colour
satisfies both.** The old pairing measured **2.54:1** and was mitigated by forcing
data labels on.

Darkening historical to `#14406F` (luminance 0.0496) moves the lower bound to
0.214, and `#FF5A5F` (luminance 0.294) now fits. Coral is preserved **byte for
byte**; only the blue moved.

Two consequences followed:

- `status-good` `#0CA30C` measured **3.35:1** — the PASS/FAIL *word* is text, so
  it must clear 4.5:1. Moved to `#0A7D0A` (5.32:1).
- `historical-dark` `#0D366B` sat **1.13:1** from the new navy — an emphasis token
  indistinguishable from its own base series. Moved to `#0A2B57`.

> [!warning] Two limits the navy change did **not** fix
> **Coral is still only 3.05:1 on white.** The fix improved series-vs-series
> separation, not coral-vs-background. **Direct data labels on the coral series
> remain mandatory.**
>
> **`context` slate is 2.41:1 from the new navy.** This is acceptable *only*
> because context and historical never appear as adjacent series inside one
> visual — context lives alone on Page 4's bars. If a future page pairs them,
> slate must darken to roughly `#7A8794` (3.16:1 vs navy), accepting a drop to
> 3.67:1 on white.

> [!important] Coral discipline
> `#FF5A5F` means **current EUR sample** — nothing else. Never a status, never a
> heat cell, never a diverging ramp, never a conditional format. Diverging and
> heat scales stay blue↔red. Status stays `#0A7D0A` / `#D03B3B` and is always
> **icon + word**. Amber is never a series. No rainbow palettes anywhere.

### Power BI `dataColors` order

`theme.json` assigns colours positionally. Positions 4–9 are deliberately navy,
slate, and neutral tints — never green or purple — so that a visual whose series
colours were never overridden (the 10-city bubble-map legend is the live risk)
degrades to a monochrome ramp instead of a rainbow.

```
1 #14406F  historical (navy)      6 #8C99A8  slate light
2 #FF5A5F  current (coral)        7 #898781  ink-muted
3 #6B7A8F  context (slate)        8 #CDE2FB  seq-min
4 #0A2B57  historical-dark        9 #52514E  ink-secondary
5 #4A5C73  slate dark
```

## 2. Typography

Power BI renders **Segoe UI**; Figma uses **Inter** as the visual proxy. Note the
substitution in any handoff.

| Role | Font / weight | Size | Colour |
|---|---|---|---|
| Page title | Semibold | 20 | `ink` |
| Card / section title | Semibold | 13 | `ink` |
| KPI numeral | Semibold, tabular figures | 28 | `ink` |
| KPI label | Regular | 11 | `ink-secondary` |
| Body / table | Regular | 11–12 | `ink` / `ink-secondary` |
| Caption / footer | Regular | 10 | `ink-muted` |
| Chip / micro | Regular | 9 | `ink-secondary` |
| **Landing display** (P0 only) | **Fraunces** 420–440, roman + italic | 64 | warm-white `#F7F3EC` / warm gradient |
| Landing lockup suffix (P0 only) | Inter Medium, +22 % tracking | 9 | `#8FA3BF` |
| Landing support / chips (P0 only) | Inter | 15 / 11.5 | `#CDE2FB` |

## 3. Geometry

Canvas **1280 × 720**. Header **64**. Footer **32**. Outer margin **24**. Gutter
**16**. Card radius **8**. Card padding **16**. Base spacing unit **8**.

### 12-column grid

```
x(n) = 24 + (n-1) * 104        column width 88, pitch 104
span(a..b) width = (b-a+1) * 104 - 16
```

| Assertion | Value |
|---|---|
| `x(1)` | 24 |
| `x(12) + 88` | **1256** = 1280 − 24 ✓ |
| content band | y **88 → 664** (576 tall) ✓ |
| footer top | y **688** = 720 − 32 ✓ |

### The 5-up KPI exception

**12 does not divide by 5.** KPI cards use their own split: width **232**, pitch
**250**.

```
x = 24, 274, 524, 774, 1024      last card right edge = 1024 + 232 = 1256 ✓
```

### Card internals

| Element | Rule |
|---|---|
| Chart / map / table card | title 13 Semibold at `(x+16, y+14)`; **visual safe area `(x+12, y+36)` → `(x+w-12, y+h-12)`** |
| KPI card | Figma draws the **container only** — the Power BI card visual supplies label and value. Safe area `(x+12, y+12)` → `(x+w-12, y+h-12)` |
| Sub-caption (optional) | 10 px `ink-muted`, baseline `y+h-14`, inset 16 |

### Filter panel (floating drawer)

A floating drawer that opens near the header-right ☰ — **not** a full-height
left rail. Surface `#FFFFFF`, **radius 12**, 1 px hairline `#E1E0D9`, subtle drop
shadow (black 12 %, y+8, blur 24). Header: "Filters" 14 Semibold at `(24, 20)` +
helper 10 px `ink-muted` at `(24, 42)`; `btn_Close` 32 × 32 at `(w−48, 16)`.
Field slot = label 11 px `ink-secondary` at `(fx, fy)`, then an empty rounded
rect `fy+20, h=34, r=8`, border `#E1E0D9`, with a ▾ caret placeholder inside.
**No values.**

- **Page 2** — `520, 88, 720, 328`. Two columns (`fx = 24` / `370`, field width
  300), first row `y = 72`, pitch **64**; 7 slots + a *Clear filters* text button.
- **Pages 1/3/4/5** — `880, 88, 360, 180`. One wide City field (`fx = 24`, width
  312) at `y = 72`.

Full per-slot geometry and Power BI placement:
[[design/figma_handoff#4. Floating filter panel (Pages 1–5)|figma_handoff §4]].

### Landing page (P0 · Home) — v2 "Dusk over Europe"

The one page that does not use the 64 px header / 32 px footer chrome, and the
only surface with a **landing-only tonal extension**. Produced by
`design/landing/landing_page.html` (HTML → PNG), not Figma. Full layout:
[[design/figma_handoff#Landing page (Home) — HTML pipeline, NOT a Figma frame|figma_handoff §3]].

**Landing-only colour extension** (atmosphere; never data series, never the
caveat-amber semantics):

| Token (landing only) | Value | Role |
|---|---|---|
| dusk sky | `#071B38 → #0A2B57 → #14406F → #1B4A79` (180°) | page background |
| warm glow | `rgba(240,201,168,…)` / `rgba(232,168,124,…)` radials ≤ 20 % | horizon light |
| warm white | `#F7F3EC` | headline / CTA fill |
| headline gradient | `#F7F3EC → #F3D9B8 → #E8A87C` | italic display line |
| mist text | `#CDE2FB` (85 %) · `#A9BBD6` · `#8FA3BF` | support · labels · caveat |
| skyline front | `#061831` | silhouette layer |
| arch rim | `rgba(240,201,168,0.42)` | roadmap arch borders |

**Landing type roles:** display = **Fraunces** 64 px (roman + italic; Google
Fonts — baked into the PNG, so no Power BI font constraint); support/labels =
Inter. Lockup = belo + "Airbnb" wordmark at token coral `#FF5A5F` (deliberate,
user-approved deviation from the bare-glyph rule; disclaimer ships in-report).

**Key rects (canvas space):** CTA `64, 468, 232, 48` r 24 (warm-white fill,
navy text — coral fails text contrast); arches `x 516/664/812/960/1108,
top 508, 132 × 152` + labels at y 668 (button rects `…, 508, 132, 174`);
constellation dots projected into `660..1230, 80..330` (equal-size, real
coordinates only); caveat `64, 691` at 9.5 px.

## 4. Airbnb glyph

Source: `design/figma_inputs/airbnb_icon.svg`.

| Property | Value |
|---|---|
| viewBox | `1991.3 × 2143.2` — **aspect 0.9292, not square** |
| Render size | **height 24, width 22.3** at `(24, 20)`. Forcing 24 × 24 distorts the Belo. |
| Padding | none — path bounds are tight, so 24 px reads as 24 px |
| Shipped fill | `#E0565B` — **close to but not** the token |
| Required fill | **`#FF5A5F`** (must match the current-EUR-sample series exactly) |
| Treatment | bare glyph. No rounded-square tile, no wordmark, one instance per page |
| Delivery | baked into the background PNG — no `Insert → Image` in Power BI |

> [!note] Why no tile
> A tile adds a second border weight to the 64 px band and competes with the card
> hairlines directly below it. The current build uses a coral tile with a pale
> glyph; that is what makes the header read heavier than the content.

## Verification

```python
def lum(h):
    h = h.lstrip('#'); c = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    c = [(x/12.92 if x <= 0.03928 else ((x+0.055)/1.055)**2.4) for x in c]
    return 0.2126*c[0] + 0.7152*c[1] + 0.0722*c[2]

def cr(a, b):
    la, lb = lum(a), lum(b); hi, lo = max(la,lb), min(la,lb)
    return (hi + 0.05) / (lo + 0.05)

W = '#FFFFFF'
assert cr('#14406F', '#FF5A5F') >= 3.0    # adjacent series
assert cr('#14406F', W)         >= 3.0    # historical on card
assert cr('#FF5A5F', W)         >= 3.0    # current on card
assert cr('#6B7A8F', W)         >= 3.0    # context on card
assert cr('#0A7D0A', W)         >= 4.5    # PASS word is text
assert cr('#D03B3B', W)         >= 4.5    # FAIL word is text

# geometry
x = lambda n: 24 + (n-1)*104
assert x(12) + 88 == 1256
assert 24 + 4*250 + 232 == 1256           # 5-up KPI row
assert 88 + 576 == 664                    # content band
```

Regression guard — these must return nothing outside historical prose:

```bash
grep -rn --include=*.md --include=*.json -e '#1B5299' -e '#0CA30C' -e '#0D366B' .
```
