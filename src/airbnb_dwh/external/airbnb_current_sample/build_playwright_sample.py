"""Phase 4C experimental orchestrator — Playwright + BeautifulSoup current price sample.

Run manually (never called by the pipeline):
    python -m airbnb_dwh.external.airbnb_current_sample.build_playwright_sample            # pilot
    python -m airbnb_dwh.external.airbnb_current_sample.build_playwright_sample --full     # 10 cities
    python -m airbnb_dwh.external.airbnb_current_sample.build_playwright_sample --from-snapshots

Default mode is the PILOT: Amsterdam + Athens only, up to 200 deduplicated
samples per city. The --full run (10 cities, up to 500/city, ~5,000 total)
must not be started until the pilot is reviewed and approved.

Outputs (all gitignored), separate from the accepted Selenium v2 output:
    data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_pilot.parquet
    data/external/airbnb_current_sample_playwright/airbnb_current_price_sample_full.parquet
    data/external/airbnb_current_sample_playwright/run_summary.json

Reuses build_sample's assembly logic (_rows_from_pages with the bs4 parser
injected) so dedup, coverage status, ranking, validation, and the output
schema are byte-identical to Selenium v2 — the experiment varies ONLY the
collector (Playwright vs Selenium) and the parser (bs4 vs regex).

This module never reads or writes listings_master.parquet or
listings_enriched.parquet — historical real_sum values cannot be affected.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import time
from datetime import date

from airbnb_dwh.config import PROJECT_ROOT
from airbnb_dwh.logging_setup import get_logger

from .build_sample import (
    CityStats,
    _rows_from_pages,
    _to_dataframe,
    _validate,
)
from .bs4_parse_results import parse_city_page_bs4
from .config import (
    SamplingConfig,
    load_cities,
    load_sampling_config,
    search_url,
    stay_dates,
)

log = get_logger(__name__)

SCRAPE_METHOD_4C = "playwright_headed_no_evasion"
PILOT_CITIES = ("amsterdam", "athens")
PILOT_MAX_PER_CITY = 200
PILOT_PAGES_PER_CITY = 10
FULL_MAX_PER_CITY = 500
FULL_PAGES_PER_CITY = 25   # ~20-24 usable cards per page → up to ~500/city

_CACHE_DIR = PROJECT_ROOT / "data" / "external" / "airbnb_current_sample_playwright"


def _experiment_config(full: bool, currency: str | None = None
                       ) -> tuple[SamplingConfig, list[dict[str, str]], str]:
    """SamplingConfig + city list + output filename for pilot or full mode.

    When `currency` is set (e.g. "EUR"), the run is additive and isolated from
    the default (EGP) run: snapshots go to raw_{cur}/, and the output filename
    carries a _{cur} infix so the committed EGP artifacts are never overwritten.
    """
    base = load_sampling_config()
    cities = load_cities()
    cur_infix = f"{currency.lower()}_" if currency else ""
    raw_dirname = f"raw_{currency.lower()}" if currency else "raw"
    common = dict(cache_dir=_CACHE_DIR, display_currency=currency, raw_dirname=raw_dirname)
    if full:
        cfg = dataclasses.replace(
            base, max_results_per_city=FULL_MAX_PER_CITY,
            pages_per_city=FULL_PAGES_PER_CITY, **common,
        )
        return cfg, cities, f"airbnb_current_price_sample_{cur_infix}full.parquet"
    cfg = dataclasses.replace(
        base, max_results_per_city=PILOT_MAX_PER_CITY,
        pages_per_city=PILOT_PAGES_PER_CITY, **common,
    )
    return (cfg, [c for c in cities if c["city"] in PILOT_CITIES],
            f"airbnb_current_price_sample_{cur_infix}pilot.parquet")


def _collect(cfg: SamplingConfig, cities: list[dict[str, str]],
             check_in: date, check_out: date) -> tuple[list[dict], dict[str, CityStats], float]:
    from .playwright_collect import collect_all_cities_playwright

    cfg.raw_dir.mkdir(parents=True, exist_ok=True)
    (cfg.raw_dir / "run_meta.json").write_text(json.dumps({
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(),
        "guests": cfg.guests, "collected_on": date.today().isoformat(),
    }), encoding="utf-8")

    urls = {
        c["city"]: search_url(c["city"], c["country"], check_in, check_out,
                              cfg.guests, currency=cfg.display_currency)
        for c in cities
    }

    t0 = time.monotonic()
    pages_by_city = collect_all_cities_playwright(cities, urls, cfg)
    elapsed = time.monotonic() - t0

    all_rows: list[dict] = []
    all_stats: dict[str, CityStats] = {}
    for entry in cities:
        city = entry["city"]
        rows, stats = _rows_from_pages(
            city, pages_by_city.get(city, []), cfg, check_in, check_out,
            date.today(), parse_fn=parse_city_page_bs4,
            scrape_method=SCRAPE_METHOD_4C,
        )
        all_rows.extend(rows)
        all_stats[city] = stats
    return all_rows, all_stats, elapsed


def _reparse(cfg: SamplingConfig, cities: list[dict[str, str]],
             check_in: date, check_out: date) -> tuple[list[dict], dict[str, CityStats], float]:
    """Offline re-parse of this experiment's saved snapshots — zero requests."""
    all_rows: list[dict] = []
    all_stats: dict[str, CityStats] = {}
    for entry in cities:
        city = entry["city"]
        snaps = sorted(cfg.raw_dir.glob(f"{city}_p*.html"))

        def _page_no(p) -> int:
            m = re.search(r"_p(\d+)_", p.name)
            return int(m.group(1)) if m else 1

        snaps.sort(key=_page_no)
        htmls = [s.read_text(encoding="utf-8") for s in snaps]
        scrape = date.today()
        if snaps and (m := re.search(r"_(\d{4}-\d{2}-\d{2})\.html$", snaps[0].name)):
            scrape = date.fromisoformat(m.group(1))
        rows, stats = _rows_from_pages(
            city, htmls, cfg, check_in, check_out, scrape,
            parse_fn=parse_city_page_bs4, scrape_method=SCRAPE_METHOD_4C,
        )
        all_rows.extend(rows)
        all_stats[city] = stats
    return all_rows, all_stats, 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="10 cities, up to 500/city — ONLY after pilot approval")
    parser.add_argument("--from-snapshots", action="store_true",
                        help="re-parse saved raw HTML (zero network requests)")
    parser.add_argument("--currency", default=None,
                        help="request a display currency (e.g. EUR); additive, "
                             "writes _<cur>-suffixed outputs to raw_<cur>/")
    args = parser.parse_args()

    cfg, cities, out_name = _experiment_config(args.full, args.currency)
    cfg.cache_dir.mkdir(parents=True, exist_ok=True)
    check_in, check_out = stay_dates(cfg)

    mode = "full" if args.full else "pilot"
    cur_label = cfg.display_currency or "locale-default"
    log.info("=== Phase 4C/4D (EXPERIMENTAL): Playwright+bs4 sample — %s mode, currency=%s ===",
             mode, cur_label)
    log.info("Cities: %s | target ≤%d/city over ≤%d pages | window %s → %s",
             [c["city"] for c in cities], cfg.max_results_per_city,
             cfg.pages_per_city, check_in, check_out)

    if args.from_snapshots:
        log.info("Mode: OFFLINE reparse — no network requests.")
        rows, stats, elapsed = _reparse(cfg, cities, check_in, check_out)
    else:
        log.info("Compliance: headed Chromium, no evasion; any block stops that city.")
        rows, stats, elapsed = _collect(cfg, cities, check_in, check_out)

    df = _to_dataframe(rows)
    _validate(df)

    out_path = cfg.cache_dir / out_name
    df.to_parquet(out_path, compression="snappy", index=False)
    log.info("Wrote %s (%d rows)", out_path, len(df))

    summary = {
        "experiment": "phase_4c_playwright_bs4",
        "mode": mode,
        "requested_currency": cfg.display_currency,
        "run_date": date.today().isoformat(),
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(),
        "guests": cfg.guests,
        "collection_seconds": round(elapsed, 1),
        "config": {
            "pages_per_city": cfg.pages_per_city,
            "max_results_per_city": cfg.max_results_per_city,
            "min_results_per_city": cfg.min_results_per_city,
        },
        "total_rows": int(len(df)),
        "total_duplicates_removed": int(sum(
            s.get("duplicates_removed", 0) for s in stats.values()
        )),
        "observed_currencies": (df["currency"].value_counts(dropna=False).to_dict()
                                if "currency" in df.columns else {}),
        "cities": stats,
    }
    summary_name = f"run_summary_{cfg.display_currency.lower()}.json" if cfg.display_currency else "run_summary.json"
    (cfg.cache_dir / summary_name).write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )

    for city, s in stats.items():
        log.info("  %-10s pages=%d parsed=%d dupes=%d kept=%d (%s)",
                 city, s["pages"], s["before_dedup"],
                 s.get("duplicates_removed", 0), s.get("after_dedup", 0),
                 s.get("status"))


if __name__ == "__main__":
    main()
