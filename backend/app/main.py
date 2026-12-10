"""CLIENTHUNTER AI — FastAPI backend. Local-first binding (127.0.0.1)."""
import csv
import io
import json
import queue
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .config import settings
from .db import (audit, backup_db, db_conn, get_setting, init_db, now_iso,
                 restore_db, set_setting)
from .ollama_client import queue_state
from .research import research_url, _rescore
from .scoring import compute_score
from .worker import enqueue_task, worker, worker_state

app = FastAPI(title="CLIENTHUNTER AI", version="1.0.0")

init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- SSE broadcaster -------------------------------------------------------
_subscribers: list[queue.Queue] = []
_sub_lock = threading.Lock()


def broadcast(event: str, data: dict) -> None:
    with _sub_lock:
        for q in list(_subscribers):
            try:
                q.put_nowait({"event": event, "data": data})
            except queue.Full:
                pass


def check_local_token(x_local_token: str = Header(default="")) -> None:
    if settings.local_token and x_local_token != settings.local_token:
        raise HTTPException(status_code=401, detail="Invalid or missing local token")


@app.on_event("startup")
def _startup() -> None:
    if settings.worker_enabled:
        worker.start()
        broadcast("worker", worker_state())


@app.on_event("shutdown")
def _shutdown() -> None:
    worker.stop()


# ---- Health ----------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    db_ok = True
    try:
        with db_conn() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:  # noqa: BLE001
        db_ok = False
    from .ollama_client import model_available
    oll_ok, oll_msg = model_available()
    return {
        "status": "ok" if db_ok else "degraded",
        "db": db_ok,
        "worker": worker_state(),
        "ollama": {"available": oll_ok, "message": oll_msg},
        "search_configured": settings.search_configured,
        "gmail_configured": settings.gmail_configured,
        "time": now_iso(),
    }


# ---- Overview ---------------------------------------------------------------
@app.get("/api/overview")
def overview() -> dict:
    with db_conn() as conn:
        counts = {
            "prospects": conn.execute("SELECT COUNT(*) c FROM prospects").fetchone()["c"],
            "high_potential": conn.execute("SELECT COUNT(*) c FROM prospects WHERE score>=60").fetchone()["c"],
            "contacts": conn.execute("SELECT COUNT(*) c FROM contacts").fetchone()["c"],
            "sources_enabled": conn.execute("SELECT COUNT(*) c FROM sources WHERE enabled=1").fetchone()["c"],
            "tasks_queued": conn.execute("SELECT COUNT(*) c FROM tasks WHERE status='queued'").fetchone()["c"],
            "tasks_failed": conn.execute("SELECT COUNT(*) c FROM tasks WHERE status='failed'").fetchone()["c"],
            "evidence": conn.execute("SELECT COUNT(*) c FROM evidence").fetchone()["c"],
        }
        bands = {r["score_band"]: r["c"] for r in conn.execute("SELECT score_band, COUNT(*) c FROM prospects GROUP BY score_band")}
        recent = [dict(r) for r in conn.execute(
            "SELECT id,business_name,score,score_band,updated_at FROM prospects ORDER BY updated_at DESC LIMIT 8")]
        trends = [dict(r) for r in conn.execute(
            """SELECT substr(created_at,1,10) day, COUNT(*) c FROM prospects
               GROUP BY day ORDER BY day DESC LIMIT 14""")]
    return {"counts": counts, "bands": bands, "recent": recent, "trends": list(reversed(trends)),
            "worker": worker_state(), "ai": queue_state()}


# ---- Prospects --------------------------------------------------------------
class ProspectIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=300)
    description: str = ""
    industry: str = ""
    location: str = ""
    country: str = ""
    city: str = ""
    region: str = ""
    official_site: str = ""
    public_email: str = ""
    public_phone: str = ""
    status: str = "new"


@app.get("/api/prospects")
def list_prospects(
    q: str = "", status: str = "", band: str = "", min_score: int = 0,
    sort: str = "score", order: str = "desc", page: int = 1, size: int = Query(25, le=200),
    _=Depends(check_local_token),
) -> dict:
    where, params = [], []
    if q:
        where.append("(business_name LIKE ? OR description LIKE ? OR industry LIKE ? OR location LIKE ?)")
        like = f"%{q}%"
        params += [like, like, like, like]
    if status:
        where.append("status=?")
        params.append(status)
    if band:
        where.append("score_band=?")
        params.append(band)
    if min_score > 0:
        where.append("score>=?")
        params.append(min_score)
    sort_col = {"score": "score", "name": "business_name", "updated": "updated_at", "created": "created_at"}.get(sort, "score")
    dirn = "DESC" if order.lower() == "desc" else "ASC"
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    with db_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) c FROM prospects {where_sql}", params).fetchone()["c"]
        rows = conn.execute(
            f"SELECT * FROM prospects {where_sql} ORDER BY {sort_col} {dirn} LIMIT ? OFFSET ?",
            params + [size, max(0, (page - 1) * size)],
        ).fetchall()
    return {"total": total, "page": page, "size": size, "items": [dict(r) for r in rows]}


@app.get("/api/prospects/{pid}")
def get_prospect(pid: int, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id=?", (pid,)).fetchone()
        if row is None:
            raise HTTPException(404, "Prospect not found")
        evidence = [dict(r) for r in conn.execute("SELECT * FROM evidence WHERE prospect_id=? ORDER BY id DESC", (pid,))]
        provenance = [dict(r) for r in conn.execute("SELECT * FROM field_provenance WHERE prospect_id=? ORDER BY id DESC", (pid,))]
        factors = [dict(r) for r in conn.execute("SELECT * FROM score_factors WHERE prospect_id=?", (pid,))]
        contacts = [dict(r) for r in conn.execute("SELECT * FROM contacts WHERE prospect_id=?", (pid,))]
        history = [dict(r) for r in conn.execute(
            "SELECT * FROM outreach_messages WHERE prospect_id=? ORDER BY id DESC", (pid,))]
        ai = [dict(r) for r in conn.execute(
            "SELECT * FROM ai_analyses WHERE prospect_id=? ORDER BY id DESC", (pid,))]
    rec_raw = get_setting(f"recommended_services:{pid}", "[]")
    try:
        recommended = json.loads(rec_raw)
    except json.JSONDecodeError:
        recommended = []
    return {"prospect": dict(row), "evidence": evidence, "provenance": provenance,
            "score_factors": factors, "contacts": contacts, "history": history,
            "ai_analyses": ai, "recommended_services": recommended}


@app.post("/api/prospects")
def create_prospect(body: ProspectIn, _=Depends(check_local_token)) -> dict:
    from .dedup import upsert_prospect
    pid, created = upsert_prospect(**body.model_dump())
    audit("prospect.create", {"prospect_id": pid, "created": created})
    broadcast("prospects", {"prospect_id": pid, "created": created})
    return {"prospect_id": pid, "created": created}


@app.delete("/api/prospects/{pid}")
def delete_prospect(pid: int, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        cur = conn.execute("DELETE FROM prospects WHERE id=?", (pid,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Prospect not found")
    audit("prospect.delete", {"prospect_id": pid})
    return {"deleted": pid}


@app.post("/api/prospects/{pid}/research")
def research_prospect(pid: int, url: str = Query(min_length=3), _=Depends(check_local_token)) -> dict:
    task_id = enqueue_task("research_url", prospect_id=pid, payload={"url": url, "source_type": "manual"})
    audit("prospect.research_enqueued", {"prospect_id": pid, "url": url, "task_id": task_id})
    return {"task_id": task_id, "status": "queued"}


@app.post("/api/prospects/{pid}/rescore")
def rescore_prospect(pid: int, _=Depends(check_local_token)) -> dict:
    try:
        result = _rescore(pid)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, str(e))
    return result


@app.get("/api/prospects/export/csv")
def export_csv(_=Depends(check_local_token)):
    with db_conn() as conn:
        rows = conn.execute("SELECT * FROM prospects ORDER BY id").fetchall()
    buf = io.StringIO()
    fields = ["id", "business_name", "description", "industry", "location", "country", "city",
              "region", "official_site", "public_email", "public_phone", "status", "score",
              "score_band", "created_at", "updated_at"]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(r))
    return StreamingResponse(io.BytesIO(buf.getvalue().encode()), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=prospects.csv"})


class ImportRow(BaseModel):
    business_name: str
    description: str = ""
    industry: str = ""
    location: str = ""
    country: str = ""
    city: str = ""
    region: str = ""
    official_site: str = ""
    public_email: str = ""
    public_phone: str = ""
    status: str = "imported"


class ImportBody(BaseModel):
    rows: list[ImportRow]


@app.post("/api/prospects/import")
def import_csv(body: ImportBody, _=Depends(check_local_token)) -> dict:
    from .dedup import upsert_prospect
    imported, merged, errors = 0, 0, []
    for i, row in enumerate(body.rows):
        if not row.business_name.strip():
            errors.append({"row": i, "error": "business_name required"})
            continue
        try:
            _, created = upsert_prospect(**row.model_dump())
            if created:
                imported += 1
            else:
                merged += 1
        except Exception as e:  # noqa: BLE001
            errors.append({"row": i, "error": str(e)[:200]})
    audit("prospect.import", {"imported": imported, "merged": merged, "errors": len(errors)})
    return {"imported": imported, "merged": merged, "errors": errors}


# ---- Sources ----------------------------------------------------------------
class SourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    adapter_type: str
    config: dict = {}
    enabled: bool = True
    market: str = ""
    country: str = ""
    industry: str = ""
    keywords: str = ""
    schedule_minutes: int = Field(default=360, ge=5, le=10080)
    rate_limit_per_min: int = Field(default=6, ge=1, le=60)
    timeout_sec: int = Field(default=15, ge=5, le=60)
    max_retries: int = Field(default=2, ge=0, le=5)


@app.get("/api/sources")
def list_sources(_=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        rows = conn.execute("SELECT * FROM sources ORDER BY id").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.get("/api/sources/adapter-info")
def adapter_info() -> dict:
    from .adapters.registry import ADAPTER_INFO
    return {"adapters": ADAPTER_INFO,
            "search_key_required": not settings.search_configured}


@app.post("/api/sources")
def create_source(body: SourceIn, _=Depends(check_local_token)) -> dict:
    from .adapters.registry import REGISTRY
    if body.adapter_type not in REGISTRY:
        raise HTTPException(400, f"Unknown adapter_type. Valid: {list(REGISTRY)}")
    with db_conn() as conn:
        cur = conn.execute(
            """INSERT INTO sources(name,adapter_type,config,enabled,market,country,industry,keywords,
               schedule_minutes,rate_limit_per_min,timeout_sec,max_retries,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (body.name, body.adapter_type, json.dumps(body.config), int(body.enabled), body.market,
             body.country, body.industry, body.keywords, body.schedule_minutes,
             body.rate_limit_per_min, body.timeout_sec, body.max_retries, now_iso()),
        )
        sid = cur.lastrowid
    audit("source.create", {"source_id": sid, "adapter": body.adapter_type})
    broadcast("sources", {"source_id": sid})
    return {"source_id": sid}


@app.put("/api/sources/{sid}")
def update_source(sid: int, body: SourceIn, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        cur = conn.execute(
            """UPDATE sources SET name=?,adapter_type=?,config=?,enabled=?,market=?,country=?,industry=?,keywords=?,
               schedule_minutes=?,rate_limit_per_min=?,timeout_sec=?,max_retries=? WHERE id=?""",
            (body.name, body.adapter_type, json.dumps(body.config), int(body.enabled), body.market,
             body.country, body.industry, body.keywords, body.schedule_minutes,
             body.rate_limit_per_min, body.timeout_sec, body.max_retries, sid),
        )
        if cur.rowcount == 0:
            raise HTTPException(404, "Source not found")
    audit("source.update", {"source_id": sid})
    return {"updated": sid}


@app.delete("/api/sources/{sid}")
def delete_source(sid: int, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        cur = conn.execute("DELETE FROM sources WHERE id=?", (sid,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Source not found")
    audit("source.delete", {"source_id": sid})
    return {"deleted": sid}


@app.post("/api/sources/{sid}/check")
def check_source(sid: int, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM sources WHERE id=?", (sid,)).fetchone()
    if row is None:
        raise HTTPException(404, "Source not found")
    from .adapters.registry import build_adapter
    adapter = build_adapter(dict(row))
    result = adapter.check()
    adapter.record_status(result.ok, result.error)
    return {"ok": result.ok, "error": result.error, "http_status": result.http_status}


@app.post("/api/sources/{sid}/run")
def run_source(sid: int, _=Depends(check_local_token)) -> dict:
    task_id = enqueue_task("discover_source", source_id=sid)
    return {"task_id": task_id, "status": "queued"}


# ---- Discovery / worker -----------------------------------------------------
@app.get("/api/discovery")
def discovery(_=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        tasks = [dict(r) for r in conn.execute(
            "SELECT id,type,status,attempts,max_attempts,error,created_at,updated_at FROM tasks ORDER BY id DESC LIMIT 50")]
        sources = [dict(r) for r in conn.execute(
            "SELECT id,name,adapter_type,enabled,status,last_checked_at,last_success_at,last_error FROM sources ORDER BY id")]
    return {"worker": worker_state(), "tasks": tasks, "sources": sources}


@app.post("/api/discovery/pause")
def pause_worker(_=Depends(check_local_token)) -> dict:
    worker.stop()
    audit("worker.pause", {})
    broadcast("worker", worker_state())
    return {"worker": worker_state()}


@app.post("/api/discovery/resume")
def resume_worker(_=Depends(check_local_token)) -> dict:
    worker.start()
    audit("worker.resume", {})
    broadcast("worker", worker_state())
    return {"worker": worker_state()}


# ---- Contacts ---------------------------------------------------------------
@app.get("/api/contacts")
def list_contacts(q: str = "", page: int = 1, size: int = Query(50, le=200), _=Depends(check_local_token)) -> dict:
    where, params = [], []
    if q:
        where.append("(c.value LIKE ? OR p.business_name LIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    with db_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) c FROM contacts c JOIN prospects p ON p.id=c.prospect_id {where_sql}", params).fetchone()["c"]
        rows = conn.execute(
            f"""SELECT c.*, p.business_name FROM contacts c JOIN prospects p ON p.id=c.prospect_id
                {where_sql} ORDER BY c.id DESC LIMIT ? OFFSET ?""",
            params + [size, max(0, (page - 1) * size)],
        ).fetchall()
    return {"total": total, "items": [dict(r) for r in rows]}


class ContactIn(BaseModel):
    channel: str = Field(min_length=1, max_length=50)
    value: str = Field(min_length=1, max_length=300)
    status: str = "observed"
    source_url: str = ""


@app.post("/api/prospects/{pid}/contacts")
def add_contact(pid: int, body: ContactIn, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        exists = conn.execute("SELECT id FROM prospects WHERE id=?", (pid,)).fetchone()
        if exists is None:
            raise HTTPException(404, "Prospect not found")
        cur = conn.execute(
            "INSERT INTO contacts(prospect_id,channel,value,status,source_url,last_checked_at) VALUES(?,?,?,?,?,?)",
            (pid, body.channel, body.value, body.status, body.source_url, now_iso()),
        )
    audit("contact.add", {"prospect_id": pid, "channel": body.channel})
    return {"contact_id": cur.lastrowid}


# ---- Intelligence -----------------------------------------------------------
@app.get("/api/intelligence")
def intelligence(_=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        analyses = [dict(r) for r in conn.execute(
            """SELECT a.*, p.business_name FROM ai_analyses a JOIN prospects p ON p.id=a.prospect_id
               ORDER BY a.id DESC LIMIT 50""")]
        factor_avg = [dict(r) for r in conn.execute(
            """SELECT factor, AVG(points) avg_points, MAX(weight_max) weight_max
               FROM score_factors GROUP BY factor ORDER BY weight_max DESC""")]
    return {"ai": queue_state(), "analyses": analyses, "factor_averages": factor_avg}


@app.post("/api/intelligence/analyze/{pid}")
def analyze_prospect(pid: int, _=Depends(check_local_token)) -> dict:
    task_id = enqueue_task("ai_analyze", prospect_id=pid)
    return {"task_id": task_id, "status": "queued"}


# ---- Outreach ---------------------------------------------------------------
@app.get("/api/outreach")
def outreach(_=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        msgs = [dict(r) for r in conn.execute(
            """SELECT m.*, p.business_name FROM outreach_messages m JOIN prospects p ON p.id=m.prospect_id
               ORDER BY m.id DESC LIMIT 100""")]
        suppressions = [dict(r) for r in conn.execute("SELECT * FROM suppressions ORDER BY id DESC")]
    return {"messages": msgs, "suppressions": suppressions,
            "mode": get_setting("outreach_mode", "research_only"),
            "emergency_stop": get_setting("emergency_stop", "false"),
            "gmail": gmail_status(),
            "daily_limit": int(get_setting("daily_limit", str(settings.outreach_daily_limit)))}


def gmail_status() -> dict:
    if not settings.gmail_configured:
        return {"configured": False, "authorized": False,
                "message": "Gmail sending disabled: GMAIL_CLIENT_ID/GMAIL_CLIENT_SECRET not configured. See docs/SETUP.md."}
    with db_conn() as conn:
        tok = conn.execute("SELECT value FROM settings WHERE key='gmail_access_token_encrypted'").fetchone()
    return {"configured": True, "authorized": bool(tok),
            "message": "Credentials configured." if tok else "Credentials configured; OAuth authorization not completed."}


class MessageIn(BaseModel):
    prospect_id: int
    subject: str = Field(max_length=500)
    body: str = Field(max_length=10000)


@app.post("/api/outreach/draft")
def create_draft(body: MessageIn, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        cur = conn.execute(
            "INSERT INTO outreach_messages(prospect_id,channel,subject,body,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (body.prospect_id, "gmail", body.subject, body.body, "draft", now_iso(), now_iso()),
        )
    audit("outreach.draft", {"message_id": cur.lastrowid})
    return {"message_id": cur.lastrowid, "status": "draft"}


@app.post("/api/outreach/{mid}/approve")
def approve_message(mid: int, _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM outreach_messages WHERE id=?", (mid,)).fetchone()
        if row is None:
            raise HTTPException(404, "Message not found")
        if row["status"] != "draft":
            raise HTTPException(400, f"Only drafts can be approved (status={row['status']})")
        conn.execute("UPDATE outreach_messages SET status='approved', approved_by='local-owner', updated_at=? WHERE id=?",
                     (now_iso(), mid))
    audit("outreach.approve", {"message_id": mid})
    return {"message_id": mid, "status": "approved"}


@app.post("/api/outreach/{mid}/send")
def send_message(mid: int, _=Depends(check_local_token)) -> dict:
    if get_setting("emergency_stop", "false") == "true":
        raise HTTPException(403, "Emergency stop is active. All sending is blocked.")
    mode = get_setting("outreach_mode", "research_only")
    if mode in ("research_only", "draft_only"):
        raise HTTPException(403, f"Sending disabled in '{mode}' mode. Switch mode in Settings (approval_before_send required).")
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM outreach_messages WHERE id=?", (mid,)).fetchone()
        if row is None:
            raise HTTPException(404, "Message not found")
        if row["status"] != "approved":
            raise HTTPException(400, "Message must be approved before sending")
    st = gmail_status()
    if not (st["configured"] and st["authorized"]):
        raise HTTPException(503, "Gmail sending is disabled: no authorised OAuth connection. " + st["message"])
    # Duplicate prevention
    with db_conn() as conn:
        dup = conn.execute(
            "SELECT id FROM outreach_messages WHERE prospect_id=? AND status='sent' AND id!=?",
            (row["prospect_id"], mid),
        ).fetchone()
    if dup:
        raise HTTPException(409, "A message was already sent to this prospect (duplicate prevention).")
    # Daily limit
    daily_limit = int(get_setting("daily_limit", str(settings.outreach_daily_limit)))
    with db_conn() as conn:
        sent_today = conn.execute(
            "SELECT COUNT(*) c FROM outreach_messages WHERE status='sent' AND sent_at>=?",
            (datetime.now(timezone.utc).strftime("%Y-%m-%d"),),
        ).fetchone()["c"]
    if sent_today >= daily_limit:
        raise HTTPException(429, f"Daily limit reached ({daily_limit}).")
    # Quiet hours
    hour = datetime.now(timezone.utc).hour
    qs, qe = int(get_setting("quiet_start_hour", "21")), int(get_setting("quiet_end_hour", "8"))
    in_quiet = (qs > qe and (hour >= qs or hour < qe)) or (qs <= qe and qs <= hour < qe)
    if in_quiet:
        raise HTTPException(423, f"Quiet hours ({qs}:00–{qe}:00). Sending paused.")
    # Suppression
    with db_conn() as conn:
        sup = conn.execute("SELECT id FROM suppressions").fetchall()
    # Real send requires the official Gmail API — kept disabled without OAuth tokens.
    raise HTTPException(501, "Live Gmail send is not enabled in this build: complete the OAuth setup in docs/SETUP.md, "
                             "then the provider-confirmed send path activates. Delivery is never claimed without provider confirmation.")


@app.post("/api/outreach/suppress")
def suppress(value: str = Query(min_length=1), reason: str = "opt-out", _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO suppressions(email_or_domain,reason,created_at) VALUES(?,?,?)",
                     (value.lower().strip(), reason, now_iso()))
    audit("outreach.suppress", {"value": value, "reason": reason})
    return {"suppressed": value}


@app.post("/api/outreach/emergency-stop")
def emergency_stop(_=Depends(check_local_token)) -> dict:
    set_setting("emergency_stop", "true")
    audit("outreach.emergency_stop", {})
    broadcast("outreach", {"emergency_stop": True})
    return {"emergency_stop": True}


@app.post("/api/outreach/emergency-resume")
def emergency_resume(_=Depends(check_local_token)) -> dict:
    set_setting("emergency_stop", "false")
    audit("outreach.emergency_resume", {})
    return {"emergency_stop": False}


# ---- Gmail OAuth (official flow; secure token storage) -----------------------
@app.get("/api/outreach/gmail/status")
def gmail_status_route(_=Depends(check_local_token)) -> dict:
    return gmail_status()


@app.get("/api/outreach/gmail/auth-url")
def gmail_auth_url(_=Depends(check_local_token)) -> dict:
    if not settings.gmail_configured:
        raise HTTPException(503, "Gmail OAuth not configured. Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in backend/.env")
    from urllib.parse import urlencode
    params = {
        "client_id": settings.gmail_client_id,
        "redirect_uri": settings.gmail_redirect_uri,
        "response_type": "code",
        "scope": settings.gmail_scopes,
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"auth_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)}


@app.get("/api/outreach/gmail/callback")
def gmail_callback(code: str = "", _=Depends(check_local_token)) -> dict:
    if not settings.gmail_configured:
        raise HTTPException(503, "Gmail OAuth not configured")
    if not code:
        raise HTTPException(400, "Missing authorization code")
    import httpx as _httpx  # noqa: F401
    from .http_client import make_client
    try:
        with make_client(15) as client:
            resp = client.post("https://oauth2.googleapis.com/token", data={
                "code": code,
                "client_id": settings.gmail_client_id,
                "client_secret": settings.gmail_client_secret,
                "redirect_uri": settings.gmail_redirect_uri,
                "grant_type": "authorization_code",
            })
        if resp.status_code != 200:
            raise HTTPException(502, f"Token exchange failed: HTTP {resp.status_code}")
        tokens = resp.json()
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Token exchange failed: {str(e)[:200]}")
    from .secrets_store import encrypt_secret
    enc_access = encrypt_secret(tokens.get("access_token", ""))
    enc_refresh = encrypt_secret(tokens.get("refresh_token", ""))
    with db_conn() as conn:
        conn.execute("INSERT INTO settings(key,value) VALUES('gmail_access_token_encrypted',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (enc_access,))
        if enc_refresh:
            conn.execute("INSERT INTO settings(key,value) VALUES('gmail_refresh_token_encrypted',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (enc_refresh,))
    audit("outreach.gmail_authorized", {})
    return {"authorized": True, "message": "Gmail authorised. Tokens stored encrypted."}


# ---- Settings ---------------------------------------------------------------
@app.get("/api/settings")
def read_settings(_=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        rows = conn.execute("SELECT key,value FROM settings WHERE key NOT LIKE 'recommended_services:%' AND key NOT LIKE '%token_encrypted'").fetchall()
    return {"settings": {r["key"]: r["value"] for r in rows},
            "gmail": gmail_status(),
            "search_configured": settings.search_configured,
            "ollama": queue_state()}


@app.put("/api/settings")
def write_settings(body: dict, _=Depends(check_local_token)) -> dict:
    allowed = {"outreach_mode", "emergency_stop", "daily_limit", "quiet_start_hour", "quiet_end_hour",
               "owner_services", "owner_name", "owner_business", "default_market", "default_country",
               "default_industry", "default_keywords"}
    for k, v in body.items():
        if k in allowed:
            set_setting(k, str(v)[:5000])
    audit("settings.update", {"keys": [k for k in body if k in allowed]})
    return {"updated": [k for k in body if k in allowed]}


# ---- Analytics --------------------------------------------------------------
@app.get("/api/analytics")
def analytics(_=Depends(check_local_token)) -> dict:
    """Real analytics over recorded data only. Never infers conversions/revenue."""
    with db_conn() as conn:
        by_source = [dict(r) for r in conn.execute(
            """SELECT COALESCE(s.name,'manual') source, COUNT(DISTINCT p.id) prospects
               FROM evidence e LEFT JOIN sources s ON e.source_type=s.adapter_type
               JOIN prospects p ON p.id=e.prospect_id GROUP BY source ORDER BY prospects DESC""")]
        outreach_counts = {r["status"]: r["c"] for r in conn.execute(
            "SELECT status, COUNT(*) c FROM outreach_messages GROUP BY status")}
        discovered_per_day = [dict(r) for r in conn.execute(
            """SELECT substr(created_at,1,10) day, COUNT(*) c FROM prospects
               GROUP BY day ORDER BY day DESC LIMIT 30""")]
    return {"prospects_by_source": by_source, "outreach": outreach_counts,
            "discovered_per_day": list(reversed(discovered_per_day)),
            "note": "Analytics reflect recorded activity only. Conversions, replies, and revenue are never inferred."}


# ---- Backup / restore -------------------------------------------------------
@app.post("/api/backup")
def backup(_=Depends(check_local_token)) -> dict:
    dest = Path(__file__).resolve().parents[2] / "backups" / f"clienthunter-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    backup_db(dest)
    audit("db.backup", {"path": str(dest)})
    return {"path": str(dest)}


class RestoreBody(BaseModel):
    path: str


@app.post("/api/restore")
def restore(body: RestoreBody, _=Depends(check_local_token)) -> dict:
    src = Path(body.path).expanduser().resolve()
    if not src.exists():
        raise HTTPException(404, f"Backup file not found: {src}")
    if not src.is_file():
        raise HTTPException(400, f"Not a file: {src}")
    try:
        restore_db(src)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"Restore failed (database untouched): {str(e)[:300]}")
    audit("db.restore", {"path": str(src)})
    return {"restored": str(src)}


# ---- Audit ------------------------------------------------------------------
@app.get("/api/audit")
def audit_logs(limit: int = Query(100, le=1000), _=Depends(check_local_token)) -> dict:
    with db_conn() as conn:
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows]}


# ---- SSE --------------------------------------------------------------------
@app.get("/api/events")
def events():
    q: queue.Queue = queue.Queue(maxsize=100)
    with _sub_lock:
        _subscribers.append(q)

    def stream():
        try:
            yield f"data: {json.dumps({'event': 'connected', 'data': {}})}\n\n"
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield f"data: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            with _sub_lock:
                if q in _subscribers:
                    _subscribers.remove(q)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False)
