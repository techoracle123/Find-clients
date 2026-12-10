"""Follow-up tracker + conversation recording + revenue."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import FollowUpAgent
from app.database import get_db, utcnow
from app.models import Conversation, FollowUp, Prospect, Revenue
from app.schemas import ConversationCreate, FollowUpCreate, RevenueCreate

router = APIRouter(tags=["followups"])


@router.get("/followups")
def list_followups(db: Session = Depends(get_db)):
    rows = db.query(FollowUp).order_by(FollowUp.due_date.asc()).limit(200).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "title": r.title,
             "due_date": r.due_date.isoformat() if r.due_date else None,
             "status": r.status, "notes": r.notes} for r in rows]


@router.post("/prospects/{pid}/followup")
def schedule(pid: int, payload: FollowUpCreate, db: Session = Depends(get_db)):
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    fu = FollowUp(prospect_id=pid, title=payload.title, due_date=payload.due_date or utcnow(), notes=payload.notes)
    db.add(fu); db.commit(); db.refresh(fu)
    return {"id": fu.id, "due_date": fu.due_date.isoformat()}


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
