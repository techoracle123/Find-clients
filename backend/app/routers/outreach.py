"""Outreach preparation centre. NEVER sends — drafts only (owner sends personally).

Autonomous sending exists only via the Gmail adapter in autonomous.py when
autopilot mode + connected account + policy checks all pass.

``POST /outreach/{id}/record-sent`` records a send the owner performed
themselves (mail client, WhatsApp, LinkedIn, …). It creates the audit entry,
moves the prospect to "contacted" and schedules the follow-up so the manual
workflow behaves like a real pipeline.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import OutreachAgent
from app.database import get_db
from app.models import OutreachDraft, Prospect
from app.schemas import OutreachRequest
from app.services import manual_outreach

router = APIRouter(tags=["outreach"])


@router.post("/prospects/{pid}/outreach")
def prepare(pid: int, payload: OutreachRequest, db: Session = Depends(get_db)):
    agent = OutreachAgent(db)
    try:
        return agent.prepare(pid, payload.channel, payload.style)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/outreach")
def list_drafts(db: Session = Depends(get_db)):
    rows = db.query(OutreachDraft).order_by(OutreachDraft.id.desc()).limit(100).all()
    names = {}
    pids = {r.prospect_id for r in rows}
    if pids:
        for p in db.query(Prospect).filter(Prospect.id.in_(pids)).all():
            names[p.id] = (p.business_name, p.email or p.phone or "")
    return [{"id": r.id, "prospect_id": r.prospect_id, "channel": r.channel, "style": r.style,
             "subject": r.subject, "body": r.body, "status": r.status,
             "prospect_name": names.get(r.prospect_id, ("", ""))[0],
             "prospect_contact": names.get(r.prospect_id, ("", ""))[1],
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.patch("/outreach/{did}")
def update_draft(did: int, subject: str = None, body: str = None, status: str = None,
                 db: Session = Depends(get_db)):
    d = db.get(OutreachDraft, did)
    if not d:
        raise HTTPException(404, "Draft not found.")
    if subject is not None:
        d.subject = subject
    if body is not None:
        d.body = body
    if status is not None:
        if status not in ("draft", "approved", "sent", "recorded", "blocked"):
            raise HTTPException(400, "Invalid status.")
        if status == "recorded":
            # Keep the old URL working, but perform the full manual-send bookkeeping.
            db.commit()
            try:
                result = manual_outreach.record_manual_send(db, did)
            except LookupError as e:
                raise HTTPException(404, str(e))
            except ValueError as e:
                raise HTTPException(400, str(e))
            return {"id": d.id, "subject": d.subject, "body": d.body, "status": d.status, **result}
        d.status = status
    db.commit(); db.refresh(d)
    return {"id": d.id, "subject": d.subject, "body": d.body, "status": d.status}


@router.post("/outreach/{did}/record-sent")
def record_sent(did: int, note: str = "", followup_days: int = None, db: Session = Depends(get_db)):
    """Owner sent this message themselves — record it and schedule the follow-up."""
    try:
        return manual_outreach.record_manual_send(db, did, note=note, followup_days=followup_days)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
