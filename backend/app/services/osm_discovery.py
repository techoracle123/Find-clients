"""Permitted OpenStreetMap-based local business discovery.

Uses Nominatim and Overpass public endpoints with a descriptive User-Agent,
small query limits, timeouts, and a process-wide request interval. OSM data is
community-contributed and incomplete; results are candidates, not endorsements
or proof that a business needs services. Never scrape search engines/directories.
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
_OVERPASS = "https://overpass-api.de/api/interpreter"
_lock = threading.Lock()
_last_request = 0.0

# Broad, intentionally non-exhaustive OSM categories; actual returned records are
# filtered against the user's requested industry text after fetching.
_INDUSTRY_FILTERS = {
    "real estate": ['[office=estate_agent]'],
    "property": ['[office=estate_agent]'],
    "agency": ['[office=advertising_agency]', '[office=company]'],
    "marketing": ['[office=advertising_agency]', '[office=company]'],
    "school": ['[amenity=school]'],
    "education": ['[amenity=school]'],
    "hotel": ['[tourism=hotel]'],
    "hospitality": ['[tourism=hotel]', '[amenity=restaurant]'],
    "restaurant": ['[amenity=restaurant]'],
    "logistics": ['[office=logistics]', '[office=company]'],
    "health": ['[amenity=clinic]', '[amenity=hospital]'],
    "healthcare": ['[amenity=clinic]', '[amenity=hospital]'],
    "retail": ['[shop]'],
    "construction": ['[office=construction_company]', '[office=company]'],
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


def discover_osm(city: str, country: str, industry: str = "", radius_m: int = 5000, limit: int = 40) -> dict[str, Any]:
    city, country = city.strip(), country.strip()
    if not city or not country:
        raise ValueError("City and country are required for OpenStreetMap discovery.")
    radius_m = max(1000, min(int(radius_m), 15000))
    limit = max(1, min(int(limit), 80))
    query_text = f"{city}, {country}"
    try:
        _polite_wait(1.0)
        contact = os.getenv("CH_RESEARCH_CONTACT", "").strip()
        user_agent = f"{_USER_AGENT} (+mailto:{contact})" if contact else _USER_AGENT
        with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": user_agent}) as client:
            geo = client.get(_NOMINATIM, params={"q": query_text, "format": "jsonv2", "limit": 1})
            geo.raise_for_status()
            places = geo.json()
            if not places:
                return {"created": [], "skipped": [], "notice": f"No geocoding result for {query_text}.", "source": "OpenStreetMap"}
            lat, lon = float(places[0]["lat"]), float(places[0]["lon"])
            # Keep requests bounded and ask only for elements with a name.
            filters = _industry_filters(industry)
            selectors = "".join(
                f"{kind}(around:{radius_m},{lat},{lon}){tag_filter}[name];"
                for tag_filter in filters for kind in ("node", "way", "relation")
            )
            overpass_query = f"[out:json][timeout:20];({selectors});out center tags {limit};"
            _polite_wait(2.0)
            response = client.post(_OVERPASS, data={"data": overpass_query})
            response.raise_for_status()
            elements = response.json().get("elements", [])[:limit]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("OSM discovery failed for %s: %s", query_text, exc)
        raise RuntimeError(f"OpenStreetMap discovery failed: {str(exc)[:240]}") from exc

    created: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    # Keep DB import local so this module remains independently testable.
    from app.models import Prospect
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        for element in elements:
            tags = element.get("tags") or {}
            name = (tags.get("name") or "").strip()
            if not name:
                continue
            osm_type = element.get("type", "node")
            osm_id = element.get("id")
            source_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}"
            website = tags.get("website") or tags.get("contact:website") or ""
            if website and not website.startswith(("http://", "https://")):
                website = "https://" + website
            duplicate = db.query(Prospect).filter(Prospect.business_name.ilike(name)).filter(Prospect.city.ilike(city)).first()
            if website:
                duplicate = duplicate or db.query(Prospect).filter(Prospect.website == website).first()
            if duplicate:
                skipped.append({"name": name, "reason": f"Possible duplicate of prospect #{duplicate.id}"})
                continue
            phone = tags.get("phone") or tags.get("contact:phone") or ""
            email = tags.get("email") or tags.get("contact:email") or ""
            social = {k: v for k, v in tags.items() if k in ("facebook", "instagram", "linkedin", "contact:facebook", "contact:instagram")}
            category = tags.get("amenity") or tags.get("shop") or tags.get("office") or tags.get("tourism") or industry
            p = Prospect(
                business_name=name[:300], industry=industry or category, country=country,
                city=city, website=website, email=email, phone=phone,
                social_links=social, description="Candidate listed in OpenStreetMap. Details are community-contributed and require independent verification.",
                source="openstreetmap", source_url=source_url, discovery_method="openstreetmap",
                verification_status="partially_verified",
                opportunity_hypothesis="Unknown — investigate the business website and needs before qualifying.",
            )
            db.add(p); db.flush()
            created.append({"id": p.id, "business_name": name, "website": website, "source_url": source_url,
                            "public_contact_available": bool(email or phone), "verification_status": p.verification_status})
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return {
        "created": created, "skipped": skipped,
        "source": "OpenStreetMap contributors",
        "attribution": "© OpenStreetMap contributors",
        "notice": "Candidate records only. OSM coverage and contact tags may be incomplete or outdated; verify each business and its official details before outreach. Missing website/contact tags do not prove they do not exist.",
        "geocoded_area": query_text, "radius_m": radius_m,
    }
