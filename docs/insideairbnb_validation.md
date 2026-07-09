---
title: Inside Airbnb — Validation Notes
tags:
  - documentation
  - data-quality
  - phase-4
  - inside-airbnb
date: 2026-07-03
---

# Inside Airbnb — Validation Notes

> [!warning] This source provides a CURRENT market signal, not a 2021 snapshot
> Inside Airbnb listings reflect the most recent scrape date.
> The Kaggle base dataset is a static 2021 snapshot.
> These two cannot be row-joined — no `listing_id` exists in the base dataset.
> Use these columns as directional context only. See [[docs/assumptions_and_limitations#A-008]].

---

## Purpose

Inside Airbnb data is included to answer one question per city:

> "Is the 2021 Airbnb market snapshot directionally consistent with what Inside Airbnb shows today?"

If the price rank order across cities is broadly preserved and the room-type mix is similar, we can say the 2021 snapshot represents a reasonably typical market structure. If it differs dramatically, that caveat belongs on the dashboard.

---

## Coverage

| City | Slug | Status |
|------|------|--------|
| Amsterdam | amsterdam | ✅ included |
| Athens | athens | ✅ included |
| Barcelona | barcelona | ✅ included |
| Berlin | berlin | ✅ included |
| Budapest | (none) | ❌ NULL — not covered by Inside Airbnb |
| Lisbon | lisbon | ✅ included |
| London | london | ✅ included |
| Paris | paris | ✅ included (median_price NULL — see note) |
| Rome | rome | ✅ included |
| Vienna | vienna | ✅ included |

---

## Columns produced

| Column | Type | Notes |
|--------|------|-------|
| `insideairbnb_median_price_current` | float32 | Median nightly price in USD (current scrape) |
| `insideairbnb_listing_count_current` | float32 | Number of active listings |
| `insideairbnb_entire_home_share_current` | float32 | Fraction of "Entire home/apt" [0–1] |
| `insideairbnb_private_room_share_current` | float32 | Fraction of "Private room" [0–1] |
| `insideairbnb_shared_room_share_current` | float32 | Fraction of "Shared room" [0–1] |

The three room-type shares sum to ~1.0 for covered cities. Budapest has NULL for all five columns. Paris has NULL for `insideairbnb_median_price_current` only — the Paris CSV export omits price data (see A-013).

---

## URL discovery method

The Inside Airbnb data page (`https://insideairbnb.com/get-the-data/`) is fetched once. All `listings.csv.gz` download links are extracted via regex:

```python
r'href="(https?://data\.insideairbnb\.com/[^"]+/data/listings\.csv\.gz)"'
```

For each city slug, the most recent available date (ISO date string, alphabetical sort) is used. Downloaded files are cached as `data/external/insideairbnb/{city}_listings.csv.gz`.

---

## Validation checks

> [!info] Room-type shares
> For all covered cities: `entire_home_share + private_room_share + shared_room_share ≈ 1.0`
> (tolerance ±0.05). This is a basic sanity check that the aggregation is correct.

> [!tip] Price comparison caveat
> `insideairbnb_median_price_current` is in **USD** (current scrape year).
> `real_sum` in the base dataset is in **EUR** (2021, 2-guest/2-night total).
> Direct comparison requires currency conversion and time adjustment — neither is done automatically.
> The dashboard labels both values clearly.

---

## Directional consistency (qualitative)

Broad consistency expected between 2021 Kaggle snapshot and current Inside Airbnb:

- **Price rank order:** Paris and London among the most expensive; Athens and Lisbon typically lower. If the current IA data inverts this dramatically, a caveat is warranted.
- **Room-type mix:** the 2021 snapshot has ~63% Entire home/apt, ~36% Private room, ~1% Shared room. A similar mix in current IA data suggests the market structure is stable.

Specific numeric comparisons are available in the Power BI "2021 Snapshot vs Current Market Signal" page.

---

## Data pipeline path

```
insideairbnb.com/get-the-data/
    ↓  HTML fetched, CSV links extracted (regex)
data/external/insideairbnb/{city}_listings.csv.gz  (cached)
    ↓  read by insideairbnb_fetch.py
    ↓  aggregated to 5 city-level columns
data/silver/listings_enriched.parquet  (5 cols added, matched on city)
```

---

## Licence note

Inside Airbnb data is licensed for **non-commercial use only, with attribution**.
This project is a portfolio / educational work and falls within that scope.
The raw CSV caches (`data/external/insideairbnb/`) are **gitignored** and must not be committed.
