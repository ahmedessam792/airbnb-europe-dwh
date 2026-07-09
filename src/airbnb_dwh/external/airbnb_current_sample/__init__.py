"""Phase 4B — Airbnb current price sample collection (OPTIONAL module).

This package is deliberately isolated from the production pipeline:
  - It is NOT imported by build_external.py or any other pipeline module.
  - Its output (airbnb_current_price_sample.parquet) is a SEPARATE current
    market sample — it is never merged into listings_enriched.parquet and
    never row-joined to the historical Kaggle listings (no listing_id exists).
  - Historical real_sum values are never touched by this module.

Run manually with:
    python -m airbnb_dwh.external.airbnb_current_sample.build_sample

Requires the optional Selenium dependencies:
    pip install -r requirements-selenium.txt

Compliance policy (hard rules, see docs/airbnb_current_price_sample.md):
  no login, no captcha bypass, no anti-bot evasion of any kind. Any block,
  captcha, or login wall stops collection for that city and is recorded as
  coverage_status = "blocked_or_unavailable".
"""
