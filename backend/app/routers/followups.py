"""Follow-up tracker + conversation recording + revenue."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import FollowUpAgent
from app.database import get_db, utcnow
from datetime import datetime, timezone
from app.models import Conversation, FollowUp, OutreachDraft, Prospect, Revenue
from app.schemas import ConversationCreate, FollowUpCreate, RevenueCreate

router = APIRouter(tags=["followups"])


@router.get("/followups")
def list_followups(db: Session = Depends(get_db)):
    rows = db.query(FollowUp).order_by(FollowUp.due_date.asc()).limit(200).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "title": r.title,
             "due_date": r.due_date.isoformat() if r.due_date else None,
             "status": r.status, "notes": r.notes,
             "overdue": bool(r.status == "pending" and r.due_date
                                and r.due_date < datetime.now(timezone.utc).replace(tzinfo=None)),
             "business_name": (db.get(Prospect, r.prospect_id).business_name if db.get(Prospect, r.prospect_id) else "")}
            for r in rows]


@router.post("/prospects/{pid}/followup")
def schedule(pid: int, payload: FollowUpCreate, db: Session = Depends(get_db)):
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    fu = FollowUp(prospect_id=pid, title=payload.title, due_date=payload.due_date or utcnow(), notes=payload.notes)
    db.add(fu); db.commit(); db.refresh(fu)
    return {"id": fu.id, "due_date": fu.due_date.isoformat()}


@router.post("/followups/{fid}/prepare-draft")
def prepare_draft(fid: int, db: Session = Depends(get_db)):
    """Prepare the follow-up message for a due task (draft only — owner sends it)."""
    from app.services.operations import prepare_followup_draft
    task = db.get(FollowUp, fid)
    if not task:
        raise HTTPException(404, "Follow-up not found.")
    try:
        draft = prepare_followup_draft(db, task)
    except ValueError as exc:
        task.status = "cancelled"
        db.commit()
        raise HTTPException(409, f"Follow-up cancelled: {exc}") from exc
    db.commit()
    if not draft:
        existing = (db.query(OutreachDraft)
                    .filter_by(prospect_id=task.prospect_id, style="automated_followup")
                    .order_by(OutreachDraft.id.desc()).first())
        if not existing:
            raise HTTPException(409, "No confirmed initial send yet, so no follow-up message was prepared.")
        return {"draft_id": existing.id, "subject": existing.subject, "body": existing.body,
                "created": False, "note": "Existing follow-up draft returned."}
    return {"draft_id": draft.id, "subject": draft.subject, "body": draft.body,
            "created": True, "note": "Follow-up draft prepared for your review."}


@router.patch("/followups/{fid}")
def update_followup(fid: int, status: str, db: Session = Depends(get_db)):
    f = db.get(FollowUp, fid)
    if not f:
        raise HTTPException(404, "Follow-up not found.")
    f.status = status
    db.commit()
    return {"id": f.id, "status": f.status}


@router.post("/prospects/{pid}/conversation")
def record_conversation(pid: int, payload: ConversationCreate, db: Session = Depends(get_db)):
    """Record a reply and auto-classify it (Follow-up Agent)."""
    agent = FollowUpAgent(db)
    if payload.direction == "inbound":
        return agent.classify_reply(pid, payload.message)
    c = Conversation(prospect_id=pid, channel=payload.channel, direction="outbound",
                     message=payload.message, classification="outbound_recorded")
    db.add(c); db.commit()
    return {"id": c.id, "classification": c.classification}


@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db)):
    rows = db.query(Conversation).order_by(Conversation.id.desc()).limit(200).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "channel": r.channel, "direction": r.direction,
             "message": r.message, "classification": r.classification,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.post("/revenue")
def add_revenue(payload: RevenueCreate, db: Session = Depends(get_db)):
    r = Revenue(prospect_id=payload.prospect_id, amount=payload.amount,
                currency=payload.currency, description=payload.description)
    db.add(r)
    if payload.prospect_id:
        p = db.get(Prospect, payload.prospect_id)
        if p:
            p.status = "won"
    db.commit(); db.refresh(r)
    return {"id": r.id, "amount": r.amount, "currency": r.currency}
