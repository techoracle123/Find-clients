"""Opportunity scoring endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import OpportunityScorerAgent
from app.database import get_db
from app.models import OpportunityScore

router = APIRouter(tags=["scoring"])


@router.post("/prospects/{pid}/score")
def score(pid: int, db: Session = Depends(get_db)):
    agent = OpportunityScorerAgent(db)
    try:
        return agent.score(pid)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/scoring")
def list_scores(db: Session = Depends(get_db)):
    rows = db.query(OpportunityScore).order_by(OpportunityScore.total.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "total": r.total,
             "breakdown": r.breakdown, "explanation": r.explanation, "priority": r.priority,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]
