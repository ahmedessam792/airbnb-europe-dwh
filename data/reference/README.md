---
title: city_reference.csv — the single join spine
tags:
  - reference-data
---

# city_reference.csv — the single join spine

Every external join (Eurostat, World Bank, Inside Airbnb, OSM bounding boxes,
Power BI map metadata) goes through this ONE table. No external source may
join to the listings any other way.

| column | meaning | provenance |
|---|---|---|
| city | lowercase key matching raw filenames | filenames |
| country / country_code | ISO country + ISO-3166 alpha-2 | manual |
| nuts_region_code | NUTS-2 region for Eurostat (Greece uses EL, UK uses UKI NUTS-1) | manual — **validated against Eurostat in Phase 4** |
| city_lat / city_lng | conventional city-centre coordinates | manual |
| bbox_* | observed min/max listing coordinates per city, buffered ±0.02° lat / ±0.03° lng | computed from data/raw 2026-07-02 |
| inside_airbnb_slug_if_available | insideairbnb.com city slug; blank = city not covered (budapest) | manual — verified in Phase 4 |

> [!note]
> - Eurostat uses `EL` for Greece (not `GR`) — hence nuts code EL30 with country_code GR.
> - UK data in Eurostat is historical (pre-Brexit vintages) — fine for the 2021 snapshot;
>   World Bank is the fallback for current UK indicators.
