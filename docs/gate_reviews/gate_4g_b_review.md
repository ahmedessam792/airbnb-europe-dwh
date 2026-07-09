---
title: Gate 4G-b Review — Gold Integration of Historical IA Location Context
tags:
  - documentation
  - phase-4g
  - gate-review
  - gold
  - sql-server
date: 2026-07-06
status: implemented — awaiting manual SQL run + commit approval
---

# Gate 4G-b Review — Phase 4G-b

> [!info] Scope
> Bring the 15 validated `ia_context_*` Silver columns (Phase 4G-a2,
> `f3f8350`) into the SQL Server Gold layer as a **separate 1:1 extension
> table** — `gold.ListingLocationContext` — leaving the validated
> `gold.FactListing` byte-identical. Code, SQL DDL, tests, and docs are
> complete; **no SQL has been executed and no data loaded** — those are the
> manual steps below. Nothing committed.

---

## 1. Design (per approved plan)

**`gold.ListingLocationContext`** — `listing_sk INT PRIMARY KEY` that is also
the `FOREIGN KEY` to `gold.FactListing(listing_sk)`: true 1:1, enforced by
the schema. FactListing's 36-column contract is untouched, so quality
scripts 50–57 re-run unchanged. The table header comment carries the A-022
contract (current location context around the 2021 coordinates — never
listing attributes, never a match). Numeric NULLs stay NULL; the display
label (`'unavailable'`) exists only in the view layer.

## 2. Files created / modified

**SQL (idempotent, NOT executed — run manually per runbook):**

| Script | Change |
|---|---|
| `sql/staging/30_silver_listings_staging.sql` | Phase 4G-b upgrade block: +15 `ia_context_*` columns (staging mirrors the 71-column parquet verbatim — without this the next `--load` would fail) |
| `sql/fact/26_listing_location_context.sql` | NEW — the 1:1 table (PK=FK, `coverage_status`/`listing_count` NOT NULL, everything else honest-NULLable) |
| `sql/views/44_listing_context_views.sql` | NEW — `vw_listing_location_context` (context + city + historical EUR prices + display-only `context_neighbourhood_display` COALESCE) and `vw_context_coverage_audit` (city × status counts) |
| `sql/quality/59_location_context_checks.sql` | NEW — 12 PASS/FAIL checks: 51,707 rows · true 1:1 both directions · rating ∈ [0,5] · shares ∈ [0,1] · radius domain + radius↔status consistency (172 insufficient, documented-expected) · status domain · currency {EUR,GBP,HUF} ⇔ price companion · **Paris price/currency/index NULL** · index > 0 · FactListing 51,707 + real_sum 34.78/18,545.45 · current samples unchanged |

**Python loader:**

| File | Change |
|---|---|
| `gold/dimensions.py` | `build_listing_location_context()` — identical deterministic-key recipe as `build_fact_listing` (sort by `source_file, source_row_id` → keys 1..N), so alignment needs no join |
| `gold/build_gold.py` | builds the frame, adds `listing_location_context` to the frames dict, new `_validate_context()` (row/key parity, status domain, currency⇔price, index > 0, Paris rule) |
| `gold/load_sqlserver.py` | `gold.ListingLocationContext` **first** in the FK-safe delete order; appended right after FactListing; `_nullable_ints_to_object()` so the mixed-value `Int16` radius column binds NULLs cleanly |

**Tests:** +8 in `tests/test_gold.py` (row/key parity, key-alignment
spot-check via recomputed city, status/radius consistency, documented-NULL
placement, currency companion, Paris rule, index > 0 + no current-sample
columns). **Docs:** data dictionary (table + 2 views), `erd/schema.dbml`
(+table, 1:1 ref), `sql_runbook.md` (scripts #20–21, Phase 4G-b upgrade
callout, 71-column prerequisite, dry-run shapes, quality-59 row).

## 3. Verification performed (no DB)

- **163 tests passed, 0 failed** (was 155 — net +8).
- Dry run `python -m airbnb_dwh.gold.build_gold`:
  `listing_location_context 51707 × 16` · `fact_listing 51707 × 36`
  (unchanged) · `silver_listings 51707 × 71` · all other shapes unchanged ·
  `_validate` + `_validate_context` passed (real_sum 34.78/18,545.45, key
  parity, Paris rule).

## 4. Manual steps for you (SSMS / terminal — in this order)

```
1. SSMS:  sql/staging/30_silver_listings_staging.sql      -- upgrade block
2. SSMS:  sql/fact/26_listing_location_context.sql        -- new table
3. SSMS:  sql/views/44_listing_context_views.sql          -- 2 views
4. Term:  python -m airbnb_dwh.gold.build_gold --load     -- full reload
5. SSMS:  sql/quality/50..57  (all must still PASS unchanged)
6. SSMS:  sql/quality/59_location_context_checks.sql      -- 12 × PASS
```

## 5. Honesty guardrails (unchanged)

No identity claims (1:1 is a *key* relationship to the same historical row);
no imputation (numeric NULLs pass through; label only in the view); local
price + currency loaded but destined to be PBI-hidden — the unitless index
is the visual signal (no FX anywhere, A-015); no join path to the
current-sample facts; `real_sum` and row counts re-validated at every layer.

## 6. Next

**4G-c** (separate gate): additive Power BI spec updates — 13th model object
`gold.ListingLocationContext` (1:1, single direction FactListing → context),
~4 DAX measures (Avg Context Rating, Avg Superhost Share, Avg Price Index,
Context Coverage %), Historical-page context section, City Detail strip,
audit coverage table. Then the manual PBIX build.

## 7. Commit recommendation

```
Phase 4G-b: Gold ListingLocationContext table, loader, quality checks
```

Not committed — awaiting your SQL run results and approval.
