"""Proposal generation + PDF export."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.agents.agents import ProposalAgent
from app.database import get_db
from app.models import Proposal
from app.schemas import ProposalRequest
from app.services.proposal_pdf import proposal_pdf_bytes

router = APIRouter(tags=["proposals"])


@router.post("/prospects/{pid}/proposal")
def prepare(pid: int, payload: ProposalRequest, db: Session = Depends(get_db)):
    agent = ProposalAgent(db)
    try:
        return agent.prepare(pid, payload.currency, payload.estimate_low, payload.estimate_high, payload.requirements)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/proposals")
def list_proposals(db: Session = Depends(get_db)):
    rows = db.query(Proposal).order_by(Proposal.id.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "title": r.title, "content": r.content,
             "currency": r.currency, "estimate_low": r.estimate_low, "estimate_high": r.estimate_high,
             "status": r.status, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in rows]


@router.get("/proposals/{pid}/pdf")
def proposal_pdf(pid: int, db: Session = Depends(get_db)):
    p = db.get(Proposal, pid)
    if not p:
        raise HTTPException(404, "Proposal not found.")
    data = proposal_pdf_bytes(p)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=proposal-{pid}.pdf"})
