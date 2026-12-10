"""Outreach preparation centre. NEVER sends — drafts only (owner sends personally).

Autonomous sending exists only via the Gmail adapter in autonomous.py when
autopilot mode + connected account + policy checks all pass.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import OutreachAgent
from app.database import get_db
from app.models import OutreachDraft
from app.schemas import OutreachRequest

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
    return [{"id": r.id, "prospect_id": r.prospect_id, "channel": r.channel, "style": r.style,
             "subject": r.subject, "body": r.body, "status": r.status,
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
        d.status = status
    db.commit(); db.refresh(d)
    return {"id": d.id, "subject": d.subject, "body": d.body, "status": d.status}
