---
title: Gate 4E Review — Enrichment NULL Resolution, IA Currency Correction, Wikidata Context
tags:
  - documentation
  - phase-4e
  - gate-review
  - data-quality
  - enrichment
date: 2026-07-05
status: implemented — awaiting commit approval
---

# Gate 4E Review — Phase 4E

> [!info] Scope
> Phase 4E investigated the remaining external-source NULLs ("solve NULLs with
> scraping" instructor requirement) and resolved them in a source-aware, honest
> way: same-source fixes where the source now has the data, a label correction
> where a column name was wrong, one new clearly-named collected source
> (Wikidata), and documented honest gaps everywhere else. **No cross-source
> fill, no statistical imputation, no change to any historical fact.**

---

## 1. What Phase 4E changed

1. **Lisbon Eurostat GDP fixed from the same source** — Portugal's NUTS-2024
   revision discontinued `PT17`; the same `nama_10r_2gdp` dataset serves 2021
   under `PT1A` (Grande Lisboa). A stale-region-code fix, not a fill (A-019).
2. **Budapest Inside Airbnb filled from the same source** — Inside Airbnb added
   Budapest coverage (scrape 2026-06-28, 11,454 listings); all 5 `ia_*` columns
   now populated (A-008 update).
3. **IA currency mislabel corrected** — the Inside Airbnb data dictionary defines
   `price` as *"daily price in **local currency**; the $ sign is a technical
   artifact"*. Gold column renamed `ia_median_price_current_usd` →
   `ia_median_price_current_local` + new `ia_price_currency` companion
   (EUR ×7 / GBP london / HUF budapest / NULL paris). Values untouched — only
   the false label fixed (A-011 rewritten with the evidence trail).
4. **New Wikidata city-context source** — 5 `wiki_*` columns (population, area,
   density, QID, fetch date) via the Wikidata SPARQL API (CC0, QID-pinned, no
   name matching). New module `wikidata_fetch.py`; new A-018.
5. **`gold.vw_city_context` upgraded** — price signal now reads
   `ia_price_currency` and, where IA has no price (Paris), falls back to **our
   own Phase 4D EUR sample median** with source label
   `airbnb_playwright_eur_2026-07-04` and currency `EUR`. Never EGP; nothing
   written back to any `ia_*` column.
6. **Bug found and fixed** — the IA get-the-data page omits a charset header, so
   `requests` mojibake'd Budapest's `közép-magyarország` URL (double-encoded
   UTF-8 → HTTP 403). The fetcher now forces UTF-8 decoding.
7. **Enrichment rebuilt** — `listings_enriched.parquet` is now **51,707 × 56**
   (was 51 columns; +5 Wikidata). Row count and `real_sum` unchanged.

Decisions locked with the user (2026-07-05): rename + currency column (not
keep-both, not docs-only); **skip** ONS London GDP; **add** the labeled EUR-sample
fallback for the Paris price signal.

---

## 2. NULLs resolved and remaining

Before Phase 4E the warehouse had exactly **9 city-level NULL cells** (7 columns
× 4 cities) — the only NULLs anywhere besides intentional lineage fields
(`notes`, `page_number` in the current-sample facts).

### Resolved (6 cells — each from its own original source)

| Column | City | Fix | Verified value |
|---|---|---|---|
| `eurostat_gdp_per_capita_2021` | Lisbon | same Eurostat dataset, NUTS-2024 code `PT1A` | **€31,600** |
| `ia_listing_count_current` | Budapest | Inside Airbnb's own new coverage (2026-06-28) | 11,454 |
| `ia_median_price_current_local` | Budapest | same | 32,234 **HUF** (≈ €78 — matches our EUR scrape median €78) |
| `ia_entire_home_share` | Budapest | same | 0.911 |
| `ia_private_room_share` | Budapest | same | 0.084 |
| `ia_shared_room_share` | Budapest | same | 0.004 |

### Remaining (3 cells — provably honest source gaps, stay NULL)

| Column | City | Why it stays NULL |
|---|---|---|
| `eurostat_tourism_nights_2021` | London | UK reports nothing to Eurostat post-Brexit (A-004, re-verified) |
| `eurostat_gdp_per_capita_2021` | London | same (A-004); ONS substitute deliberately skipped |
| `ia_median_price_current_local` (+ `ia_price_currency`) | Paris | IA Paris export price = 0/81,853 non-null, re-verified on the 2026-06-16 snapshot; no older snapshot offered (A-013) |

All three are display-covered by `gold.vw_city_context` with labeled fallbacks
(World Bank USD for London GDP; our EUR sample for the Paris price signal).
**No NULL was replaced by 0** — none of them means "true zero".

---

## 3. Corrections / additions (file-level)

**New files**
- `src/airbnb_dwh/external/wikidata_fetch.py` — SPARQL fetcher: project
  User-Agent, JSON cache (`data/external/wikidata/city_context.json`,
  gitignored), cache-hit = zero network, failure → NULLs (never a pipeline
  error), deterministic multi-value resolution (latest point-in-time first).
- `sql/quality/57_enrichment_refresh_checks.sql` — 10 PASS/FAIL checks (see §10).

**Reference**
- `data/reference/city_reference.csv` — added `eurostat_gdp_geo_code`
  (= `nuts_region_code` except **lisbon → PT1A**) and `wikidata_qid`
  (amsterdam=Q727 … vienna=Q1741); set budapest IA slug.

**Python**
- `eurostat_fetch.py` — per-dataset geo codes (tourism keeps `nuts_region_code`,
  GDP uses `eurostat_gdp_geo_code`); cache top-up (codes already cached are
  never re-queried; new codes like PT1A are fetched and appended).
- `insideairbnb_fetch.py` — UTF-8 fix; coverage/currency docstrings updated.
- `build_external.py` — Wikidata step; `EXPECTED_COLS` 51 → 56; validates the
  two new reference columns.
- `gold/dimensions.py` — DimCity: rename + `ia_price_currency` +
  5 `wiki_*` columns; DimDatasetSnapshot: `wikidata_fetch_date`.

**SQL (idempotent upgrade blocks for the existing DB)**
- `sql/staging/30_silver_listings_staging.sql` — +5 `wiki_*` columns.
- `sql/dims/10_dim_city.sql` — `sp_rename` of the mislabeled column +
  `ia_price_currency` + `wiki_*` columns.
- `sql/dims/15_dim_dataset_snapshot.sql` — +`wikidata_fetch_date`.
- `sql/views/42_city_context_view.sql` — currency from `ia_price_currency`;
  EUR-sample fallback via `PERCENTILE_CONT` over `FactCurrentMarketSampleEur`;
  `wiki_*` passthrough.

**Docs**
- `assumptions_and_limitations.md` — A-008 updated (Budapest covered), A-011
  rewritten (local-currency correction + how it was caught), A-013 re-verified,
  A-016 NULL table shrunk to the 3 honest gaps, **new A-018** (Wikidata basis
  and limits), **new A-019** (NUTS-2024 PT17→PT1A; tourism-vs-GDP boundary
  nuance documented).
- `data_dictionary.md` — DimCity column table, A-016 note, DimDatasetSnapshot,
  `vw_city_context` section (multi-source-but-always-labeled warning).
- `external_data_registry.md` — new §7 Wikidata; Eurostat geo-code note; IA
  currency warning + coverage update; NUTS mapping table; attribution +Wikidata.
- `erd/schema.dbml` — DimCity + DimDatasetSnapshot columns.
- `sql_runbook.md` — Phase 4E upgrade callout (which scripts to re-run),
  56-column prerequisite, expected dry-run shapes, quality 57 row.

**Tests** — see §6.

---

## 4. Invariants confirmed (dry-run 2026-07-05)

| Invariant | Value | Status |
|---|---|---|
| `listings_enriched` rows | 51,707 (× 56 cols) | ✅ unchanged |
| `real_sum` min / max | 34.78 / 18,545.45 | ✅ unchanged |
| `fact_listing` | 51,707 × 36 | ✅ unchanged |
| `fact_current` (EGP, audit) | 2,685 × 20 | ✅ untouched |
| `fact_current_eur` (canonical) | 2,752 × 20 | ✅ untouched |
| `dim_city` | 10 × 23 | ✅ (+`ia_price_currency`, +5 `wiki_*`) |
| `dim_current_sample_snapshot` | 2 rows (EGP sk=1, EUR sk=2) | ✅ unchanged |
| Cross-source fill | none — eurostat_/wb_/ia_/wiki_ columns single-source | ✅ |
| Row-level Kaggle↔current match | still none, still not claimed | ✅ |

---

## 5. Files changed (20 total — code/SQL/docs/tests/reference only)

```
M  data/reference/city_reference.csv
M  docs/assumptions_and_limitations.md
M  docs/data_dictionary.md
M  docs/erd/schema.dbml
M  docs/external_data_registry.md
M  docs/sql_runbook.md
M  sql/dims/10_dim_city.sql
M  sql/dims/15_dim_dataset_snapshot.sql
M  sql/staging/30_silver_listings_staging.sql
M  sql/views/42_city_context_view.sql
M  src/airbnb_dwh/external/build_external.py
M  src/airbnb_dwh/external/eurostat_fetch.py
M  src/airbnb_dwh/external/insideairbnb_fetch.py
M  src/airbnb_dwh/gold/dimensions.py
M  tests/test_airbnb_current_sample.py
M  tests/test_airbnb_current_sample_playwright.py
M  tests/test_external.py
M  tests/test_gold.py
?? sql/quality/57_enrichment_refresh_checks.sql
?? src/airbnb_dwh/external/wikidata_fetch.py
```

(Plus this review file, `docs/gate_reviews/gate_4e_review.md`.)
**Zero data files** — parquets, caches, and the new
`data/external/wikidata/` / `insideairbnb/budapest_listings.csv.gz` caches are
all gitignored and not staged.

---

## 6. Tests

**132 passed, 0 failed** (was 120 — net +12).

New/updated coverage:
- Wikidata `parse_bindings` unit tests (fixture JSON, no network): first-value-
  wins determinism, partial/bad values, empty input.
- `test_external.py`: 56-column contract; Lisbon GDP = 31,600 via PT1A;
  Eurostat NULL only for London; Budapest IA populated; IA price NULL only for
  Paris; `wiki_*` present ×10, density = population/area, plausibility ranges;
  `city_reference` gdp-geo-code contract.
- `test_gold.py`: `vw_city_context` mirror updated (Lisbon now Eurostat/EUR;
  price signal covers all 10, Paris via labeled EUR fallback, never EGP);
  `ia_price_currency` labels (HUF/GBP/EUR/NULL-paris); old `_usd` column name
  asserted **absent**; Wikidata columns in DimCity.
- Isolation tests re-pinned to 51,707 × 56 with unchanged `real_sum`.

---

## 7. Git status

Working tree at review time: the 20 files listed in §5 (18 modified + 2 new),
plus this review file. Branch `main`, latest commit `8919629`. **Nothing
committed yet** — awaiting your approval.

---

## 8. Manual SQL steps (SSMS / ADS, in order)

All four carry idempotent upgrade blocks — re-running them applies the change
once; running again is a no-op:

```
sql/staging/30_silver_listings_staging.sql   -- +5 wiki_* columns
sql/dims/10_dim_city.sql                     -- rename + ia_price_currency + wiki_*
sql/dims/15_dim_dataset_snapshot.sql         -- +wikidata_fetch_date
sql/views/43_current_sample_eur_views.sql    -- (only if not yet run from Phase 5-EUR)
sql/views/42_city_context_view.sql           -- CREATE OR ALTER; needs the EUR fact to exist
```

> [!warning] Order note
> `42_city_context_view.sql` now references `gold.FactCurrentMarketSampleEur`,
> so on a fresh install run it **after** `sql/fact/24_fact_current_market_sample_eur.sql`.
> On your existing DB (Phase 5-EUR scripts already run) the order above is fine.

## 9. Python load command

```
python -m airbnb_dwh.gold.build_gold --load
```

Optional dry-run first: `python -m airbnb_dwh.gold.build_gold`
(expected: `fact_listing 51707 × 36`, `fact_current 2685 × 20`,
`fact_current_eur 2752 × 20`, `dim_city 10 × 23`).

## 10. Quality script

```
sql/quality/57_enrichment_refresh_checks.sql
```

10 checks, all should print `PASS`: Lisbon GDP = 31,600 · Budapest `ia_*`
populated · `ia_price_currency` = HUF/GBP/EUR ×7/NULL-paris · `wiki_*` ×10 ·
London Eurostat **still NULL** (honest-gap assertion) · Eurostat-GDP NULL only
for London · IA price NULL only for Paris · `vw_city_context` price signal
covers all 10 cities · FactListing = 51,707 with `real_sum` 34.78/18,545.45 ·
EGP fact = 2,685. Scripts 50–56 must still pass unchanged.

---

## 11. Commit recommendation

Commit **all 20 files + this review** in one commit (code, SQL, docs, tests,
reference — no data files). Suggested message:

```
Phase 4E: enrichment NULL resolution, IA currency correction, Wikidata city context
```

Not committed — awaiting your approval. Phase 6 remains not started.
