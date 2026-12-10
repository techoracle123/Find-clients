"""Normalised matching + evidence-preserving merge."""
import json
from typing import Optional

from .db import db_conn, now_iso
from .extraction import normalize_domain, normalize_name


def find_existing(business_name: str, official_site: str) -> Optional[int]:
    nname = normalize_name(business_name)
    ndomain = normalize_domain(official_site)
    with db_conn() as conn:
        if ndomain:
            row = conn.execute(
                "SELECT id FROM prospects WHERE normalized_domain=? ORDER BY id LIMIT 1", (ndomain,)
            ).fetchone()
            if row:
                return int(row["id"])
        if nname:
            row = conn.execute(
                "SELECT id FROM prospects WHERE normalized_name=? ORDER BY id LIMIT 1", (nname,)
            ).fetchone()
            if row:
                return int(row["id"])
    return None


def upsert_prospect(
    business_name: str,
    description: str = "",
    industry: str = "",
    location: str = "",
    country: str = "",
    city: str = "",
    region: str = "",
    official_site: str = "",
    public_email: str = "",
    public_phone: str = "",
    official_profiles: Optional[dict] = None,
    status: str = "new",
) -> tuple[int, bool]:
    """Returns (prospect_id, created). Merges without discarding evidence."""
    official_profiles = official_profiles or {}
    existing = find_existing(business_name, official_site)
    now = now_iso()
    if existing is None:
        with db_conn() as conn:
            cur = conn.execute(
                """INSERT INTO prospects(business_name,normalized_name,normalized_domain,description,industry,
                   location,country,city,region,official_site,public_email,public_phone,official_profiles,status,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    business_name, normalize_name(business_name), normalize_domain(official_site),
                    description, industry, location, country, city, region, official_site,
                    public_email, public_phone, json.dumps(official_profiles), status, now, now,
                ),
            )
            pid = int(cur.lastrowid)
        return pid, True
    # Merge: fill empty fields only; never overwrite observed values with empties.
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id=?", (existing,)).fetchone()
        merged_profiles = json.loads(row["official_profiles"] or "{}")
        merged_profiles.update({k: v for k, v in official_profiles.items() if v})
        conn.execute(
            """UPDATE prospects SET
               description=CASE WHEN description='' THEN ? ELSE description END,
               industry=CASE WHEN industry='' THEN ? ELSE industry END,
               location=CASE WHEN location='' THEN ? ELSE location END,
               country=CASE WHEN country='' THEN ? ELSE country END,
               city=CASE WHEN city='' THEN ? ELSE city END,
               region=CASE WHEN region='' THEN ? ELSE region END,
               official_site=CASE WHEN official_site='' THEN ? ELSE official_site END,
               public_email=CASE WHEN public_email='' THEN ? ELSE public_email END,
               public_phone=CASE WHEN public_phone='' THEN ? ELSE public_phone END,
               official_profiles=?, updated_at=? WHERE id=?""",
            (description, industry, location, country, city, region, official_site,
             public_email, public_phone, json.dumps(merged_profiles), now, existing),
        )
    return existing, False


def add_evidence(prospect_id: int, source_url: str, source_type: str, title: str,
                 snippet: str, http_status: int | None, content_hash: str, raw_excerpt: str) -> int:
    with db_conn() as conn:
        cur = conn.execute(
            """INSERT INTO evidence(prospect_id,source_url,source_type,title,snippet,fetched_at,http_status,content_hash,raw_excerpt)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (prospect_id, source_url, source_type, title, snippet, now_iso(), http_status, content_hash, raw_excerpt[:5000]),
        )
        return int(cur.lastrowid)


def add_provenance(prospect_id: int, field_name: str, value: str, status: str,
                   source_url: str, evidence_id: int | None, notes: str = "") -> None:
    with db_conn() as conn:
        conn.execute(
            """INSERT INTO field_provenance(prospect_id,field_name,value,status,source_url,evidence_id,observed_at,notes)
               VALUES(?,?,?,?,?,?,?,?)""",
            (prospect_id, field_name, value, status, source_url, evidence_id, now_iso(), notes),
        )
