"""Phase 4F — card-level FEATURE extraction from saved search snapshots.

Zero-network by design: every function here takes an HTML string that was
already saved to disk by the Phase 4C/4D Playwright runs (raw_eur/). Nothing
in this module can perform a request.

What it extracts per visible result card (data-testid="card-container"):
  - rating + review count  ("4.74 out of 5 average rating, 107 reviews")
  - property type + location label (title "Apartment in Monastiraki";
    a DISPLAY label, not an address — and a different taxonomy from
    DimRoomType, which is never backfilled from it)
  - bedrooms / beds (+ bed type text) / bathrooms text ("1 bedroom",
    "1 queen bed", "1 shared bath")
  - Guest favorite / Superhost badge presence (as displayed on the card —
    display truth, not host-API truth)
  - source_url_hash — sha256 of the canonical /rooms/ URL, the SAME recipe as
    parse_results.parse_cards, so features join exactly to the existing EUR
    sample parquet.

Privacy rule (same as parse_results): raw listing URLs, room ids, and titles
are hashed or discarded inside this module — only hashes and parsed feature
values ever leave it.

Coordinates: Airbnb embeds a deferred-state JSON that includes per-listing
approximate coordinates, but that JSON is frozen at page 1 of each city's
pagination — so parse_page1_coordinates() only yields ~18 listings per city.
Coordinates are APPROXIMATE by design (Airbnb shows an area, not an address,
pre-booking) and are never used for listing identity (A-021).
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from .parse_results import _sha256, detect_block

# ------------------------------------------------------------------ #
# Card-text feature patterns                                          #
# ------------------------------------------------------------------ #

# "4.74 out of 5 average rating,  107 reviews" (double space seen on real
# cards); review count optional — brand-new listings show no rating at all.
_RATING_RE = re.compile(
    r"(\d(?:\.\d+)?)\s+out of 5(?:\s+average rating)?(?:[,\s]+([\d,]+)\s+reviews?)?",
    re.IGNORECASE,
)
_BEDROOM_RE = re.compile(r"(\d+)\s+bedrooms?\b", re.IGNORECASE)
# "beds?\b" cannot match inside "bedroom(s)" — no word boundary after "bed"
# there — so bed counts never swallow bedroom counts.
_BED_RE = re.compile(
    r"(\d+)\s+(?:(single|double|queen|king|sofa|bunk|twin|small double)\s+)?beds?\b",
    re.IGNORECASE,
)
_BATH_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s+(?:shared\s+|private\s+|attached\s+)?bath(?:room)?s?"
    r"|shared half-bath|half-bath|shared bath|private bath)\b",
    re.IGNORECASE,
)

_GUEST_FAVORITE = "Guest favorite"
_SUPERHOST = "Superhost"


def _split_title(title: str) -> tuple[str | None, str | None]:
    """("Apartment in Monastiraki") -> ("Apartment", "Monastiraki").

    rsplit on the LAST " in " so compound types keep their full name:
    "Room in boutique hotel in Athens" -> ("Room in boutique hotel", "Athens").
    The right side is a coarse display label (city or neighbourhood text as
    Airbnb chose to render it) — never an address.
    """
    if not title:
        return None, None
    if " in " not in title:
        return title.strip() or None, None
    ptype, label = title.rsplit(" in ", 1)
    return ptype.strip() or None, label.strip() or None


def parse_card_features(html: str) -> list[dict[str, Any]]:
    """Extract feature dicts for every visible result card on one page.

    Returns one dict per card keyed by source_url_hash (None if the card has
    no /rooms/ link — such cards are unjoinable and dropped by the builder).
    """
    from bs4 import BeautifulSoup

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:  # lxml not installed — fall back to stdlib parser
        soup = BeautifulSoup(html, "html.parser")

    rows: list[dict[str, Any]] = []
    for card in soup.select('[data-testid="card-container"]'):
        link_el = card.select_one('a[href^="/rooms/"]')
        url_hash = None
        if link_el and link_el.get("href"):
            clean_path = link_el["href"].split("?")[0].split("#")[0]
            url_hash = _sha256("https://www.airbnb.com" + clean_path)

        title_el = card.select_one('[data-testid="listing-card-title"]')
        title = title_el.get_text(strip=True) if title_el else ""
        ptype, location_label = _split_title(title)

        text = card.get_text(" ", strip=True)

        rating = reviews = None
        if m := _RATING_RE.search(text):
            rating = float(m.group(1))
            if m.group(2):
                reviews = int(m.group(2).replace(",", ""))

        bedrooms = int(m.group(1)) if (m := _BEDROOM_RE.search(text)) else None
        beds = bed_type_text = None
        if m := _BED_RE.search(text):
            beds = int(m.group(1))
            bed_type_text = m.group(0).strip()
        bathrooms_text = m.group(1).strip() if (m := _BATH_RE.search(text)) else None

        rows.append({
            "source_url_hash": url_hash,
            "listing_title_hash": _sha256(title) if title else None,
            "current_rating": rating,
            "current_reviews_count": reviews,
            "current_property_type": ptype,
            "current_location_label": location_label,
            "current_bedrooms": bedrooms,
            "current_beds": beds,
            "current_bed_type_text": bed_type_text,
            "current_bathrooms_text": bathrooms_text,
            "current_is_superhost_badge": _SUPERHOST in text,
            "current_guest_favorite_badge": _GUEST_FAVORITE in text,
        })
    return rows


def parse_features_page(html: str) -> tuple[list[dict[str, Any]], str | None]:
    """Block-aware entry point, mirroring parse_results.parse_city_page."""
    reason = detect_block(html)
    if reason is not None:
        return [], reason
    return parse_card_features(html), None


# ------------------------------------------------------------------ #
# Page-1 deferred-state JSON — approximate coordinates                #
# ------------------------------------------------------------------ #

_DEFERRED_STATE_RE = re.compile(
    r"<script[^>]*data-deferred-state[^>]*>(.*?)</script>", re.DOTALL
)


def parse_page1_coordinates(html: str) -> dict[str, tuple[float, float]]:
    """{source_url_hash: (lat, lng)} from the embedded deferred-state JSON.

    The JSON block is server-rendered for page 1 only (later pagination is
    client-side, so every saved page of a city carries the same page-1 data —
    the builder therefore only calls this on *_p1_* snapshots). Room ids are
    decoded transiently to rebuild the canonical URL hash and are NOT returned
    or stored. Any structural surprise returns {} — never an exception.
    """
    out: dict[str, tuple[float, float]] = {}
    m = _DEFERRED_STATE_RE.search(html)
    if not m:
        return out
    try:
        data = json.loads(m.group(1))
        results = (data["niobeClientData"][0][1]["data"]["presentation"]
                   ["staysSearch"]["results"]["searchResults"])
    except (KeyError, IndexError, TypeError, ValueError):
        return out

    for r in results:
        try:
            listing = r.get("demandStayListing") or {}
            b64_id = listing.get("id")
            coord = (listing.get("location") or {}).get("coordinate") or {}
            lat, lng = coord.get("latitude"), coord.get("longitude")
            if not b64_id or lat is None or lng is None:
                continue
            decoded = base64.b64decode(b64_id).decode("utf-8", errors="strict")
            room_id = decoded.split(":")[-1]
            if not room_id.isdigit():
                continue
            url_hash = _sha256(f"https://www.airbnb.com/rooms/{room_id}")
            out[url_hash] = (float(lat), float(lng))
        except Exception:
            continue  # one malformed entry never kills the pass
    return out
