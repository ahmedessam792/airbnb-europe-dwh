"""Pure parsing functions for Airbnb search result HTML — no Selenium, no network.

Everything in this module operates on an HTML string, so the whole parsing
layer is unit-testable with fixture strings (see tests/test_airbnb_current_sample.py)
and re-runnable against the raw HTML snapshots saved by selenium_collect.py
without touching the live site again.

Privacy rule: raw listing URLs and titles are hashed (sha256) before they
leave this module — only hashes are ever stored in the output parquet.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

# ------------------------------------------------------------------ #
# Block / captcha / login-wall detection                              #
# ------------------------------------------------------------------ #

# Case-insensitive markers. Any hit means: stop, record the reason, move on.
# Never attempt to work around whatever produced the marker.
_BLOCK_MARKERS: tuple[str, ...] = (
    "captcha",
    "are you a human",
    "verify you are a human",
    "access to this page has been denied",
    "request was blocked",
    "log in or sign up to see",
    "please log in to continue",
    "momentarily unable to complete your request",
)

_CARD_SPLIT = re.compile(r'data-testid="card-container"')
_SCRIPT_RE = re.compile(r"<script\b.*?</script>", re.DOTALL | re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_TITLE_RE = re.compile(r'data-testid="listing-card-title"[^>]*>([^<]*)')
_ROOM_LINK_RE = re.compile(r'href="(/rooms/[^"?#]+)')
# Currency token followed by a number. Airbnb localises the display currency
# to the visitor's region — ج.م (EGP) appears for Egyptian visitors alongside
# the €/$/£ forms. The separator can be a literal &nbsp; entity in raw HTML.
_CURRENCY_CODES = {"€": "EUR", "$": "USD", "£": "GBP", "ج.م": "EGP"}
_PRICE_RE = re.compile(r"(€|\$|£|ج\.م)(?:&nbsp;|\s)*([\d][\d.,  ]*)")


def detect_block(html: str) -> str | None:
    """Return the matched block marker if the page is a captcha/login/denial wall.

    Two false-positive guards, both learned from real pages:
    1. A page containing result cards is a functioning results page — never
       classify it as blocked, regardless of what strings appear elsewhere.
    2. Markers are only searched in script-free content: Airbnb's embedded JS
       config mentions "captcha" 19+ times on perfectly normal pages
       ("disable_google_recaptcha", "membership.resize_captcha", ...).
    """
    if _CARD_SPLIT.search(html):
        return None
    visible = _SCRIPT_RE.sub(" ", html).lower()
    for marker in _BLOCK_MARKERS:
        if marker in visible:
            return marker
    return None


# ------------------------------------------------------------------ #
# Card parsing                                                        #
# ------------------------------------------------------------------ #

def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _parse_price_text(raw: str) -> float | None:
    """Convert a displayed price string to float.

    Handles EU and US separators: '1,234' / '1.234' (thousands) and
    '1.234,56' / '1,234.56' (decimals). A single separator followed by
    exactly 3 digits is treated as a thousands separator.
    """
    cleaned = raw.replace(" ", "").replace(" ", "").strip()
    if not cleaned:
        return None
    if "." in cleaned and "," in cleaned:
        # last separator is the decimal separator
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        head, _, tail = cleaned.rpartition(",")
        cleaned = head + tail if len(tail) == 3 else head + "." + tail
    elif "." in cleaned:
        head, _, tail = cleaned.rpartition(".")
        if len(tail) == 3:
            cleaned = head + tail
    try:
        return float(cleaned)
    except ValueError:
        return None


def _extract_price(chunk: str) -> tuple[float | None, str | None, str | None]:
    """Return (price, iso_currency_code, note) from one card chunk.

    Cards can show both a nightly price and a stay total. Prefer the price
    whose trailing context mentions 'total' or 'for N nights' — that is the
    stay total matching our 2-night search window. The context is stripped
    of HTML tags first because markup sits between the amount and the
    'for 2 nights' text on real pages. Falls back to the first displayed
    price with a note.
    """
    matches = list(_PRICE_RE.finditer(chunk))
    if not matches:
        return None, None, "no price element visible on card"

    for m in matches:
        context = _TAG_RE.sub(" ", chunk[m.end(): m.end() + 400]).lower()
        if "total" in context or re.search(r"for\s+\d+\s+night", context):
            price = _parse_price_text(m.group(2))
            if price is not None:
                return price, _CURRENCY_CODES.get(m.group(1), m.group(1)), None

    price = _parse_price_text(matches[0].group(2))
    if price is None:
        return None, None, "price text unparseable"
    return (price, _CURRENCY_CODES.get(matches[0].group(1), matches[0].group(1)),
            "no explicit total marker; first displayed price used")


def _room_type_from_title(title: str) -> str:
    """Conservative literal mapping only — never inferred beyond these phrases."""
    lowered = title.lower()
    if "private room" in lowered:
        return "Private room"
    if "shared room" in lowered:
        return "Shared room"
    if lowered.startswith("entire"):
        return "Entire home/apt"
    return "unknown"


def parse_cards(html: str, nights: int) -> list[dict[str, Any]]:
    """Parse all visible listing cards from a search results page.

    Returns one dict per card with: room_type, current_price, currency,
    price_per_night, source_url_hash, listing_title_hash, sample_rank, notes.
    City/date/config fields are added by the caller (build_sample).
    """
    chunks = _CARD_SPLIT.split(html)[1:]  # [0] is everything before the first card
    rows: list[dict[str, Any]] = []

    for rank, chunk in enumerate(chunks, start=1):
        title_m = _TITLE_RE.search(chunk)
        title = title_m.group(1).strip() if title_m else ""

        link_m = _ROOM_LINK_RE.search(chunk)
        url_hash = _sha256("https://www.airbnb.com" + link_m.group(1)) if link_m else None

        price, currency, note = _extract_price(chunk)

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


def parse_city_page(html: str, nights: int) -> tuple[list[dict[str, Any]], str | None]:
    """Top-level entry: detect block first, then parse cards.

    Returns (rows, block_reason). If block_reason is not None, rows is empty —
    a blocked page is never parsed for data.
    """
    reason = detect_block(html)
    if reason is not None:
        return [], reason
    return parse_cards(html, nights), None
