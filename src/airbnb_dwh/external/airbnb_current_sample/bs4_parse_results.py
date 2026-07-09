"""Phase 4C experimental — BeautifulSoup card parsing for Playwright snapshots.

Produces the exact same row dict shape as parse_results.parse_cards so the two
parsers are directly comparable and interchangeable inside build_sample's
assembly logic. Differences from the regex parser:

  - DOM-based card selection (`[data-testid="card-container"]`) instead of
    string splitting — robust to attribute ordering and nesting.
  - Prices are extracted from the card's *visible text* (tags stripped by
    bs4), so the "total / for N nights" context sits directly next to the
    amount without markup in between.

Shared with the v2 parser (single source of truth, no drift):
  detect_block, _parse_price_text, _CURRENCY_CODES, _room_type_from_title,
  _sha256 — all imported from parse_results.

Requires beautifulsoup4 (+ lxml) from requirements-scraping.txt. This module
is never imported by the pipeline or by the Selenium v2 collector.
"""

from __future__ import annotations

import re
from typing import Any

from .parse_results import (
    _CURRENCY_CODES,
    _parse_price_text,
    _room_type_from_title,
    _sha256,
    detect_block,
)

# Same currency tokens as the v2 regex parser, but matched against visible
# text: bs4's get_text() turns &nbsp; into \xa0, so only whitespace classes
# are needed between token and amount.
_TEXT_PRICE_RE = re.compile(r"(€|\$|£|ج\.م)[\s ]*([\d][\d.,\s ]*)")


def _soup(html: str):
    from bs4 import BeautifulSoup

    try:
        return BeautifulSoup(html, "lxml")
    except Exception:  # lxml not installed — fall back to stdlib parser
        return BeautifulSoup(html, "html.parser")


def _extract_price_from_text(text: str) -> tuple[float | None, str | None, str | None]:
    """(price, iso_currency, note) from a card's visible text.

    A card can show a nightly price and a stay total side by side. Each
    price's 'total'/'for N nights' context is bounded to end at the NEXT
    price token so a marker belonging to the following amount is never
    wrongly claimed for the current one.
    """
    matches = list(_TEXT_PRICE_RE.finditer(text))
    if not matches:
        return None, None, "no price element visible on card"

    for idx, m in enumerate(matches):
        ctx_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        context = text[m.end(): min(ctx_end, m.end() + 80)].lower()
        if "total" in context or re.search(r"for\s+\d+\s+night", context):
            price = _parse_price_text(m.group(2))
            if price is not None:
                return price, _CURRENCY_CODES.get(m.group(1), m.group(1)), None

    price = _parse_price_text(matches[0].group(2))
    if price is None:
        return None, None, "price text unparseable"
    return (price, _CURRENCY_CODES.get(matches[0].group(1), matches[0].group(1)),
            "no explicit total marker; first displayed price used")


def parse_cards_bs4(html: str, nights: int) -> list[dict[str, Any]]:
    """Parse all visible listing cards using BeautifulSoup.

    Returns the same dict shape as parse_results.parse_cards.
    """
    soup = _soup(html)
    rows: list[dict[str, Any]] = []

    for rank, card in enumerate(
        soup.select('[data-testid="card-container"]'), start=1
    ):
        title_el = card.select_one('[data-testid="listing-card-title"]')
        title = title_el.get_text(strip=True) if title_el else ""

        link_el = card.select_one('a[href^="/rooms/"]')
        url_hash = None
        if link_el and link_el.get("href"):
            clean_path = link_el["href"].split("?")[0].split("#")[0]
            url_hash = _sha256("https://www.airbnb.com" + clean_path)

        text = card.get_text(" ", strip=True)
        price, currency, note = _extract_price_from_text(text)

        rows.append({
            "room_type": _room_type_from_title(title) if title else "unknown",
            "current_price": price,
            "currency": currency,
            "price_per_night": (price / nights) if price is not None else None,
            "source_url_hash": url_hash,
            "listing_title_hash": _sha256(title) if title else None,
            "sample_rank": rank,
            "notes": note,
        })

    return rows


def parse_city_page_bs4(html: str, nights: int) -> tuple[list[dict[str, Any]], str | None]:
    """Top-level entry mirroring parse_results.parse_city_page.

    Block detection is shared with the v2 parser — identical policy: a page
    with cards is never blocked, markers are searched in script-free content.
    """
    reason = detect_block(html)
    if reason is not None:
        return [], reason
    return parse_cards_bs4(html, nights), None
