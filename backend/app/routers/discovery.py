"""Discovery engine: URL research, manual add, buying signals, daily report."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import HunterAgent
from app.database import get_db
from app.models import BuyingSignal, FollowUp, OpportunityScore, Prospect
from app.schemas import DiscoveryRequest
from app.services import discovery_engine, settings_service
from app.services.osm_discovery import discover_osm

router = APIRouter(tags=["discovery"])


@router.post("/discovery/run")
def run_discovery(payload: DiscoveryRequest, db: Session = Depends(get_db)):
    """Discover from supplied URLs (permitted sources only — no scraping, no fabrication).

    Search-engine/directory scraping is intentionally NOT implemented because it
    typically violates source terms. Use manual URLs, CSV import, or the Hunter
    with owner-supplied links. This limitation is reported honestly.
    """
    if not payload.urls:
        return {
            "created": [], "skipped": [],
            "notice": ("No URLs supplied. CLIENTHUNTER does not scrape Google Maps/search engines "
                       "(terms + anti-bot restrictions). Add prospects manually, import CSV, "
                       "or supply public business URLs to research."),
        }
    hunter = HunterAgent(db)
    return hunter.discover_from_urls(payload.urls, payload.country, payload.city, payload.industry)


@router.post("/discovery/openstreetmap")
def discover_from_openstreetmap(payload: DiscoveryRequest):
    """Search a public community map dataset; returns candidate businesses with attribution."""
    try:
        return discover_osm(payload.city, payload.country, payload.industry, payload.radius_m, payload.limit)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.get("/discovery/status")
def discovery_status(db: Session = Depends(get_db)):
    """Live engine state: queue depth, source health, totals, next cycle."""
    return discovery_engine.status(db)


@router.get("/discovery/activity")
def discovery_activity(limit: int = 20, db: Session = Depends(get_db)):
    return discovery_engine.activity(db, limit=max(1, min(limit, 100)))


@router.post("/discovery/pause")
def pause_discovery(db: Session = Depends(get_db)):
    settings_service.set_setting(db, "discovery_paused", "true")
    return {"paused": True, "note": "Discovery is paused. The engine keeps running and resumes when you press Resume."}


@router.post("/discovery/resume")
def resume_discovery(db: Session = Depends(get_db)):
    settings_service.set_setting(db, "discovery_paused", "false")
    settings_service.set_setting(db, "discovery_enabled", "true")
    return {"paused": False, "note": "Discovery resumed. New jobs will be queued and run in the background."}


@router.post("/discovery/seed")
def seed_discovery(db: Session = Depends(get_db)):
    added = discovery_engine.seed_jobs(db, force=False)
    return {"queued": added, "status": discovery_engine.status(db)["queue"]}


@router.post("/discovery/run-now")
def run_discovery_now(db: Session = Depends(get_db)):
    """Execute one queued job immediately instead of waiting for the scheduler."""
    outcome = discovery_engine.run_once(db, force_seed=False)
    if outcome is None:
        return {"ran": False, "note": "No queued job was eligible; the engine will queue more on its next tick.",
                "status": discovery_engine.status(db)["queue"]}
    return {"ran": True, **outcome}


@router.get("/discovery/sources")
def sources(db: Session = Depends(get_db)):

    health = {row.source: row for row in discovery_engine.source_rows(db)}
    osm = health.get("openstreetmap")
    return [
        {"id": "openstreetmap", "name": "OpenStreetMap local business candidates",
         "status": "available" if (osm and osm.status == "ok") or osm is None else osm.status,
         "last_success_at": osm.last_success_at.isoformat() if osm and osm.last_success_at else None,
         "last_error": osm.last_error if osm else "",
         "note": "Uses Nominatim + Overpass with mirror failover, rate limits and OSM attribution. Community data can be incomplete; all leads require verification."},
        {"id": "manual_url", "name": "Manual public business URL", "status": "connected", "note": "Owner supplies a public website URL; system researches it."},
        {"id": "csv_import", "name": "CSV import", "status": "connected", "note": "Import owner-collected business lists."},
        {"id": "manual_entry", "name": "Manual prospect entry", "status": "connected", "note": "Add businesses found by the owner."},
        {"id": "search_engines", "name": "Search engines / Google Maps", "status": "not_connected", "note": "Not implemented: scraping violates source terms and triggers anti-bot blocks. Use manual URLs instead."},
        {"id": "directories", "name": "Public directories", "status": "not_connected", "note": "Requires per-directory permitted API/scraping rules. Add a source adapter when a permitted source is chosen."},
        {"id": "job_boards", "name": "Job boards / public requests", "status": "not_connected", "note": "Record buying signals manually via /api/signals."},
    ]


@router.post("/signals")
def add_signal(prospect_id: int, signal_type: str, description: str, source_url: str = "",
               db: Session = Depends(get_db)):
    s = BuyingSignal(prospect_id=prospect_id or None, signal_type=signal_type,
                     description=description, source_url=source_url)
    db.add(s); db.commit(); db.refresh(s)
    return {"id": s.id, "signal_type": s.signal_type, "description": s.description}


@router.get("/signals")
def list_signals(db: Session = Depends(get_db)):
    rows = db.query(BuyingSignal).order_by(BuyingSignal.id.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "signal_type": r.signal_type,
             "description": r.description, "source_url": r.source_url,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.get("/daily-report")
def daily_report(db: Session = Depends(get_db)):
    from datetime import timedelta
    from app.database import utcnow
    cutoff = utcnow() - timedelta(days=1)
    new = db.query(Prospect).filter(Prospect.created_at >= cutoff).count()
    top = (db.query(OpportunityScore).order_by(OpportunityScore.total.desc()).limit(5).all())
    due = db.query(FollowUp).filter(FollowUp.status == "pending", FollowUp.due_date <= utcnow()).count()
    signals = db.query(BuyingSignal).filter(BuyingSignal.created_at >= cutoff).count()
    needs_research = db.query(Prospect).filter(Prospect.status.in_(["new"])).count()
    return {
        "new_opportunities_24h": new,
        "new_buying_signals_24h": signals,
        "needs_investigation": needs_research,
        "followups_due": due,
        "strongest_prospects": [
            {"prospect_id": s.prospect_id, "score": s.total, "priority": s.priority} for s in top
        ],
        "note": "Report contains only real database records. No invented findings.",
    }
