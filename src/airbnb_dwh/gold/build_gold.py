"""Phase 5 Gold orchestrator — build the star frames and (optionally) load them.

    python -m airbnb_dwh.gold.build_gold              # DRY RUN: build in memory,
                                                      # print shapes, touch NO database
    python -m airbnb_dwh.gold.build_gold --load       # connect to SQL Server and load
                                                      # (requires the CREATE scripts to
                                                      #  have been run first)

Default is a dry run on purpose: nothing connects to or writes to SQL Server
unless you pass --load. The CREATE DDL in sql/ must be executed manually first
(see docs/sql_runbook.md); this module only performs the LOAD.

Historical FactListing (51,707) and FactCurrentMarketSample (2,685) are built
from their parquets with deterministic surrogate keys. real_sum is never
altered; the two facts are never row-joined.
"""

from __future__ import annotations

import argparse

import pandas as pd

from airbnb_dwh.config import PROJECT_ROOT, path as cfg_path
from airbnb_dwh.logging_setup import get_logger

from . import dimensions as dim
from .load_current_sample import (
    prepare_current_staging,
    read_current_sample,
    read_current_sample_eur,
)

log = get_logger(__name__)

ENRICHED_PARQUET = cfg_path("silver") / "listings_enriched.parquet"
CITY_REFERENCE = PROJECT_ROOT / "data" / "reference" / "city_reference.csv"

EXPECTED_FACT_LISTING = 51_707
EXPECTED_FACT_CURRENT = 2_685


def build_frames() -> dict[str, pd.DataFrame]:
    """Build every Silver-staging, dimension, and fact frame from the parquets.

    Pure with respect to the database — no connection is opened here.
    """
    enriched = pd.read_parquet(ENRICHED_PARQUET)
    city_ref = pd.read_csv(CITY_REFERENCE)
    current = read_current_sample()          # EGP (audit)
    current_eur = read_current_sample_eur()  # EUR (canonical for comparison)

    dim_city = dim.build_dim_city(enriched, city_ref)
    dim_room_type = dim.build_dim_room_type()
    dim_host_profile = dim.build_dim_host_profile()
    dim_day_type = dim.build_dim_day_type(enriched)
    dim_location_band = dim.build_dim_location_band(enriched)
    dim_dataset_snapshot = dim.build_dim_dataset_snapshot()
    dim_current_snapshot = dim.build_dim_current_sample_snapshot()  # 2 rows: EGP(1) + EUR(2)

    fact_listing = dim.build_fact_listing(
        enriched, dim_city, dim_room_type, dim_host_profile,
        dim_day_type, dim_location_band,
        snapshot_sk=int(dim_dataset_snapshot["snapshot_sk"].iloc[0]),
    )
    # Phase 4G-b: 1:1 context extension, key-aligned with fact_listing (A-022)
    listing_location_context = dim.build_listing_location_context(enriched)
    # Reuse the same builder for both current facts; snapshot_sk distinguishes them.
    fact_current = dim.build_fact_current_market_sample(
        current, dim_city, dim_room_type, snapshot_sk=1,
    )
    fact_current_eur = dim.build_fact_current_market_sample(
        current_eur, dim_city, dim_room_type, snapshot_sk=2,
    )

    _validate(fact_listing, fact_current, fact_current_eur, enriched)
    _validate_context(listing_location_context, fact_listing, enriched)

    return {
        "silver_listings": enriched,
        "silver_current": prepare_current_staging(current),
        "silver_current_eur": prepare_current_staging(current_eur),
        "dim_city": dim_city,
        "dim_room_type": dim_room_type,
        "dim_host_profile": dim_host_profile,
        "dim_day_type": dim_day_type,
        "dim_location_band": dim_location_band,
        "dim_dataset_snapshot": dim_dataset_snapshot,
        "dim_current_sample_snapshot": dim_current_snapshot,
        "fact_listing": fact_listing,
        "listing_location_context": listing_location_context,
        "fact_current": fact_current,
        "fact_current_eur": fact_current_eur,
    }


def _validate(fact_listing: pd.DataFrame, fact_current: pd.DataFrame,
              fact_current_eur: pd.DataFrame, enriched: pd.DataFrame) -> None:
    """Hard invariants — raise before any load if violated."""
    if len(fact_listing) != EXPECTED_FACT_LISTING:
        raise ValueError(f"FactListing rows {len(fact_listing)} != {EXPECTED_FACT_LISTING}")
    if len(fact_current) != EXPECTED_FACT_CURRENT:
        raise ValueError(f"FactCurrentMarketSample rows {len(fact_current)} != {EXPECTED_FACT_CURRENT}")
    # EUR fact: additive, soft row count (a re-scrape may differ) but must be sane.
    if len(fact_current_eur) == 0:
        raise ValueError("FactCurrentMarketSampleEur is empty")
    if fact_current_eur["city_sk"].nunique() != 10:
        raise ValueError("FactCurrentMarketSampleEur must cover 10 cities")
    if set(fact_current_eur["currency"].dropna().unique()) != {"EUR"}:
        raise ValueError("FactCurrentMarketSampleEur must be EUR-only")
    for name, f in (("FactListing", fact_listing),
                    ("FactCurrentMarketSample", fact_current),
                    ("FactCurrentMarketSampleEur", fact_current_eur)):
        pk = "listing_sk" if name == "FactListing" else "current_sample_sk"
        fk_cols = [c for c in f.columns if c.endswith("_sk") and c != pk]
        for c in fk_cols:
            if f[c].isna().any():
                raise ValueError(f"{name}.{c} has unresolved (NULL) foreign keys")
    rs_min = round(float(fact_listing["real_sum"].min()), 2)
    rs_max = round(float(fact_listing["real_sum"].max()), 2)
    if (rs_min, rs_max) != (34.78, 18_545.45):
        raise ValueError(f"real_sum changed: [{rs_min}, {rs_max}]")
    # current facts must stay separate: no historical lineage leaked across
    for f in (fact_current, fact_current_eur):
        if "source_row_id" in f.columns:
            raise ValueError("current fact must not carry historical lineage columns")


def _validate_context(ctx: pd.DataFrame, fact_listing: pd.DataFrame,
                      enriched: pd.DataFrame) -> None:
    """Phase 4G-b invariants for the 1:1 location-context extension (A-022)."""
    if len(ctx) != len(fact_listing):
        raise ValueError(f"context rows {len(ctx)} != fact rows {len(fact_listing)}")
    if not ctx["listing_sk"].equals(fact_listing["listing_sk"]):
        raise ValueError("context listing_sk not identical to FactListing keys")
    allowed = {"ok_300m", "ok_500m", "ok_1000m", "insufficient_neighbors"}
    if not set(ctx["ia_context_coverage_status"].unique()) <= allowed:
        raise ValueError("unexpected ia_context_coverage_status value")
    # currency is a row-consistent companion of the local price (A-011)
    if not (ctx["ia_context_price_currency"].isna()
            == ctx["ia_context_median_price_local_current"].isna()).all():
        raise ValueError("price currency present without price (or vice versa)")
    idx = ctx["ia_context_price_index_city_current"].dropna()
    if not (idx > 0).all():
        raise ValueError("non-positive price index values")
    # Paris price gap must propagate, never be filled (A-013)
    city_sorted = (enriched.sort_values(["source_file", "source_row_id"])
                   .reset_index(drop=True)["city"].str.lower())
    paris = ctx[city_sorted == "paris"]
    if paris["ia_context_median_price_local_current"].notna().any() \
            or paris["ia_context_price_index_city_current"].notna().any():
        raise ValueError("Paris context price/index must be NULL (A-013)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--load", action="store_true",
                        help="connect to SQL Server and load (default: dry run only)")
    args = parser.parse_args()

    log.info("=== Phase 5 Gold build (%s) ===", "LOAD" if args.load else "DRY RUN")
    frames = build_frames()

    for name, df in frames.items():
        log.info("  %-30s %6d rows x %2d cols", name, len(df), df.shape[1])

    if not args.load:
        log.info("Dry run complete — no database was touched. "
                 "Re-run with --load after executing the CREATE scripts.")
        return

    from .load_sqlserver import get_engine, load_all
    engine = get_engine()
    load_all(engine, frames)
    log.info("Load finished. Run the sql/quality checks to verify.")


if __name__ == "__main__":
    main()
