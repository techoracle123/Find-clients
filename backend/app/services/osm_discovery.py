"""Permitted OpenStreetMap-based business discovery.

Uses Nominatim for geocoding and the Overpass API for candidate extraction, with
a descriptive User-Agent, bounded queries, timeouts and a process-wide request
interval. Overpass is a free public service that regularly returns 429/502/504
under load, so requests fail over across several public mirrors with bounded
retries instead of surfacing the first gateway error to the user.

OSM is community-contributed and incomplete. Results are *candidates*, never
evidence that a business needs services or that a missing tag is absent in
reality. No search engines, commercial directories or CAPTCHA bypass are used.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

import httpx

log = logging.getLogger(__name__)
_USER_AGENT = "CLIENTHUNTER-AI/1.0"
_NOMINATIM = "https://nominatim.openstreetmap.org/search"

# Public Overpass mirrors, tried in order. Set CH_OVERPASS_ENDPOINTS to override
# (comma separated). Order favours the main instance, then known mirrors.
_DEFAULT_OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.osm.jp/api/interpreter",
]
_lock = threading.Lock()
_last_request = 0.0

# Transient conditions worth another mirror: gateway/rate-limit/timeouts.
_RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}

_INDUSTRY_FILTERS = {
    "real estate": ['[office=estate_agent]'],
    "property": ['[office=estate_agent]'],
    "agency": ['[office=advertising_agency]', '[office=company]'],
    "marketing": ['[office=advertising_agency]', '[office=company]'],
    "school": ['[amenity=school]'],
    "education": ['[amenity=school]', '[amenity=college]'],
    "training": ['[amenity=training]', '[office=educational_institution]'],
    "hotel": ['[tourism=hotel]'],
    "hospitality": ['[tourism=hotel]', '[amenity=restaurant]'],
    "restaurant": ['[amenity=restaurant]'],
    "food": ['[amenity=restaurant]', '[amenity=cafe]'],
    "logistics": ['[office=logistics]', '[office=company]'],
    "health": ['[amenity=clinic]', '[amenity=hospital]'],
    "healthcare": ['[amenity=clinic]', '[amenity=hospital]'],
    "clinic": ['[amenity=clinic]', '[amenity=doctors]'],
    "dental": ['[amenity=dentist]'],
    "pharmacy": ['[amenity=pharmacy]'],
    "retail": ['[shop]'],
    "construction": ['[office=construction_company]', '[office=company]'],
    "law": ['[office=lawyer]'],
    "legal": ['[office=lawyer]'],
    "account": ['[office=accountant]'],
    "finance": ['[office=financial]', '[office=accountant]'],
    "insurance": ['[office=insurance]'],
    "beauty": ['[shop=beauty]', '[shop=hairdresser]'],
    "gym": ['[leisure=fitness_centre]'],
    "fitness": ['[leisure=fitness_centre]'],
    "travel": ['[office=travel_agent]', '[shop=travel_agency]'],
    "automotive": ['[shop=car]', '[shop=car_repair]'],
    "professional": ['[office]'],
}


def _polite_wait(minimum: float = 1.0) -> None:
    global _last_request
    with _lock:
        wait = minimum - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()


def _industry_filters(industry: str) -> list[str]:
    term = industry.strip().lower()
    for key, filters in _INDUSTRY_FILTERS.items():
        if key in term:
            return filters
    return ['[amenity~"school|clinic|hospital|hotel|restaurant|bank|library"]', '[office]']


def overpass_endpoints() -> list[str]:
    raw = os.getenv("CH_OVERPASS_ENDPOINTS", "").strip()
    if raw:
        endpoints = [e.strip() for e in raw.split(",") if e.strip()]
        if endpoints:
            return endpoints
    return list(_DEFAULT_OVERPASS)


def _user_agent() -> str:
    contact = os.getenv("CH_RESEARCH_CONTACT", "").strip()
    return f"{_USER_AGENT} (+mailto:{contact})" if contact else _USER_AGENT


def _post_overpass(client: httpx.Client, query: str, attempts: int = 2) -> dict[str, Any]:
    """POST the query to the first mirror that answers; retry transient failures.

    Raises ``RuntimeError`` listing every endpoint tried so the UI/logs tell the
    operator what actually happened instead of a bare 502.
    """
    endpoints = overpass_endpoints()
    failures: list[str] = []
    for endpoint in endpoints:
        for attempt in range(1, attempts + 1):
            try:
                _polite_wait(2.0)
                response = client.post(endpoint, data={"data": query})
                if response.status_code in _RETRY_STATUS:
                    failures.append(f"{endpoint} -> HTTP {response.status_code}")
                    log.warning("Overpass mirror %s returned HTTP %s (attempt %s)", endpoint, response.status_code, attempt)
                    break  # try the next mirror rather than hammering this one
                response.raise_for_status()
                return response.json()
            except httpx.TimeoutException:
                failures.append(f"{endpoint} -> timeout")
                log.warning("Overpass mirror %s timed out (attempt %s)", endpoint, attempt)
                break
            except httpx.HTTPError as exc:
                failures.append(f"{endpoint} -> {type(exc).__name__}: {str(exc)[:120]}")
                log.warning("Overpass mirror %s failed (attempt %s): %s", endpoint, attempt, exc)
                break
            except ValueError as exc:  # malformed JSON
                failures.append(f"{endpoint} -> invalid JSON")
                log.warning("Overpass mirror %s returned invalid JSON: %s", endpoint, exc)
                break
    raise RuntimeError(
        "All Overpass mirrors are unavailable right now. Tried: " + "; ".join(failures[:6]) +
        ". This is a public-service outage or rate limit, not a bug — the engine will retry later."
    )


def geocode_city(client: httpx.Client, city: str, country: str) -> tuple[float, float] | None:
    _polite_wait(1.0)
    response = client.get(_NOMINATIM, params={"q": f"{city}, {country}", "format": "jsonv2", "limit": 1})
    response.raise_for_status()
    places = response.json()
    if not places:
        return None
    return float(places[0]["lat"]), float(places[0]["lon"])


def fetch_candidates(city: str, country: str, industry: str = "",
                     radius_m: int = 5000, limit: int = 40) -> list[dict[str, Any]]:
    """Return raw OSM candidates for one area. Does not touch the database."""
    city, country = city.strip(), country.strip()
    if not city or not country:
        raise ValueError("City and country are required for OpenStreetMap discovery.")
    radius_m = max(1000, min(int(radius_m), 15000))
    limit = max(1, min(int(limit), 80))
    with httpx.Client(timeout=25, follow_redirects=True, headers={"User-Agent": _user_agent()}) as client:
        try:
            coords = geocode_city(client, city, country)
        except httpx.TransportError as exc:
            raise RuntimeError(
                "No internet connection, or OpenStreetMap is unreachable from this machine "
                f"({type(exc).__name__}). Discovery will retry automatically when the connection returns."
            ) from exc
        if coords is None:
            return []
        lat, lon = coords
        filters = _industry_filters(industry)
        selectors = "".join(
            f"{kind}(around:{radius_m},{lat},{lon}){tag_filter}[name];"
            for tag_filter in filters for kind in ("node", "way", "relation")
        )
        query = f"[out:json][timeout:25];({selectors});out center tags {limit};"
        payload = _post_overpass(client, query)
    return (payload.get("elements") or [])[:limit]


def discover_osm(city: str, country: str, industry: str = "", radius_m: int = 5000, limit: int = 40) -> dict[str, Any]:
    """Manual discovery entry point used by the API (saves candidates)."""
    from app.services.prospect_ingest import ingest_candidates

    try:
        elements = fetch_candidates(city, country, industry, radius_m, limit)
    except RuntimeError as exc:
        log.warning("OSM discovery failed for %s, %s: %s", city, country, exc)
        raise
    except httpx.TransportError as exc:
        log.warning("OSM discovery transport failure for %s, %s: %s", city, country, exc)
        raise RuntimeError(
            "No internet connection, or OpenStreetMap is unreachable from this machine "
            f"({type(exc).__name__}). Discovery will retry automatically when the connection returns."
        ) from exc
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("OSM discovery failed for %s, %s: %s", city, country, exc)
        raise RuntimeError(f"OpenStreetMap discovery failed: {str(exc)[:240]}") from exc

    if not elements:
        return {"created": [], "skipped": [], "source": "OpenStreetMap contributors",
                "attribution": "© OpenStreetMap contributors",
                "notice": f"No OpenStreetMap results for {city}, {country} in this category. "
                          "OSM coverage varies by area; try a nearby city, a wider radius or another industry.",
                "geocoded_area": f"{city}, {country}", "radius_m": radius_m}

    result = ingest_candidates(elements, city=city, country=country, industry=industry,
                               source="openstreetmap")
    result.update({
        "source": "OpenStreetMap contributors",
        "attribution": "© OpenStreetMap contributors",
        "notice": "Candidate records only. OSM coverage and contact tags may be incomplete or outdated; "
                  "verify each business and its official details before outreach. Missing website/contact "
                  "tags do not prove they do not exist.",
        "geocoded_area": f"{city}, {country}", "radius_m": radius_m,
    })
    return result
