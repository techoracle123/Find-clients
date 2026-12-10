"""Autonomous discovery engine.

Runs in a background thread inside the backend process, independent of the
dashboard being open. It keeps a persistent queue of (market x industry x source)
jobs in SQLite, executes them one at a time, saves candidates through the shared
ingest layer, and schedules follow-up work.

Design notes that matter for reliability:

* **Persistent queue** — jobs live in the database, so a crash or restart loses
  nothing. ``recover_stale_jobs`` returns interrupted jobs to "queued".
* **Single writer** — a heartbeat lease in ``engine_state`` stops two processes
  from running the engine at once (e.g. double-clicked start script).
* **Rotation** — a job for the same market/industry is not repeated within
  ``discovery_revisit_days``; fresh combinations are queued instead, which also
  spreads discovery across countries and industries over time.
* **Honest failure** — when a source is down (Overpass 502, no internet), the
  job is retried with backoff and the source is marked degraded. Nothing is
  invented, and no prospect is created from a failed request.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import DiscoveryJob, DiscoveryRun, EngineState, OpportunityScore, Prospect, SourceState
from app.services import settings_service

log = logging.getLogger(__name__)

_LEASE_SECONDS = 45
_STALE_JOB_MINUTES = 15
_MAX_ATTEMPTS = 4
_thread: threading.Thread | None = None
_stop = threading.Event()

DEFAULT_MARKETS = [
    {"country": "Nigeria", "city": "Kano", "region": "Kano State"},
    {"country": "Nigeria", "city": "Lagos", "region": "Lagos State"},
    {"country": "Nigeria", "city": "Abuja", "region": "FCT"},
    {"country": "Nigeria", "city": "Port Harcourt", "region": "Rivers State"},
    {"country": "United Kingdom", "city": "London", "region": "England"},
    {"country": "United States", "city": "New York", "region": "NY"},
    {"country": "Canada", "city": "Toronto", "region": "Ontario"},
    {"country": "Australia", "city": "Sydney", "region": "NSW"},
    {"country": "United Arab Emirates", "city": "Dubai", "region": "Dubai"},
]

DEFAULT_INDUSTRIES = [
    "Hotels", "Private schools", "Real estate", "Restaurants", "Clinics",
    "Logistics", "Retail shops", "Marketing agencies", "Construction",
    "Law firms", "Travel agencies", "Gyms", "Beauty salons", "Car dealers",
]


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _owner() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


def _setting_json(db: Session, key: str, fallback):
    raw = settings_service.get_setting(db, key)
    if not raw:
        return fallback
    try:
        value = json.loads(raw)
        return value if isinstance(value, list) and value else fallback
    except (ValueError, TypeError):
        return fallback


def markets(db: Session) -> list[dict]:
    out = []
    for item in _setting_json(db, "discovery_markets", DEFAULT_MARKETS):
        if isinstance(item, dict) and item.get("city") and item.get("country"):
            out.append({"city": str(item["city"]), "country": str(item["country"]),
                        "region": str(item.get("region", ""))})
        elif isinstance(item, str) and "," in item:
            city, country = [p.strip() for p in item.split(",", 1)]
            if city and country:
                out.append({"city": city, "country": country, "region": ""})
    return out or DEFAULT_MARKETS


def industries(db: Session) -> list[str]:
    return [str(i) for i in _setting_json(db, "discovery_industries", DEFAULT_INDUSTRIES)] or DEFAULT_INDUSTRIES


def _interleave_by_country(items: list[dict]) -> list[dict]:
    """Round-robin markets by country so a short queue still spans several countries."""
    buckets: dict[str, list[dict]] = {}
    for item in items:
        buckets.setdefault(item["country"], []).append(item)
    ordered: list[dict] = []
    while any(buckets.values()):
        for country in list(buckets):
            if buckets[country]:
                ordered.append(buckets[country].pop(0))
    return ordered


def enabled(db: Session) -> bool:
    return settings_service.get_setting(db, "discovery_enabled") != "false"


# --------------------------------------------------------------------------- #
# Lease: one engine per database
# --------------------------------------------------------------------------- #
def _owner_is_dead(owner: str) -> bool:
    """Best-effort check that a same-host lease owner process no longer exists.

    Safe on both platforms: never signals or terminates the other process, it
    only asks whether the PID is still alive. Unknown cases return False so a
    live (or remote) engine is never stolen from.
    """
    if ":" not in (owner or ""):
        return False
    host, pid_text = owner.rsplit(":", 1)
    if host != socket.gethostname():
        return False
    try:
        pid = int(pid_text)
    except ValueError:
        return False
    if pid == os.getpid():
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return True
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(handle)
            return code.value != STILL_ACTIVE
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)  # POSIX: signal 0 only checks existence
        return False
    except ProcessLookupError:
        return True
    except (PermissionError, OSError):
        return False


def acquire_lease(db: Session, owner: str | None = None) -> bool:
    owner = owner or _owner()
    state = db.get(EngineState, 1)
    if state is None:
        state = EngineState(id=1, owner=owner, heartbeat_at=_now())
        db.add(state)
        db.commit()
        return True
    fresh = state.heartbeat_at and (_now() - state.heartbeat_at) < timedelta(seconds=_LEASE_SECONDS)
    if fresh and state.owner and state.owner != owner and not _owner_is_dead(state.owner):
        return False
    if state.owner and state.owner != owner:
        log.info("Taking over discovery lease from %s (process gone)", state.owner)
    state.owner = owner
    state.heartbeat_at = _now()
    db.commit()
    return True


def release_lease(db: Session) -> None:
    state = db.get(EngineState, 1)
    if state and state.owner == _owner():
        state.owner = ""
        state.heartbeat_at = None
        db.commit()


def lease_holder(db: Session) -> dict:
    state = db.get(EngineState, 1)
    if not state:
        return {"owner": "", "held": False, "heartbeat_at": None}
    fresh = bool(state.heartbeat_at and (_now() - state.heartbeat_at) < timedelta(seconds=_LEASE_SECONDS))
    return {"owner": state.owner, "held": fresh,
            "heartbeat_at": state.heartbeat_at.isoformat() if state.heartbeat_at else None}


# --------------------------------------------------------------------------- #
# Queue management
# --------------------------------------------------------------------------- #
def recover_stale_jobs(db: Session) -> int:
    """Return jobs left 'running' by a crash/restart to the queue."""
    cutoff = _now() - timedelta(minutes=_STALE_JOB_MINUTES)
    stale = (db.query(DiscoveryJob)
             .filter(DiscoveryJob.status == "running")
             .filter((DiscoveryJob.started_at.is_(None)) | (DiscoveryJob.started_at < cutoff))
             .all())
    for job in stale:
        job.status = "queued"
        job.last_error = (job.last_error or "") + "\nRecovered after interrupted run."
        job.started_at = None
    if stale:
        db.commit()
        log.info("Recovered %s interrupted discovery job(s)", len(stale))
    return len(stale)


def seed_jobs(db: Session, force: bool = False) -> int:
    """Queue unseen market/industry combinations until the queue is deep enough."""
    depth = int(settings_service.get_setting(db, "discovery_queue_depth") or 8)
    queued = db.query(DiscoveryJob).filter(DiscoveryJob.status == "queued").count()
    if not force and queued >= depth:
        return 0

    revisit_days = int(settings_service.get_setting(db, "discovery_revisit_days") or 7)
    cutoff = _now() - timedelta(days=max(1, revisit_days))
    recent = db.query(DiscoveryJob).filter(DiscoveryJob.created_at >= cutoff).all()
    seen = {(j.city.lower(), j.country.lower(), (j.industry or "").lower()) for j in recent}
    active = {(j.city.lower(), j.country.lower(), (j.industry or "").lower())
              for j in db.query(DiscoveryJob).filter(DiscoveryJob.status.in_(["queued", "running"])).all()}

    # Diagonal ordering of (industry, market) pairs keeps the queue varied:
    # consecutive jobs differ in both country and industry instead of exhausting
    # one city before moving on.
    market_list, industry_list = _interleave_by_country(markets(db)), industries(db)
    pairs = sorted(
        ((mi, ii) for ii in range(len(industry_list)) for mi in range(len(market_list))),
        key=lambda p: (p[0] + p[1], p[1], p[0]),
    )

    max_queue = int(settings_service.get_setting(db, "discovery_max_queue") or 200)
    added = 0
    for market_index, industry_index in pairs:
        if queued + added >= max_queue:
            break
        market, industry = market_list[market_index], industry_list[industry_index]
        key = (market["city"].lower(), market["country"].lower(), industry.lower())
        if key in seen or key in active:
            continue
        db.add(DiscoveryJob(source="openstreetmap", city=market["city"], country=market["country"],
                            region=market["region"], industry=industry, status="queued",
                            priority=100, created_at=_now()))
        active.add(key)
        added += 1
        if not force and queued + added >= max(depth, 1):
            break
    if added:
        db.commit()
        log.info("Queued %s new discovery job(s)", added)
    return added


def claim_next_job(db: Session) -> DiscoveryJob | None:
    now = _now()
    job = (db.query(DiscoveryJob)
           .filter(DiscoveryJob.status == "queued")
           .filter((DiscoveryJob.next_attempt_at.is_(None)) | (DiscoveryJob.next_attempt_at <= now))
           .order_by(DiscoveryJob.priority.asc(), DiscoveryJob.created_at.asc())
           .first())
    if not job:
        return None
    job.status = "running"
    job.started_at = now
    job.attempts = (job.attempts or 0) + 1
    db.commit()
    return job


# --------------------------------------------------------------------------- #
# Executing one job
# --------------------------------------------------------------------------- #
def _source_state(db: Session, source: str) -> SourceState:
    state = db.query(SourceState).filter_by(source=source).first()
    if state is None:
        state = SourceState(source=source, status="unknown")
        db.add(state)
        db.flush()
    return state


def execute_job(db: Session, job: DiscoveryJob) -> dict:
    """Run one job against its source. Never raises: failures are recorded."""
    from app.services import osm_discovery
    from app.services.prospect_ingest import ingest_candidates

    limit = int(settings_service.get_setting(db, "discovery_job_limit") or 25)
    radius = int(settings_service.get_setting(db, "discovery_radius_m") or 6000)
    run = DiscoveryRun(started_at=_now(), note=f"{job.source}: {job.city}, {job.country} — {job.industry}")
    db.add(run)
    db.flush()
    state = _source_state(db, job.source)

    try:
        elements = osm_discovery.fetch_candidates(job.city, job.country, job.industry,
                                                  radius_m=radius, limit=limit)
        result = ingest_candidates(elements, city=job.city, country=job.country,
                                   industry=job.industry, db=db)
        counts = result["counts"]
        job.status = "done"
        job.finished_at = _now()
        job.candidates_found = len(elements)
        job.prospects_created = counts["created"]
        job.duplicates_skipped = counts["merged"] + counts["skipped"]
        job.last_error = ""
        state.status = "ok"
        state.consecutive_failures = 0
        state.last_success_at = _now()
        state.last_results = counts["created"]
        state.last_error = ""
        run.jobs_run = 1
        run.candidates_found = len(elements)
        run.prospects_created = counts["created"]
        run.duplicates_skipped = job.duplicates_skipped
        log.info("Discovery job %s (%s, %s / %s): %s candidates, %s new",
                 job.id, job.city, job.country, job.industry, len(elements), counts["created"])
        outcome = {"job_id": job.id, "ok": True, "candidates": len(elements),
                   "created": counts["created"], "merged": counts["merged"]}
    except Exception as exc:  # noqa: BLE001 - every failure is recorded, never crashes the engine
        message = str(exc)[:500]
        job.last_error = message
        state.consecutive_failures = (state.consecutive_failures or 0) + 1
        state.last_error_at = _now()
        state.last_error = message[:400]
        state.status = "down" if state.consecutive_failures >= 3 else "degraded"
        if (job.attempts or 0) >= _MAX_ATTEMPTS:
            job.status = "failed"
            job.finished_at = _now()
        else:
            job.status = "queued"
            backoff = min(60 * (2 ** (job.attempts or 1)), 3600)
            job.next_attempt_at = _now() + timedelta(seconds=backoff)
        run.errors = 1
        run.note = f"{run.note} — {message[:200]}"
        log.warning("Discovery job %s failed: %s", job.id, message)
        outcome = {"job_id": job.id, "ok": False, "error": message}

    run.finished_at = _now()
    db.commit()
    return outcome


# --------------------------------------------------------------------------- #
# Status for the dashboard
# --------------------------------------------------------------------------- #
def status(db: Session) -> dict:
    now = _now()
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    queued = db.query(DiscoveryJob).filter(DiscoveryJob.status == "queued").count()
    running = db.query(DiscoveryJob).filter(DiscoveryJob.status == "running").count()
    done = db.query(DiscoveryJob).filter(DiscoveryJob.status == "done").count()
    failed = db.query(DiscoveryJob).filter(DiscoveryJob.status == "failed").count()
    last_run = db.query(DiscoveryRun).order_by(DiscoveryRun.id.desc()).first()
    state = db.get(EngineState, 1)
    sources = []
    for row in db.query(SourceState).order_by(SourceState.source.asc()).all():
        sources.append({"source": row.source, "status": row.status,
                        "consecutive_failures": row.consecutive_failures,
                        "last_success_at": row.last_success_at.isoformat() if row.last_success_at else None,
                        "last_error": row.last_error,
                        "last_results": row.last_results})
    new_today = db.query(Prospect).filter(Prospect.created_at >= today).count()
    threshold = int(settings_service.get_setting(db, "min_qualification_score") or 75)
    best = (db.query(OpportunityScore.prospect_id, func.max(OpportunityScore.total).label("best"))
            .group_by(OpportunityScore.prospect_id).subquery())
    high_potential = db.query(func.count()).select_from(best).filter(best.c.best >= threshold).scalar() or 0
    contacted = db.query(Prospect).filter(Prospect.status.in_(
        ["contacted", "reply_received", "interested", "proposal_requested",
         "proposal_prepared", "negotiating", "won"])).count()
    top_countries = [{"name": name or "(unknown)", "count": count} for name, count in
                     db.query(Prospect.country, func.count(Prospect.id)).group_by(Prospect.country)
                     .order_by(func.count(Prospect.id).desc()).limit(6).all()]
    top_industries = [{"name": name or "(unknown)", "count": count} for name, count in
                      db.query(Prospect.industry, func.count(Prospect.id)).group_by(Prospect.industry)
                      .order_by(func.count(Prospect.id).desc()).limit(6).all()]
    contacts = db.query(Prospect).filter((Prospect.email != "") | (Prospect.phone != "")).count()
    without_site = db.query(Prospect).filter((Prospect.website == "") | (Prospect.website.is_(None))).count()
    return {
        "engine": {
            "running": bool(_thread and _thread.is_alive()),
            "enabled": enabled(db),
            "lease": lease_holder(db),
            "last_cycle_at": state.last_cycle_at.isoformat() if state and state.last_cycle_at else None,
            "next_cycle_at": state.next_cycle_at.isoformat() if state and state.next_cycle_at else None,
        },
        "queue": {"queued": queued, "running": running, "done": done, "failed": failed},
        "cooldown": _source_in_cooldown(db),
        "last_run": None if last_run is None else {
            "id": last_run.id, "started_at": last_run.started_at.isoformat() if last_run.started_at else None,
            "finished_at": last_run.finished_at.isoformat() if last_run.finished_at else None,
            "candidates_found": last_run.candidates_found, "prospects_created": last_run.prospects_created,
            "duplicates_skipped": last_run.duplicates_skipped, "errors": last_run.errors,
            "note": last_run.note,
        },
        "totals": {
            "prospects": db.query(Prospect).count(),
            "new_today": new_today,
            "contacts_found": contacts,
            "without_website": without_site,
            "countries": db.query(Prospect.country).filter(Prospect.country != "").distinct().count(),
            "high_potential": int(high_potential),
            "contacted": contacted,
            "score_threshold": threshold,
        },
        "top_countries": top_countries,
        "top_industries": top_industries,
        "latest_prospects": [{
            "id": p.id, "business_name": p.business_name, "industry": p.industry,
            "country": p.country, "city": p.city, "website": p.website or "",
            "email": p.email or "", "phone": p.phone or "",
            "verification_status": p.verification_status,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        } for p in db.query(Prospect).order_by(Prospect.id.desc()).limit(8).all()],
        "sources": sources,
        "markets": markets(db),
        "industries": industries(db),
        "checked_at": now.isoformat(),
    }


def source_rows(db: Session) -> list[SourceState]:
    return db.query(SourceState).order_by(SourceState.source.asc()).all()


def activity(db: Session, limit: int = 20) -> list[dict]:
    rows = db.query(DiscoveryJob).order_by(DiscoveryJob.id.desc()).limit(limit).all()
    return [{
        "id": r.id, "city": r.city, "country": r.country, "industry": r.industry, "source": r.source,
        "status": r.status, "attempts": r.attempts,
        "candidates_found": r.candidates_found, "prospects_created": r.prospects_created,
        "duplicates_skipped": r.duplicates_skipped, "last_error": r.last_error,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "next_attempt_at": r.next_attempt_at.isoformat() if r.next_attempt_at else None,
    } for r in rows]


# --------------------------------------------------------------------------- #
# Loop
# --------------------------------------------------------------------------- #
def _interval_seconds(db: Session) -> int:
    base = int(settings_service.get_setting(db, "discovery_interval_seconds") or 45)
    if settings_service.get_setting(db, "discovery_low_resource") == "true":
        base = max(base, 120)
    return max(10, min(base, 3600))


def _source_in_cooldown(db: Session) -> str:
    """Skip work while a source is known-down, instead of burning job attempts."""
    state = db.query(SourceState).filter_by(source="openstreetmap").first()
    if state and (state.consecutive_failures or 0) >= 3 and state.last_error_at:
        remaining = timedelta(minutes=5) - (_now() - state.last_error_at)
        if remaining > timedelta(0):
            return f"Source cooling down after repeated failures ({int(remaining.total_seconds())}s left)."
    return ""


def run_once(db: Session, force_seed: bool = False) -> dict | None:
    """Execute exactly one queued job (used by the loop and by 'Run now')."""
    recover_stale_jobs(db)
    seed_jobs(db, force=force_seed)
    if _source_in_cooldown(db):
        return None
    job = claim_next_job(db)
    if job is None:
        return None
    return execute_job(db, job)


def _loop() -> None:
    log.info("Autonomous discovery engine started (owner=%s)", _owner())
    while not _stop.is_set():
        db = None
        try:
            from app.database import SessionLocal
            db = SessionLocal()
            if not enabled(db) or settings_service.get_setting(db, "discovery_paused") == "true":
                _stop.wait(20)
                continue
            if not acquire_lease(db):
                # Another process owns the engine; stay quiet and re-check soon.
                log.info("Discovery lease held by %s — waiting", lease_holder(db)["owner"])
                _stop.wait(10)
                continue
            state = db.get(EngineState, 1)
            outcome = run_once(db)
            state = db.get(EngineState, 1) or state
            if state:
                state.last_cycle_at = _now()
                state.next_cycle_at = _now() + timedelta(seconds=_interval_seconds(db))
                db.commit()
            wait = _interval_seconds(db) if outcome else 20
            if outcome:
                log.info("Discovery outcome: %s", outcome)
            _stop.wait(wait)
        except Exception:  # noqa: BLE001 - the engine must survive any single failure
            log.exception("Discovery engine iteration failed")
            _stop.wait(30)
        finally:
            if db is not None:
                db.close()
    log.info("Autonomous discovery engine stopped")


def start_engine() -> bool:
    """Start the background thread once. Safe to call from app startup."""
    global _thread
    if _thread and _thread.is_alive():
        return False
    _stop.clear()
    _thread = threading.Thread(target=_loop, daemon=True, name="clienthunter-discovery")
    _thread.start()
    return True


def stop_engine(timeout: float = 5.0) -> None:
    """Stop the thread and hand the lease back so a restart can take over at once."""
    _stop.set()
    if _thread and _thread.is_alive():
        _thread.join(timeout=timeout)
    try:
        from app.database import SessionLocal
        db = SessionLocal()
        try:
            release_lease(db)
        finally:
            db.close()
    except Exception:  # noqa: BLE001 - shutdown must never raise
        log.exception("Could not release the discovery lease")


def engine_thread_alive() -> bool:
    return bool(_thread and _thread.is_alive())
