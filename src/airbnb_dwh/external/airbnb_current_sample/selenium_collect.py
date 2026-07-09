"""Selenium collection for the Airbnb current price sample — headed, zero evasion.

Design intent: this module is deliberately DETECTABLE. It runs a visible
(headed) Chrome window with webdriver-manager's stock chromedriver, the
default Selenium user agent, no imported cookies, and no fingerprint or
proxy tricks. If Airbnb chooses to block automated access, that block is
respected: the page source is returned as-is and parse_results.detect_block
records the outcome as coverage_status = "blocked_or_unavailable".

Every page is snapshotted to data/external/airbnb_current_sample/raw/ so
parsing can be re-run offline without a second visit to the site.
"""

from __future__ import annotations

import random
import time
from datetime import date
from pathlib import Path

import truststore

from airbnb_dwh.logging_setup import get_logger

from .config import SamplingConfig

# Windows SSL fix (same as Phase 4 modules): webdriver-manager fetches the
# chromedriver version list over HTTPS and needs the native certificate store.
truststore.inject_into_ssl()

log = get_logger(__name__)

_SCROLL_STEPS = 8            # gentle page scrolls to let lazy cards render
_SCROLL_PAUSE_S = 2.0        # human-pace pause between scrolls


def create_driver(cfg: SamplingConfig):
    """Start a headed Chrome via webdriver-manager. Raises a clear error
    if the optional Selenium dependencies are not installed."""
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
    except ImportError as exc:
        raise ImportError(
            "Selenium dependencies missing. This optional module requires:\n"
            "    pip install -r requirements-selenium.txt"
        ) from exc

    options = webdriver.ChromeOptions()
    # Headed on purpose — no --headless, no user-agent override, no stealth flags.
    options.add_argument("--window-size=1400,1000")
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()), options=options
    )
    driver.set_page_load_timeout(cfg.page_load_timeout_s)
    return driver


def collect_city_pages(driver, city: str, url: str, cfg: SamplingConfig) -> list[str]:
    """Load one city's public search results across multiple pages.

    Page 1 is loaded from the URL; subsequent pages come from clicking the
    site's own visible "Next" pagination control — a normal user action.
    Each page is scrolled at human pace, snapshotted, and its HTML collected.
    Stops at pages_per_city, when "Next" disappears, or on any failure —
    never retries, never manipulates the pagination beyond a plain click.
    """
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    log.info("Airbnb sample: %s — loading %s", city, url)
    driver.get(url)
    pages: list[str] = []

    for page_no in range(1, cfg.pages_per_city + 1):
        try:
            WebDriverWait(driver, cfg.card_wait_timeout_s).until(
                lambda d: d.find_elements(
                    By.CSS_SELECTOR, '[data-testid="card-container"]'
                ) or "captcha" in d.page_source.lower()
            )
        except TimeoutException:
            # Not an error to be retried — the page state is recorded as-is
            # and build_sample will classify it (block wall / empty / unavailable).
            log.warning("Airbnb sample: %s p%d — no cards within %ds, capturing page as-is",
                        city, page_no, cfg.card_wait_timeout_s)

        for _ in range(_SCROLL_STEPS):
            driver.execute_script("window.scrollBy(0, 900);")
            time.sleep(_SCROLL_PAUSE_S)

        html = driver.page_source
        _snapshot(html, city, page_no, cfg.raw_dir)
        pages.append(html)

        if page_no == cfg.pages_per_city:
            break
        if not _click_next(driver, city, page_no):
            break
        time.sleep(random.uniform(*cfg.inter_page_sleep_s))

    return pages


def _click_next(driver, city: str, page_no: int) -> bool:
    """Click the site's visible Next control if present and enabled.

    Returns False (stop paging) when the control is missing, disabled, or the
    click fails — all treated as the natural end of results, never retried.
    """
    from selenium.common.exceptions import WebDriverException
    from selenium.webdriver.common.by import By

    try:
        buttons = driver.find_elements(By.CSS_SELECTOR, 'a[aria-label="Next"]')
        if not buttons:
            log.info("Airbnb sample: %s — no Next control after p%d, done", city, page_no)
            return False
        btn = buttons[0]
        if btn.get_attribute("aria-disabled") == "true":
            log.info("Airbnb sample: %s — Next disabled after p%d, done", city, page_no)
            return False
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
        time.sleep(1.0)
        btn.click()
        return True
    except WebDriverException as exc:
        log.warning("Airbnb sample: %s — Next click failed after p%d (%s), stopping",
                    city, page_no, exc.__class__.__name__)
        return False


def _snapshot(html: str, city: str, page_no: int, raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{city}_p{page_no}_{date.today().isoformat()}.html"
    path.write_text(html, encoding="utf-8")
    log.info("Airbnb sample: %s p%d — raw snapshot saved (%.0f KB)",
             city, page_no, len(html) / 1024)
