"""Phase 4F builder — zero-network listing-feature parquet.

Run manually (never called by the pipeline):
    python -m airbnb_dwh.external.airbnb_current_sample.build_listing_features

Re-parses the SAVED Phase 4D search snapshots (raw_eur/, 2026-07-04) with
BeautifulSoup, joins card-level features onto the existing canonical EUR
sample (read strictly read-only) via source_url_hash, and writes two ADDITIVE
outputs (both gitignored):

    airbnb_current_listing_features_eur.parquet   one row per EUR sample row
    listing_feature_coverage_report.json          per-city field coverage

Guarantees:
  - ZERO network requests — input is files already on disk.
  - The price-sample parquet, the EGP artifacts, Silver/Gold, and historical
    real_sum are never touched (this module only ever writes the two paths
    above, and refuses to run if they collide with the sample path).
  - No raw URLs, room ids, or titles are stored — hashes only (A-021).
  - Missing fields stay NULL with coverage stats; nothing is imputed.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from airbnb_dwh.logging_setup import get_logger

from .config import (
    EUR_SAMPLE_PARQUET,
    FEATURE_SCRAPE_METHOD,
    KNOWN_CITIES,
    LISTING_FEATURE_COVERAGE_JSON,
    LISTING_FEATURES_PARQUET,
    RAW_EUR_DIR,
)
from .parse_card_features import parse_features_page, parse_page1_coordinates

log = get_logger(__name__)

_SNAP_RE = re.compile(r"^([a-z]+)_p(\d+)_(\d{4}-\d{2}-\d{2})\.html$")

FEATURE_COLUMNS = [
    "city", "source_url_hash", "listing_title_hash", "sample_rank",
    "feature_scrape_date", "feature_scrape_method",
    "feature_coverage_status", "feature_notes",
    "current_rating", "current_reviews_count",
    "current_property_type", "current_location_label",
    "current_bedrooms", "current_beds", "current_bed_type_text",
    "current_bathrooms_text",
    "current_is_superhost_badge", "current_guest_favorite_badge",
    "current_lat", "current_lng", "current_location_precision",
]

# Columns whose non-null share is reported per city in the coverage JSON.
_COVERAGE_FIELDS = [
    "current_rating", "current_reviews_count", "current_property_type",
    "current_location_label", "current_bedrooms", "current_beds",
    "current_bathrooms_text", "current_lat",
]

LOCATION_PRECISION = "airbnb_search_approximate_page1_only"


def collect_features(raw_dir: Path) -> tuple[dict, dict, str | None, Counter]:
    """Parse every saved snapshot once.

    Returns (features_by_hash, coords_by_hash, snapshot_date, stats).
    First occurrence of a hash wins — duplicate cards across pages carry
    identical feature values, mirroring the sample build's dedup.
    """
    features: dict[str, dict[str, Any]] = {}
    coords: dict[str, tuple[float, float]] = {}
    snap_date: str | None = None
    stats: Counter = Counter()

    def _order(p: Path) -> tuple[str, int]:
        m = _SNAP_RE.match(p.name)
        return (m.group(1), int(m.group(2))) if m else (p.name, 0)

    for path in sorted(raw_dir.glob("*.html"), key=_order):
        m = _SNAP_RE.match(path.name)
        if not m:
            stats["skipped_files"] += 1
            continue
        city, page, file_date = m.group(1), int(m.group(2)), m.group(3)
        if city not in KNOWN_CITIES:
            log.warning("Skipping snapshot with unknown city: %s", path.name)
            stats["skipped_files"] += 1
            continue
        snap_date = max(snap_date, file_date) if snap_date else file_date

        html = path.read_text(encoding="utf-8")
        rows, block_reason = parse_features_page(html)
        if block_reason is not None:
            stats["blocked_pages"] += 1
            continue
        stats["pages_parsed"] += 1

        for row in rows:
            stats["cards_seen"] += 1
            url_hash = row["source_url_hash"]
            if not url_hash:
                stats["cards_without_room_link"] += 1
                continue
            if url_hash in features:
                stats["duplicate_cards"] += 1
                continue
            features[url_hash] = {**row, "city": city}

        if page == 1:  # deferred-state JSON is server-rendered on page 1 only
            page1 = parse_page1_coordinates(html)
            coords.update(page1)
            stats["page1_coordinates"] += len(page1)

    return features, coords, snap_date, stats


def build_feature_frame(sample: pd.DataFrame, features: dict, coords: dict,
                        snap_date: str | None, stats: Counter) -> pd.DataFrame:
    """One output row per EUR-sample row, aligned by source_url_hash."""
    rows: list[dict[str, Any]] = []
    for s in sample.itertuples(index=False):
        f = features.get(s.source_url_hash)
        latlng = coords.get(s.source_url_hash)
        row: dict[str, Any] = {
            "city": s.city,
            "source_url_hash": s.source_url_hash,
            "listing_title_hash": s.listing_title_hash,
            "sample_rank": s.sample_rank,
            "feature_scrape_date": snap_date,
            "feature_scrape_method": FEATURE_SCRAPE_METHOD,
            "feature_coverage_status": "ok" if f else "no_card_match",
            "feature_notes": None,
            "current_lat": latlng[0] if latlng else None,
            "current_lng": latlng[1] if latlng else None,
            "current_location_precision": LOCATION_PRECISION if latlng else None,
        }
        if f:
            if f["city"] != s.city:
                stats["city_mismatches"] += 1
            if (f["listing_title_hash"] and s.listing_title_hash
                    and f["listing_title_hash"] != s.listing_title_hash):
                stats["title_hash_mismatches"] += 1
            for col in FEATURE_COLUMNS:
                if col.startswith("current_") and col in f:
                    row[col] = f[col]
            if row.get("current_rating") is None:
                row["feature_notes"] = "no rating displayed on card (likely new listing)"
        else:
            stats["sample_rows_without_card"] += 1
            row["feature_notes"] = "no saved search card matched this row's url hash"
        rows.append(row)

    df = pd.DataFrame(rows, columns=FEATURE_COLUMNS)
    return df.astype({
        "sample_rank": "int16",
        "current_rating": "float64",
        "current_reviews_count": "Int32",
        "current_bedrooms": "Int16",
        "current_beds": "Int16",
        "current_is_superhost_badge": "boolean",
        "current_guest_favorite_badge": "boolean",
        "current_lat": "float64",
        "current_lng": "float64",
    })


def coverage_report(df: pd.DataFrame, stats: Counter,
                    snap_date: str | None) -> dict[str, Any]:
    def _cov(frame: pd.DataFrame) -> dict[str, Any]:
        n = len(frame)
        out: dict[str, Any] = {"rows": n}
        for col in _COVERAGE_FIELDS:
            out[f"{col}_coverage"] = round(float(frame[col].notna().mean()), 4) if n else 0.0
        out["superhost_badge_share"] = round(
            float(frame["current_is_superhost_badge"].fillna(False).mean()), 4) if n else 0.0
        out["guest_favorite_badge_share"] = round(
            float(frame["current_guest_favorite_badge"].fillna(False).mean()), 4) if n else 0.0
        out["matched_rows"] = int((frame["feature_coverage_status"] == "ok").sum())
        return out

    return {
        "phase": "4f_listing_feature_reparse",
        "feature_scrape_method": FEATURE_SCRAPE_METHOD,
        "snapshot_date": snap_date,
        "network_requests": 0,
        "parse_stats": dict(stats),
        "overall": _cov(df),
        "per_city": {city: _cov(g) for city, g in df.groupby("city", sort=True)},
        "notes": [
            "Badge columns mean 'badge displayed on the search card', not host-API truth.",
            "Coordinates come from the page-1 deferred-state JSON only and are "
            "approximate by design; never usable for listing identity (A-021).",
            "NULLs are honest gaps — no imputation anywhere.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_EUR_DIR)
    parser.add_argument("--sample", type=Path, default=EUR_SAMPLE_PARQUET)
    parser.add_argument("--out", type=Path, default=LISTING_FEATURES_PARQUET)
    parser.add_argument("--report", type=Path, default=LISTING_FEATURE_COVERAGE_JSON)
    args = parser.parse_args()

    if args.out.resolve() == args.sample.resolve():
        raise SystemExit("Refusing to run: output path equals the sample parquet.")

    log.info("=== Phase 4F: listing-feature re-parse (ZERO network) ===")
    log.info("Snapshots: %s | sample (read-only): %s", args.raw_dir, args.sample)

    sample = pd.read_parquet(args.sample)  # read-only; never written back
    features, coords, snap_date, stats = collect_features(args.raw_dir)
    log.info("Parsed %d pages: %d cards, %d unique listings, %d page-1 coordinates",
             stats["pages_parsed"], stats["cards_seen"], len(features), len(coords))

    df = build_feature_frame(sample, features, coords, snap_date, stats)
    matched = int((df["feature_coverage_status"] == "ok").sum())
    log.info("Join: %d of %d sample rows matched (%.1f%%)",
             matched, len(df), 100 * matched / len(df))
    if matched < len(df):
        log.warning("%d sample rows had no matching card — statuses recorded, "
                    "nothing imputed", len(df) - matched)

    report = coverage_report(df, stats, snap_date)
    df.to_parquet(args.out, compression="snappy", index=False)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("Wrote %s (%d rows) and %s", args.out, len(df), args.report)

    for city, cov in report["per_city"].items():
        log.info("  %-10s rows=%d rating=%.0f%% beds=%.0f%% baths=%.0f%% coords=%.0f%%",
                 city, cov["rows"], 100 * cov["current_rating_coverage"],
                 100 * cov["current_beds_coverage"],
                 100 * cov["current_bathrooms_text_coverage"],
                 100 * cov["current_lat_coverage"])


if __name__ == "__main__":
    main()
