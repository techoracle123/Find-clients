"""Business research pipeline: fetch -> extract -> provenance -> evidence -> dedupe -> score.

Every field carries provenance status: verified | observed | inferred | unavailable.
A hypothesis is never promoted to verified.
"""
import json
from typing import Any, Optional

from .db import db_conn, get_setting, now_iso
from .dedup import add_evidence, add_provenance, upsert_prospect
from .extraction import content_hash, extract_from_html
from .http_client import make_client
from .scoring import compute_score, recommend_services

HEADERS = {"User-Agent": "CLIENTHUNTER-AI/1.0 (local research; owner-operated)"}


def research_url(url: str, source_type: str = "manual", prospect_id: Optional[int] = None) -> dict[str, Any]:
    """Fetch a public URL, extract business data with provenance, persist. Returns summary."""
    result: dict[str, Any] = {"url": url, "ok": False, "created": False, "prospect_id": prospect_id}
    try:
        with make_client(15) as client:
            resp = client.get(url)
        status_code = resp.status_code
        html = resp.text if status_code == 200 else ""
    except Exception as e:  # noqa: BLE001
        result["error"] = f"Fetch failed: {str(e)[:200]}"
        return result

    ext = extract_from_html(html, url) if html else None
    if ext is None:
        result["error"] = f"HTTP {status_code}"
        return result

    result["is_job_posting"] = ext.is_job_posting
    if ext.is_job_posting:
        result["skipped"] = "job posting excluded from primary prospect pipeline"
        result["ok"] = True
        return result

    pid, created = upsert_prospect(
        business_name=ext.business_name or url,
        description=ext.description,
        official_site=ext.official_site,
        public_email=ext.public_email,
        public_phone=ext.public_phone,
        official_profiles=ext.official_profiles,
    )
    result["prospect_id"] = pid
    result["created"] = created

    ev_id = add_evidence(
        pid, url, source_type, ext.business_name or url,
        ext.description[:500], status_code, content_hash(html),
        ext.raw_text[:2000],
    )

    # Provenance: observed = extracted from fetched page; verified = business identity
    # confirmed from structured data (JSON-LD/Org) on the business's own official site.
    official = ext.official_site and _same_host(ext.official_site, url)
    def prov(field: str, value: str, is_verified: bool, note: str = "") -> None:
        if not value:
            add_provenance(pid, field, "", "unavailable", url, ev_id, "No public evidence found")
            return
        st = "verified" if is_verified else "observed"
        add_provenance(pid, field, value, st, url, ev_id, note)

    from .extraction import normalize_domain
    ld_org = any(isinstance(i, dict) and ("Organization" in str(i.get("@type", "")) or "LocalBusiness" in str(i.get("@type", ""))) for i in ext.json_ld)
    prov("business_name", ext.business_name, official and ld_org, "from JSON-LD" if ld_org else "")
    prov("description", ext.description, False)
    prov("location", ext.location, False)
    prov("official_site", ext.official_site, official)
    prov("public_email", ext.public_email, False, "Only observed public address; not verified as deliverable")
    prov("public_phone", ext.public_phone, False, "Observed tel: link on public page")
    for host, link in ext.official_profiles.items():
        prov(f"profile:{host}", link, False)

    # Record observed public contacts in the contacts table (never guessed).
    _record_contact(pid, "email", ext.public_email, url)
    _record_contact(pid, "phone", ext.public_phone, url)

    _rescore(pid)
    from . import events
    events.broadcast("prospects", {"prospect_id": pid, "created": created})
    result["ok"] = True
    return result


def _record_contact(pid: int, channel: str, value: str, source_url: str) -> None:
    if not value:
        return
    with db_conn() as conn:
        dup = conn.execute(
            "SELECT id FROM contacts WHERE prospect_id=? AND channel=? AND value=?",
            (pid, channel, value),
        ).fetchone()
        if dup:
            return
        conn.execute(
            "INSERT INTO contacts(prospect_id,channel,value,status,source_url,last_checked_at) VALUES(?,?,?,?,?,?)",
            (pid, channel, value, "observed", source_url, now_iso()),
        )


def _same_host(a: str, b: str) -> bool:
    from .extraction import normalize_domain
    na, nb = normalize_domain(a), normalize_domain(b)
    return bool(na) and (na == nb or na.endswith("." + nb) or nb.endswith("." + na))


def _rescore(pid: int) -> dict[str, Any]:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id=?", (pid,)).fetchone()
        if row is None:
            return {}
        ev_count = conn.execute("SELECT COUNT(*) c FROM evidence WHERE prospect_id=?", (pid,)).fetchone()["c"]
        ver_count = conn.execute(
            "SELECT COUNT(*) c FROM field_provenance WHERE prospect_id=? AND status='verified'", (pid,)
        ).fetchone()["c"]
        profiles = json.loads(row["official_profiles"] or "{}")

    site = row["official_site"]
    has_site = bool(site)
    signals = {
        "has_website": has_site,
        "website_quality": "basic" if has_site else "none",
        "has_mobile_meta": False,
        "has_contact_form": False,
        "has_booking": False,
        "has_official_profile": bool(profiles),
        "public_email": bool(row["public_email"]),
        "public_phone": bool(row["public_phone"]),
        "evidence_count": ev_count,
        "verified_field_count": ver_count,
        "commercial_fit": "strong" if row["business_name"] and row["description"] and row["location"] else
                          ("partial" if row["business_name"] else "weak"),
        "service_fit": "partial" if has_site else "strong",
        "buying_signal": False,
        "last_activity_days": None,
    }
    # Website quality refinements only if actually inspected
    with db_conn() as conn:
        resp = conn.execute("SELECT http_status, raw_excerpt FROM evidence WHERE prospect_id=? ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
    if resp and resp["raw_excerpt"]:
        low = resp["raw_excerpt"].lower()
        signals["has_mobile_meta"] = "viewport" in low
        signals["has_contact_form"] = "contact" in low and ("<form" in low or "mailto:" in low)
        signals["has_booking"] = "book" in low or "appointment" in low
        if signals["has_mobile_meta"] and signals["has_contact_form"]:
            signals["website_quality"] = "good"
        elif not signals["has_mobile_meta"]:
            signals["website_quality"] = "poor" if has_site else "none"

    score, band, factors = compute_score(signals)
    services = recommend_services(signals, get_setting("owner_services"))
    with db_conn() as conn:
        conn.execute("UPDATE prospects SET score=?, score_band=?, updated_at=? WHERE id=?", (score, band, now_iso(), pid))
        conn.execute("DELETE FROM score_factors WHERE prospect_id=?", (pid,))
        for f in factors:
            conn.execute(
                "INSERT INTO score_factors(prospect_id,factor,weight_max,points,explanation,evidence_refs,created_at) VALUES(?,?,?,?,?,?,?)",
                (pid, f.factor, f.weight_max, f.points, f.explanation, json.dumps(f.evidence_refs), now_iso()),
            )
        conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (f"recommended_services:{pid}", json.dumps(services)))
    return {"score": score, "band": band, "signals": signals, "services": services}
