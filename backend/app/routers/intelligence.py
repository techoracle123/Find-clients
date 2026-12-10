"""Intelligence: research reports, evidence, manual observations."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import IntelligenceAnalystAgent
from app.database import get_db
from app.models import Evidence, ResearchReport

router = APIRouter(tags=["intelligence"])


@router.post("/prospects/{pid}/research")
def research(pid: int, db: Session = Depends(get_db)):
    agent = IntelligenceAnalystAgent(db)
    try:
        return agent.investigate(pid)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/intelligence/reports")
def list_reports(db: Session = Depends(get_db)):
    rows = db.query(ResearchReport).order_by(ResearchReport.id.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "summary": r.summary,
             "recommended_service": r.recommended_service, "confidence": r.confidence,
             "findings": r.findings, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in rows]


@router.get("/intelligence/evidence")
def list_evidence(db: Session = Depends(get_db)):
    rows = db.query(Evidence).order_by(Evidence.id.desc()).limit(200).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "finding": r.finding,
             "confidence": r.confidence, "source_url": r.source_url,
             "impact": r.impact, "recommendation": r.recommendation} for r in rows]


@router.post("/prospects/{pid}/observations")
def add_observation(pid: int, finding: str, confidence: str = "inferred",
                    impact: str = "", recommendation: str = "", db: Session = Depends(get_db)):
    if confidence not in ("verified", "inferred", "unknown"):
        raise HTTPException(400, "confidence must be verified|inferred|unknown")
    e = Evidence(prospect_id=pid, finding=finding, confidence=confidence,
                 impact=impact, recommendation=recommendation, category="manual")
    db.add(e); db.commit(); db.refresh(e)
    return {"id": e.id, "finding": e.finding, "confidence": e.confidence}
