from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.analyst import AnalystAgent
from app.agents.demo import DemoAgent
from app.agents.followup import FollowUpAgent
from app.agents.hunter import HunterAgent
from app.agents.ollama_client import health as ollama_health
from app.agents.orchestrator import run_pipeline
from app.agents.outreach import OutreachAgent
from app.agents.proposal import ProposalAgent
from app.agents.scorer import ScorerAgent
from app.database import get_db
from app.models import AgentExecution, Prospect
from app.schemas import AgentRunRequest, DemoRequest, OutreachRequest, ResearchRequest

router = APIRouter(prefix="/api/agents", tags=["agents"])

AGENTS = {
    "hunter": HunterAgent, "analyst": AnalystAgent, "scorer": ScorerAgent,
    "outreach": OutreachAgent, "demo": DemoAgent, "proposal": ProposalAgent,
    "followup": FollowUpAgent,
}


def _get_prospect(db: Session, prospect_id: str | None) -> Prospect:
    if not prospect_id:
        raise HTTPException(400, "prospect_id is required.")
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    return p


@router.get("/ollama")
def ollama_status():
    return ollama_health()


@router.get("/executions")
def executions(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.query(AgentExecution).order_by(AgentExecution.created_at.desc()).limit(limit).all()
    return [{"id": r.id, "agent_name": r.agent_name, "prospect_id": r.prospect_id,
             "status": r.status, "input_summary": r.input_summary,
             "output_summary": r.output_summary, "error": r.error,
             "duration_ms": r.duration_ms,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.post("/run")
def run_agent(payload: AgentRunRequest, db: Session = Depends(get_db)):
    cls = AGENTS.get(payload.agent)
    if not cls:
        raise HTTPException(400, f"Unknown agent '{payload.agent}'. Known: {sorted(AGENTS)}")
    prospect = _get_prospect(db, payload.prospect_id)
    return cls().run(db, prospect)


@router.post("/pipeline/{prospect_id}")
def pipeline(prospect_id: str, include_demo: bool = False, db: Session = Depends(get_db)):
    _get_prospect(db, prospect_id)
    return run_pipeline(db, prospect_id, include_demo=include_demo)


@router.post("/research/{prospect_id}")
def research(prospect_id: str, payload: ResearchRequest = ResearchRequest(), db: Session = Depends(get_db)):
    prospect = _get_prospect(db, prospect_id)
    if payload.website:
        prospect.website = payload.website
        db.commit()
    return AnalystAgent().run(db, prospect)


@router.post("/score/{prospect_id}")
def score(prospect_id: str, db: Session = Depends(get_db)):
    return ScorerAgent().run(db, _get_prospect(db, prospect_id))


@router.post("/outreach/{prospect_id}")
def outreach(prospect_id: str, payload: OutreachRequest = OutreachRequest(), db: Session = Depends(get_db)):
    prospect = _get_prospect(db, prospect_id)
    return OutreachAgent().run(db, prospect, channels=payload.channels, styles=payload.styles)


@router.post("/demo/{prospect_id}")
def demo(prospect_id: str, payload: DemoRequest = DemoRequest(), db: Session = Depends(get_db)):
    prospect = _get_prospect(db, prospect_id)
    return DemoAgent().run(db, prospect, demo_type=payload.demo_type, title=payload.title or "")


@router.post("/proposal/{prospect_id}")
def proposal(prospect_id: str, currency: str = "NGN", amount: float = 0.0, db: Session = Depends(get_db)):
    prospect = _get_prospect(db, prospect_id)
    return ProposalAgent().run(db, prospect, currency=currency, amount=amount)


@router.post("/followup/{prospect_id}")
def followup(prospect_id: str, create_task: bool = False, db: Session = Depends(get_db)):
    prospect = _get_prospect(db, prospect_id)
    return FollowUpAgent().run(db, prospect, create_task=create_task)
