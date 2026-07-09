---
title: Airbnb Current Price Sample — Playwright Experiment (Phase 4C)
tags:
  - documentation
  - phase-4c
  - experimental
  - playwright
  - current-market-sample
date: 2026-07-03
---

# Phase 4C — Playwright + BeautifulSoup Experiment

> [!warning] Experimental — the accepted current sample remains Selenium v2
> The Selenium v2 output (`data/external/airbnb_current_sample/`, 1,176 rows)
> is the stable, accepted current market sample described in
> [[docs/airbnb_current_price_sample]]. This experiment tests whether a larger
> sample (target ≤5,000 rows) is collectable with Playwright + BeautifulSoup.
> Nothing here replaces, modifies, or deletes the v2 pipeline or its output.

## Goal

Evaluate Playwright + bs4 against the accepted Selenium v2 collector on:
parsing quality, duplicate rate, price-null rate, speed, and stability —
first on a 2-city pilot, then (only if approved) a 10-city full run targeting
up to 500 deduplicated samples per city.

## Architecture

```
playwright_collect.py        ← headed Chromium, page 1 by URL, then visible
                               "Next" clicks; snapshots every page
bs4_parse_results.py         ← BeautifulSoup card parsing; SAME row shape and
                               SAME block-detection function as the v2 parser
build_playwright_sample.py   ← orchestrator; injects the bs4 parser into
                               build_sample._rows_from_pages so dedup/status/
                               ranking/validation are byte-identical to v2
```

The experiment varies **only** the collector (Playwright vs Selenium) and the
parser (bs4 DOM vs regex). Everything else — schema, dedup key, coverage
statuses, hashing/privacy rules, output validation — is the shared v2 code.
A pytest parity suite asserts both parsers produce identical rows on
identical HTML.

## Compliance (identical to v2, enforced in code)

- Headed Chromium, stock Playwright browser, default fingerprint
- ❌ no stealth plugins, proxies, captcha/login bypass, anti-bot evasion
- ❌ no personal data, no host contact, no booking attempts
- ❌ no aggressive retries — any block/captcha/login wall is terminal for that
  city, recorded as `coverage_status = "blocked_or_unavailable"`
- ✅ polite delays (1.5s scroll steps, 8–15s between pages, 30–60s between cities)
- ✅ only the site's own visible pagination is followed
- ✅ URLs/titles stored as sha256 hashes only

## Dependencies

`requirements-scraping.txt` (separate from core and from Selenium):
playwright, beautifulsoup4, lxml. One-time `playwright install chromium`.

## Outputs (all gitignored)

```
data/external/airbnb_current_sample_playwright/
├── airbnb_current_price_sample_pilot.parquet   ← pilot (Amsterdam + Athens)
├── airbnb_current_price_sample_full.parquet    ← full run (only after approval)
├── run_summary.json
└── raw/{city}_p{n}_{date}.html                 ← snapshots (offline re-parse)
```

Same 16-column schema as v2; `scrape_method = "playwright_headed_no_evasion"`.

## Pilot design

| Parameter | Value |
|---|---|
| Cities | Amsterdam, Athens |
| Target | 100–200 deduplicated samples per city |
| Pages | ≤10 per city |
| Stay window | same v2 logic (next Monday +28d, 2 nights, 2 guests) |

## Pilot results

Run: **2026-07-03**, headed Chromium, stay window 2026-08-03 → 2026-08-05, 2 guests.
Output: `airbnb_current_price_sample_pilot.parquet` — **376 rows, both cities `ok`, 0 blocked, 0 price nulls.**

| City | Pages | Parsed | Dupes removed | Kept | Median/night (EGP) | Min | Max |
|------|-------|--------|---------------|------|--------------------|-----|-----|
| Amsterdam | 10 | 208 | 18 (8.7%) | 190 | 8,064 | 4,000 | 23,532 |
| Athens | 10 | 192 | 6 (3.1%) | 186 | 4,008 | 1,949 | 13,600 |

Currency EGP × 376 (locale-served, as in v2). `room_type` unknown × 376.
Collection time: **546 s (~9.1 min)** for 2 cities × 10 pages.

### Comparison with Selenium v2 (same 2 cities)

| Metric | Playwright + bs4 (pilot) | Selenium v2 |
|---|---|---|
| Rows kept (Amsterdam / Athens) | 190 / 186 | 118 / 112 |
| Pages per city | 10 | 6 |
| Rows per page (kept ÷ pages) | ~18.8 | ~19.2 |
| Duplicate rate (Amsterdam / Athens) | 8.7% / 3.1% | 16.9% / 6.7% |
| Price-null rate | 0% | 0% |
| Parsing quality | identical schema; parity test proves both parsers agree on fixtures | baseline |
| Currency / room_type | EGP / unknown | EGP / unknown |
| Median price (Amsterdam / Athens) | 8,064 / 4,008 | 7,524 / 3,826 |
| Collection speed | ~27 s per page (headed, polite) | ~35 s per page (headed, polite) |
| Stability | 20/20 pages OK, no blocks | 60/60 pages OK across full v2 run |

**Reading of the comparison:**

- **Parsing quality is equivalent.** The bs4 DOM parser and the v2 regex parser
  produce the identical 16-column row shape, share the same block-detection
  function, and are asserted equal by a parametrized parity test. Median prices
  differ only because the two runs sampled different (larger) result sets.
- **Playwright yields a lower duplicate rate** at the same per-page card yield —
  its pagination produced less page-to-page overlap in this pilot (8.7% vs 16.9%
  for Amsterdam). More usable unique rows per city as a result.
- **Speed is comparable**, slightly favouring Playwright per page; both are
  intentionally slowed by identical politeness delays, so this is not a
  throughput benchmark.
- **Stability was clean** for both; no captcha/login/blocks encountered.

### Recommendation

**Keep both — Playwright marked experimental; Selenium v2 remains the accepted
sample.** The pilot shows Playwright + bs4 is a viable, slightly more
duplicate-efficient path to a larger sample, with no loss of parsing quality
and identical compliance behaviour. It does not replace v2. Proceeding to the
full run (below) is reasonable *if* a larger current sample is wanted for the
dashboard; otherwise v2's 1,176 rows already satisfy the project need.

## Full-run design (pending pilot approval)

10 cities, ≤25 pages/city, up to 500 deduplicated samples per city
(~5,000 total ceiling). If Airbnb naturally exposes fewer unique results
per search, the run stops at what is available and the shortfall is
documented here — no workarounds.

Concretely, if approved:
- `build_playwright_sample --full` → `airbnb_current_price_sample_full.parquet`
- Per-city dedup on `source_url_hash` with the same `_validate` invariant.
- `run_summary.json` with per-city pages/parsed/removed/kept/status + timing.
- A coverage table appended here mirroring the v2 doc.
- **Realistic expectation:** the pilot yielded ~19 unique rows/page, and
  Airbnb search typically caps at ~15 pages before "Next" disappears, so a
  practical ceiling is closer to **~250–300 unique rows/city (~2,500–3,000
  total)** rather than the full 5,000. The 5,000 is a ceiling, not a promise;
  the run stops at what the site exposes and documents the shortfall.
- No generated data committed — parquet, snapshots, logs stay gitignored.

## Full-run design (pending pilot approval)

10 cities, ≤25 pages/city, up to 500 deduplicated samples per city
(~5,000 total ceiling). If Airbnb naturally exposes fewer unique results
per search, the run stops at what is available and the shortfall is
documented here — no workarounds.
