"""Wikidata enrichment — city-level context via the public SPARQL API.

Merge level: CITY-LEVEL. Match confidence: HIGH (QID-pinned, no name matching).

  Source: Wikidata Query Service (https://query.wikidata.org/sparql), CC0.
  Each of the 10 cities is pinned to its Wikidata QID in city_reference.csv
  (e.g. amsterdam=Q727), so there is no fuzzy name matching. This is a NEW,
  clearly-named source — it never fills eurostat_*, wb_*, or insideairbnb_*
  columns (A-016); its columns carry the wiki_ prefix.

Columns produced:
  wiki_city_population       — city-proper population (P1082, latest point-in-time)
  wiki_city_area_km2         — area in km² (P2046, unit-normalised by WDQS)
  wiki_population_density    — derived: population / area (per km²)
  wiki_data_qid              — the pinned QID (provenance)
  wiki_fetch_date            — ISO date of the fetch (values are "today", not 2021 — A-018)

Multi-valued properties are resolved deterministically: the query prefers the
statement with the most recent point-in-time qualifier (P585) and falls back
to the truthy statement; ties break on the highest value (stable across runs).

Caching:
  Raw SPARQL JSON cached as data/external/wikidata/city_context.json.
  Re-runs skip the network call if the cache exists and is non-empty.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

import pandas as pd
import requests
import truststore

from airbnb_dwh.logging_setup import get_logger

truststore.inject_into_ssl()

log = get_logger(__name__)

_SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
_USER_AGENT = "airbnb-europe-dwh-portfolio/1.0 (educational data project)"
_REQUEST_TIMEOUT = 60

_WIKI_COLS = [
    "wiki_city_population",
    "wiki_city_area_km2",
    "wiki_population_density",
    "wiki_data_qid",
    "wiki_fetch_date",
]

# One statement per city: latest point-in-time population (P1082) and area (P2046).
# ORDER BY makes the result deterministic; python-side pick takes the first row per QID.
_QUERY_TEMPLATE = """
SELECT ?city ?population ?popDate ?area WHERE {{
  VALUES ?city {{ {qids} }}
  OPTIONAL {{
    ?city p:P1082 ?popStmt.
    ?popStmt ps:P1082 ?population.
    OPTIONAL {{ ?popStmt pq:P585 ?popDate. }}
  }}
  OPTIONAL {{ ?city wdt:P2046 ?area. }}
}}
ORDER BY ?city DESC(?popDate) DESC(?population) DESC(?area)
"""


def fetch_wikidata(
    qid_lookup: dict[str, str],
    cache_dir: Path,
) -> pd.DataFrame:
    """Fetch Wikidata city context and return a city-level lookup DataFrame.

    Parameters
    ----------
    qid_lookup : dict[str, str]
        Maps city name → Wikidata QID, e.g. {"amsterdam": "Q727"}.
    cache_dir : Path
        Directory for the JSON cache (data/external/wikidata/).

    Returns
    -------
    pd.DataFrame
        Index: city. Columns: the 5 wiki_ columns. On total failure every
        value column is NULL — the pipeline never fails here.
    """
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / "city_context.json"

    raw = _load_or_fetch(qid_lookup, cache_path)
    bindings = (raw or {}).get("results", {}).get("bindings", [])
    fetch_date = (raw or {}).get("_fetch_date")

    per_qid = parse_bindings(bindings)

    rows: dict[str, dict[str, object]] = {}
    for city, qid in qid_lookup.items():
        vals = per_qid.get(qid, {})
        pop = vals.get("population")
        area = vals.get("area")
        density = round(pop / area, 1) if pop and area else None
        rows[city] = {
            "wiki_city_population": pop,
            "wiki_city_area_km2": area,
            "wiki_population_density": density,
            "wiki_data_qid": qid,
            "wiki_fetch_date": fetch_date,
        }
        if pop is None or area is None:
            log.warning("Wikidata: %s (%s) — population=%s area=%s", city, qid, pop, area)

    result = pd.DataFrame.from_dict(rows, orient="index")
    result.index.name = "city"
    for col in ("wiki_city_population", "wiki_city_area_km2", "wiki_population_density"):
        result[col] = result[col].astype("float64")

    log.info(
        "Wikidata: %d/%d cities with population, %d/%d with area",
        result["wiki_city_population"].notna().sum(), len(result),
        result["wiki_city_area_km2"].notna().sum(), len(result),
    )
    return result


def parse_bindings(bindings: list[dict]) -> dict[str, dict[str, float]]:
    """Reduce SPARQL bindings to one {population, area} dict per QID.

    Bindings arrive ordered (latest point-in-time first per the query's
    ORDER BY), so the first value seen per QID/field wins — deterministic.
    Pure function: unit-testable without any network access.
    """
    per_qid: dict[str, dict[str, float]] = {}
    for b in bindings:
        uri = b.get("city", {}).get("value", "")
        qid = uri.rsplit("/", 1)[-1]
        if not qid:
            continue
        entry = per_qid.setdefault(qid, {})
        for src, dst in (("population", "population"), ("area", "area")):
            raw = b.get(src, {}).get("value")
            if raw is not None and dst not in entry:
                try:
                    entry[dst] = float(raw)
                except (TypeError, ValueError):
                    log.warning("Wikidata %s: unparseable %s %r", qid, src, raw)
    return per_qid


# ---------------------------------------------------------------------- #
# Internal helpers                                                        #
# ---------------------------------------------------------------------- #

def _load_or_fetch(qid_lookup: dict[str, str], cache_path: Path) -> dict | None:
    """Return the raw SPARQL JSON (plus _fetch_date) from cache or the API."""
    if cache_path.exists() and cache_path.stat().st_size > 50:
        with open(cache_path, encoding="utf-8") as f:
            cached = json.load(f)
        log.info("Wikidata cache hit: %s", cache_path.name)
        return cached

    qids = " ".join(f"wd:{q}" for q in sorted(qid_lookup.values()))
    query = _QUERY_TEMPLATE.format(qids=qids)

    try:
        resp = requests.get(
            _SPARQL_ENDPOINT,
            params={"query": query, "format": "json"},
            headers={"User-Agent": _USER_AGENT},
            timeout=_REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        log.warning("Wikidata SPARQL unavailable: %s — all wiki_ values will be NULL", exc)
        return None

    data["_fetch_date"] = _dt.date.today().isoformat()
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    log.info("Wikidata cached: %s (%d bindings)", cache_path.name,
             len(data.get("results", {}).get("bindings", [])))
    return data
