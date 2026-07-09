"""Phase 4C experimental — Playwright collection, same compliance posture as Selenium v2.

Deliberately detectable, exactly like the v2 collector: headed Chromium with
Playwright's stock browser and default fingerprint, no stealth plugins, no
proxies, no cookies imported, plain clicks on the site's own visible "Next"
pagination. Any captcha / login wall / block is a terminal state for that
city — recorded, never worked around, never retried.

Every page is snapshotted to the experiment's own raw/ directory so parsing
(bs4_parse_results) is re-runnable offline without a second site visit.

Requires playwright from requirements-scraping.txt plus a one-time
`playwright install chromium`. Never imported by the pipeline or by the
Selenium v2 collector.
"""

from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

from airbnb_dwh.logging_setup import get_logger

from .config import SamplingConfig

log = get_logger(__name__)

_SCROLL_STEPS = 8            # gentle page scrolls to let lazy cards render
_SCROLL_PAUSE_S = 1.5


def collect_all_cities_playwright(
    cities: list[dict[str, str]],
    urls: dict[str, str],
    cfg: SamplingConfig,
) -> dict[str, list[str]]:
    """Visit each city once and return {city: [page1_html, page2_html, ...]}.

    One browser context for the whole run; one pass; polite pauses between
    pages and cities. Collection failures yield an empty page list for that
    city — classified downstream as blocked_or_unavailable.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ImportError(
            "Playwright missing. This experimental module requires:\n"
            "    pip install -r requirements-scraping.txt\n"
            "    playwright install chromium"
        ) from exc

    results: dict[str, list[str]] = {}

    with sync_playwright() as pw:
        # Headed on purpose — no stealth args, default user agent.
        browser = pw.chromium.launch(headless=False)
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.set_default_timeout(cfg.card_wait_timeout_s * 1000)

        # Optional: request a display currency via a one-time public homepage
        # visit (no login, no evasion). This sets the site's currency preference
        # cookie for the context; each search URL also carries &currency=.
        if cfg.display_currency:
            try:
                log.info("Airbnb 4C: setting display currency to %s via homepage",
                         cfg.display_currency)
                page.goto(f"https://www.airbnb.com/?currency={cfg.display_currency}",
                          wait_until="domcontentloaded")
                time.sleep(3)
            except Exception as exc:
                log.warning("Airbnb 4C: currency pre-set failed (%s); relying on URL param",
                            exc.__class__.__name__)

        try:
            for i, entry in enumerate(cities):
                city = entry["city"]
                try:
                    results[city] = _collect_city(page, city, urls[city], cfg)
                except Exception as exc:
                    log.warning("Airbnb 4C: %s — collection failed: %s", city, exc)
                    results[city] = []

                if i < len(cities) - 1:
                    pause = random.uniform(*cfg.inter_city_sleep_s)
                    log.info("Airbnb 4C: sleeping %.0fs before next city", pause)
                    time.sleep(pause)
        finally:
            browser.close()

    return results


def _collect_city(page, city: str, url: str, cfg: SamplingConfig) -> list[str]:
    log.info("Airbnb 4C: %s — loading %s", city, url)
    page.goto(url, wait_until="domcontentloaded")
    pages: list[str] = []

    for page_no in range(1, cfg.pages_per_city + 1):
        _wait_for_cards_or_wall(page, cfg)
        for _ in range(_SCROLL_STEPS):
            page.mouse.wheel(0, 900)
            time.sleep(_SCROLL_PAUSE_S)

        html = page.content()
        _snapshot(html, city, page_no, cfg.raw_dir)
        pages.append(html)

        if page_no == cfg.pages_per_city:
            break
        if not _click_next(page, city, page_no):
            break
        time.sleep(random.uniform(*cfg.inter_page_sleep_s))

    return pages


def _wait_for_cards_or_wall(page, cfg: SamplingConfig) -> None:
    """Wait until result cards render — or stop waiting and capture as-is.

    A timeout is not retried: whatever state the page is in (block wall,
    empty results, slow render) is snapshotted and classified downstream.
    """
    try:
        page.wait_for_selector(
            '[data-testid="card-container"]',
            timeout=cfg.card_wait_timeout_s * 1000,
        )
    except Exception:
        log.warning("Airbnb 4C: no cards within %ds, capturing page as-is",
                    cfg.card_wait_timeout_s)


def _click_next(page, city: str, page_no: int) -> bool:
    """Click the site's visible Next control if present and enabled."""
    try:
        btn = page.query_selector('a[aria-label="Next"]')
        if btn is None:
            log.info("Airbnb 4C: %s — no Next control after p%d, done", city, page_no)
            return False
        if btn.get_attribute("aria-disabled") == "true":
            log.info("Airbnb 4C: %s — Next disabled after p%d, done", city, page_no)
            return False
        btn.scroll_into_view_if_needed()
        time.sleep(1.0)
        btn.click()
        page.wait_for_load_state("domcontentloaded")
        return True
    except Exception as exc:
        log.warning("Airbnb 4C: %s — Next click failed after p%d (%s), stopping",
                    city, page_no, exc.__class__.__name__)
        return False


def _snapshot(html: str, city: str, page_no: int, raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{city}_p{page_no}_{date.today().isoformat()}.html"
    path.write_text(html, encoding="utf-8")
    log.info("Airbnb 4C: %s p%d — raw snapshot saved (%.0f KB)",
             city, page_no, len(html) / 1024)
