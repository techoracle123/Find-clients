"""Turn raw discovery candidates into deduplicated prospect records.

Used by every source adapter (manual OSM search and the background engine) so
dedupe, merging and provenance behave identically no matter where a business was
found. Rules:

* A candidate is matched against existing records by source URL, normalised
  website, then business name + city.
* Matches are *merged* (missing public fields filled, ``last_seen_at`` updated);
  new evidence is never thrown away and no duplicate row is created.
* Missing data stays empty. Contact details are never guessed or synthesised.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.models import Prospect

SOCIAL_KEYS = ("facebook", "instagram", "linkedin", "twitter", "contact:facebook",
               "contact:instagram", "contact:linkedin", "contact:twitter")


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_website(url: str) -> str:
    """Lower-case scheme+host, drop a single trailing slash and common tracking."""
    url = (url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    host = (parts.hostname or "").lower().removeprefix("www.")
    path = parts.path.rstrip("/")
    return f"https://{host}{path}" if host else ""


def _name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())


def parse_osm_element(element: dict[str, Any], city: str, country: str, industry: str) -> dict[str, Any] | None:
    """Extract a neutral candidate dict from one OpenStreetMap element."""
    tags = element.get("tags") or {}
    name = (tags.get("name") or "").strip()
    if not name:
        return None
    osm_type = element.get("type", "node")
    osm_id = element.get("id")
    website = tags.get("website") or tags.get("contact:website") or ""
    if website and not website.startswith(("http://", "https://")):
        website = "https://" + website
    phone = tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or ""
    email = tags.get("email") or tags.get("contact:email") or ""
    social = {k: v for k, v in tags.items() if k in SOCIAL_KEYS}
    category = (tags.get("office") or tags.get("shop") or tags.get("amenity")
                or tags.get("tourism") or tags.get("leisure") or industry)
    return {
        "business_name": name[:300],
        "industry": (industry or category or "")[:200],
        "country": country,
        "city": city,
        "website": website[:500],
        "email": email[:300],
        "phone": phone[:120],
        "social_links": social,
        "description": "Candidate listed in OpenStreetMap. Details are community-contributed and "
                       "require independent verification.",
        "source": "openstreetmap",
        "source_url": (f"https://www.openstreetmap.org/{osm_type}/{osm_id}"
                       if osm_id is not None else ""),
        "discovery_method": "openstreetmap",
        "verification_status": "partially_verified" if (email or phone or website) else "unverified",
        "opportunity_hypothesis": "Unknown — investigate the business website and needs before qualifying.",
    }


def save_candidate(db: Session, candidate: dict[str, Any]) -> tuple[Prospect, bool]:
    """Insert or merge one candidate. Returns (prospect, created)."""
    name = (candidate.get("business_name") or "").strip()
    website = normalize_website(candidate.get("website", ""))
    city = (candidate.get("city") or "").strip()
    source_url = (candidate.get("source_url") or "").strip()

    existing = None
    if source_url:
        existing = db.query(Prospect).filter(Prospect.source_url == source_url).first()
    if existing is None and website:
        existing = db.query(Prospect).filter(Prospect.website == website).first()
    if existing is None and name:
        existing = (db.query(Prospect)
                    .filter(Prospect.business_name.ilike(name), Prospect.city.ilike(city))
                    .first())

    now = _utcnow_naive()
    if existing is not None:
        # Merge: fill gaps only, keep owner edits, refresh provenance timestamps.
        if website and not existing.website:
            existing.website = website
        if candidate.get("email") and not existing.email:
            existing.email = candidate["email"]
        if candidate.get("phone") and not existing.phone:
            existing.phone = candidate["phone"]
        if candidate.get("social_links") and not existing.social_links:
            existing.social_links = candidate["social_links"]
        if source_url and not existing.source_url:
            existing.source_url = source_url
        if existing.verification_status == "unverified" and candidate.get("verification_status") == "partially_verified":
            existing.verification_status = "partially_verified"
        existing.last_seen_at = now
        return existing, False

    payload = dict(candidate)
    payload["website"] = website
    payload["last_seen_at"] = now
    payload.pop("raw", None)
    prospect = Prospect(**{k: v for k, v in payload.items() if hasattr(Prospect, k)})
    db.add(prospect)
    db.flush()
    return prospect, True


def ingest_candidates(elements: list[dict[str, Any]], city: str, country: str,
                      industry: str = "", source: str = "openstreetmap",
                      db: Session | None = None) -> dict[str, Any]:
    """Parse, deduplicate and persist OSM elements. Returns created/skipped detail.

    Pass ``db`` to reuse the caller's session/transaction (the background engine
    does this so one job commits atomically). Otherwise a session is opened and
    committed here.
    """
    from app.database import SessionLocal

    created: list[dict[str, Any]] = []
    merged: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    seen_names: set[str] = set()
    owns_session = db is None

    db = db or SessionLocal()
    try:
        for element in elements:
            candidate = parse_osm_element(element, city=city, country=country, industry=industry)
            if candidate is None:
                continue
            key = _name_key(candidate["business_name"])
            if key and key in seen_names:
                skipped.append({"name": candidate["business_name"], "reason": "duplicate within this result set"})
                continue
            seen_names.add(key)
            prospect, was_created = save_candidate(db, candidate)
            if was_created:
                created.append({
                    "id": prospect.id, "business_name": prospect.business_name,
                    "website": prospect.website, "email": prospect.email, "phone": prospect.phone,
                    "source_url": prospect.source_url,
                    "public_contact_available": bool(prospect.email or prospect.phone),
                    "verification_status": prospect.verification_status,
                })
            else:
                merged.append({
                    "id": prospect.id, "business_name": prospect.business_name,
                    "reason": "already known — refreshed last-seen and merged any missing public details",
                })
        if owns_session:
            db.commit()
        else:
            db.flush()
    except Exception:
        if owns_session:
            db.rollback()
        raise
    finally:
        if owns_session:
            db.close()

    return {"created": created, "merged": merged, "skipped": skipped,
            "counts": {"created": len(created), "merged": len(merged), "skipped": len(skipped)},
            "source": source}
