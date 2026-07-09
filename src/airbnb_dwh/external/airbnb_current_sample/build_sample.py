"""Phase 4B orchestrator — collect, parse, dedupe, validate, write the current price sample.

Run manually (never called by the pipeline):
    python -m airbnb_dwh.external.airbnb_current_sample.build_sample
    python -m airbnb_dwh.external.airbnb_current_sample.build_sample --from-snapshots

--from-snapshots re-parses the raw HTML saved by a previous collection run —
zero network requests. Use it after a parser fix instead of re-visiting the
site; the snapshots are the source of truth for what was actually served.

Outputs (all gitignored):
    data/external/airbnb_current_sample/airbnb_current_price_sample.parquet
    data/external/airbnb_current_sample/run_summary.json

One row per parsed search result after per-city deduplication; blocked or
unavailable cities emit exactly one status row so per-city coverage is always
auditable. Duplicates arise because pagination pages can overlap — they are
removed on source_url_hash (fallback: listing_title_hash + price).

This module never reads or writes listings_master.parquet or
listings_enriched.parquet — historical real_sum values cannot be affected.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import time
from datetime import date
from typing import Any

import pandas as pd

from airbnb_dwh.logging_setup import get_logger

from .config import (
    COVERAGE_BLOCKED,
    COVERAGE_OK,
    COVERAGE_PARTIAL,
    KNOWN_CITIES,
    OUTPUT_COLUMNS,
    SCRAPE_METHOD,
    SOURCE_NAME,
    SamplingConfig,
    load_cities,
    load_sampling_config,
    search_url,
    stay_dates,
)
from .parse_results import parse_city_page

log = get_logger(__name__)

CityStats = dict[str, Any]  # pages / before_dedup / duplicates_removed / after_dedup / status


def _status_row(city: str, check_in: date, check_out: date,
                cfg: SamplingConfig, reason: str,
                scrape_date: date | None = None,
                scrape_method: str = SCRAPE_METHOD) -> dict:
    """The single audit row emitted for a blocked/unavailable city."""
    return {
        "city": city, "room_type": None,
        "scrape_date": scrape_date or date.today(), "check_in_date": check_in,
        "check_out_date": check_out, "guests": cfg.guests,
        "current_price": None, "currency": None, "price_per_night": None,
        "source_name": SOURCE_NAME, "source_url_hash": None,
        "listing_title_hash": None, "sample_rank": None,
        "scrape_method": scrape_method,
        "coverage_status": COVERAGE_BLOCKED, "notes": reason,
    }


def _dedupe_rows(rows: list[dict]) -> list[dict]:
    """Drop duplicate listings within one city, keeping first-seen order.

    Key: source_url_hash when present, else (listing_title_hash, price).
    Rows with neither hash are kept unconditionally — no key means no safe
    way to call two of them the same listing.
    """
    seen: set = set()
    out: list[dict] = []
    for r in rows:
        if r.get("source_url_hash"):
            key = ("url", r["source_url_hash"])
        elif r.get("listing_title_hash"):
            key = ("title", r["listing_title_hash"], r.get("current_price"))
        else:
            out.append(r)
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def _rows_from_pages(
    city: str,
    page_htmls: list[str],
    cfg: SamplingConfig,
    check_in: date,
    check_out: date,
    scrape_date: date,
    parse_fn=parse_city_page,
    scrape_method: str = SCRAPE_METHOD,
) -> tuple[list[dict], CityStats]:
    """Parse all of one city's pages into final, deduplicated output rows.

    parse_fn/scrape_method are injectable so the experimental Phase 4C
    Playwright+bs4 builder reuses this exact assembly/dedup/status logic;
    the defaults keep Selenium v2 behaviour byte-identical.
    """
    parsed: list[dict] = []
    block_reason: str | None = None

    for page_no, html in enumerate(page_htmls, start=1):
        rows, reason = parse_fn(html, cfg.nights)
        if reason is not None:
            if page_no == 1:
                block_reason = reason
            else:
                # Later page blocked: keep what earlier pages yielded.
                log.warning("Airbnb sample: %s p%d — block marker (%s), keeping "
                            "earlier pages", city, page_no, reason)
            break
        parsed.extend(rows)

    stats: CityStats = {"pages": len(page_htmls), "before_dedup": len(parsed)}

    if not parsed:
        reason = block_reason or (
            "no snapshot found for offline reparse" if not page_htmls
            else "no result cards parseable"
        )
        log.warning("Airbnb sample: %s — BLOCKED/UNAVAILABLE (%s)", city, reason)
        stats.update({"duplicates_removed": 0, "after_dedup": 0,
                      "status": COVERAGE_BLOCKED})
        return [_status_row(city, check_in, check_out, cfg, reason, scrape_date,
                            scrape_method)], stats

    deduped = _dedupe_rows(parsed)
    stats["duplicates_removed"] = len(parsed) - len(deduped)
    deduped = deduped[: cfg.max_results_per_city]

    status = (COVERAGE_OK if len(deduped) >= cfg.min_results_per_city
              else COVERAGE_PARTIAL)
    for rank, row in enumerate(deduped, start=1):
        row.update({
            "city": city, "scrape_date": scrape_date,
            "check_in_date": check_in, "check_out_date": check_out,
            "guests": cfg.guests, "source_name": SOURCE_NAME,
            "scrape_method": scrape_method, "coverage_status": status,
            "sample_rank": rank,   # order across pages after dedup
        })

    stats.update({"after_dedup": len(deduped), "status": status})
    log.info("Airbnb sample: %s — %d pages, %d parsed, %d dupes removed, "
             "%d kept (%s)", city, stats["pages"], stats["before_dedup"],
             stats["duplicates_removed"], len(deduped), status)
    return deduped, stats


def _collect_all(cfg: SamplingConfig) -> tuple[list[dict], dict[str, CityStats]]:
    """Visit each city once, in order, single pass. Returns rows + per-city stats."""
    from .selenium_collect import collect_city_pages, create_driver

    check_in, check_out = stay_dates(cfg)
    log.info("Airbnb sample: stay window %s → %s, guests=%d, up to %d pages/city",
             check_in, check_out, cfg.guests, cfg.pages_per_city)

    # Persist the run parameters so --from-snapshots reparses stay faithful
    # to the window that was actually requested, not a recomputed one.
    cfg.raw_dir.mkdir(parents=True, exist_ok=True)
    (cfg.raw_dir / "run_meta.json").write_text(json.dumps({
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(),
        "guests": cfg.guests, "collected_on": date.today().isoformat(),
    }), encoding="utf-8")

    cities = load_cities()
    driver = create_driver(cfg)
    all_rows: list[dict] = []
    all_stats: dict[str, CityStats] = {}

    try:
        for i, entry in enumerate(cities):
            city = entry["city"]
            url = search_url(city, entry["country"], check_in, check_out, cfg.guests)

            try:
                page_htmls = collect_city_pages(driver, city, url, cfg)
            except Exception as exc:  # page load failure, driver crash, etc.
                log.warning("Airbnb sample: %s — collection failed: %s", city, exc)
                page_htmls = []

            rows, stats = _rows_from_pages(
                city, page_htmls, cfg, check_in, check_out, date.today()
            )
            all_rows.extend(rows)
            all_stats[city] = stats

            if i < len(cities) - 1:
                pause = random.uniform(*cfg.inter_city_sleep_s)
                log.info("Airbnb sample: sleeping %.0fs before next city", pause)
                time.sleep(pause)
    finally:
        driver.quit()

    return all_rows, all_stats


def _reparse_snapshots(cfg: SamplingConfig) -> tuple[list[dict], dict[str, CityStats]]:
    """Rebuild all rows from saved raw HTML — zero network requests."""
    meta_path = cfg.raw_dir / "run_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        check_in = date.fromisoformat(meta["check_in"])
        check_out = date.fromisoformat(meta["check_out"])
    else:
        check_in, check_out = stay_dates(cfg)  # same-day reparse yields identical dates

    all_rows: list[dict] = []
    all_stats: dict[str, CityStats] = {}

    for entry in load_cities():
        city = entry["city"]
        # v2 snapshots: {city}_p{n}_{date}.html ; v1 legacy: {city}_{date}.html
        snapshots = sorted(cfg.raw_dir.glob(f"{city}_*.html"))
        dates = sorted({
            m.group(1) for s in snapshots
            if (m := re.search(r"_(\d{4}-\d{2}-\d{2})\.html$", s.name))
        })
        if not dates:
            rows, stats = _rows_from_pages(city, [], cfg, check_in, check_out, date.today())
        else:
            latest = dates[-1]
            latest_snaps = [s for s in snapshots if s.name.endswith(f"_{latest}.html")]

            def _page_no(p) -> int:
                m = re.search(r"_p(\d+)_", p.name)
                return int(m.group(1)) if m else 1  # legacy single file = page 1

            latest_snaps.sort(key=_page_no)
            htmls = [s.read_text(encoding="utf-8") for s in latest_snaps]
            rows, stats = _rows_from_pages(
                city, htmls, cfg, check_in, check_out, date.fromisoformat(latest)
            )
        all_rows.extend(rows)
        all_stats[city] = stats

    return all_rows, all_stats


def _to_dataframe(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    df["guests"] = df["guests"].astype("int8")
    df["current_price"] = df["current_price"].astype("float32")
    df["price_per_night"] = df["price_per_night"].astype("float32")
    df["sample_rank"] = df["sample_rank"].astype("Int16")
    for col in ("scrape_date", "check_in_date", "check_out_date"):
        df[col] = pd.to_datetime(df[col])
    return df


def _validate(df: pd.DataFrame) -> None:
    unknown = set(df["city"].unique()) - KNOWN_CITIES
    if unknown:
        raise ValueError(f"Unknown cities in sample: {unknown}")
    priced = df["current_price"].notna()
    if df.loc[priced, "currency"].isna().any():
        raise ValueError("Rows with a price but no currency — parse bug")
    if df["coverage_status"].isna().any():
        raise ValueError("coverage_status must be populated on every row")
    # Dedup invariant: within a city, every url hash appears at most once
    with_url = df[df["source_url_hash"].notna()]
    if with_url.duplicated(subset=["city", "source_url_hash"]).any():
        raise ValueError("Duplicate source_url_hash within a city — dedup bug")


def _write_run_summary(cfg: SamplingConfig, df: pd.DataFrame,
                       stats: dict[str, CityStats], mode: str) -> None:
    summary = {
        "mode": mode,
        "run_date": date.today().isoformat(),
        "scrape_date": str(df["scrape_date"].dt.date.max()),
        "check_in": str(df["check_in_date"].dt.date.iloc[0]),
        "check_out": str(df["check_out_date"].dt.date.iloc[0]),
        "guests": int(df["guests"].iloc[0]),
        "config": {
            "pages_per_city": cfg.pages_per_city,
            "max_results_per_city": cfg.max_results_per_city,
            "min_results_per_city": cfg.min_results_per_city,
        },
        "total_rows": int(len(df)),
        "total_duplicates_removed": int(sum(
            s.get("duplicates_removed", 0) for s in stats.values()
        )),
        "cities": stats,
    }
    path = cfg.cache_dir / "run_summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log.info("Wrote run summary: %s", path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-snapshots", action="store_true",
        help="re-parse saved raw HTML instead of visiting the site (zero requests)",
    )
    args = parser.parse_args()

    cfg = load_sampling_config()
    cfg.cache_dir.mkdir(parents=True, exist_ok=True)

    log.info("=== Phase 4B: Airbnb current price sample collection ===")
    if args.from_snapshots:
        log.info("Mode: OFFLINE reparse of saved snapshots — no network requests.")
        rows, stats = _reparse_snapshots(cfg)
        mode = "offline_reparse"
    else:
        log.info("Compliance: headed browser, no evasion; any block stops that city.")
        rows, stats = _collect_all(cfg)
        mode = "live_collection"
    df = _to_dataframe(rows)
    _validate(df)

    df.to_parquet(cfg.output_path, compression="snappy", index=False)
    log.info("Wrote %s (%d rows)", cfg.output_path, len(df))
    _write_run_summary(cfg, df, stats, mode)

    summary = df.groupby("city").agg(
        results=("sample_rank", "count"),
        status=("coverage_status", "first"),
        median_price_night=("price_per_night", "median"),
    )
    for city, r in summary.iterrows():
        log.info("  %-10s %3d results | %-24s | median/night %s",
                 city, r["results"], r["status"],
                 f"{r['median_price_night']:.0f}" if pd.notna(r["median_price_night"]) else "—")


if __name__ == "__main__":
    main()
