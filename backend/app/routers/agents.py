"""Agent orchestration endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import Orchestrator
from app.database import get_db
from app.schemas import AgentRunRequest

router = APIRouter(tags=["agents"])


@router.post("/agents/run")
def run_agent(payload: AgentRunRequest, db: Session = Depends(get_db)):
    orch = Orchestrator(db)
    wf = payload.workflow
    pid = payload.prospect_id
    try:
        if wf == "full":
            if not pid:
                raise HTTPException(400, "prospect_id required for full workflow.")
            return {"workflow": "full", "steps": orch.full_workflow(pid)}
        if wf == "analyst":
            return orch.analyst.investigate(pid)
        if wf == "scorer":
            return orch.scorer.score(pid)
        if wf == "outreach":
            return orch.outreach.prepare(pid, "email", "professional")
        if wf == "demo":
            return orch.demo.build(pid, "website")
        if wf == "proposal":
            return orch.proposal.prepare(pid)
        if wf == "followup":
            return orch.followup.schedule(pid)
        raise HTTPException(400, f"Unknown workflow: {wf}")
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/agents")
def list_agents():
    return [
        {"id": "hunter", "name": "Hunter", "role": "Discovers businesses from permitted sources."},
        {"id": "intelligence_analyst", "name": "Intelligence Analyst", "role": "Investigates digital presence with evidence."},
        {"id": "opportunity_scorer", "name": "Opportunity Scorer", "role": "Scores prospects 0-100 with explanation."},
        {"id": "outreach_specialist", "name": "Outreach Specialist", "role": "Prepares personalised drafts (never sends)."},
        {"id": "demo_builder", "name": "Demo Builder", "role": "Generates previewable demo projects."},
        {"id": "proposal_specialist", "name": "Proposal Specialist", "role": "Prepares structured proposals + PDF."},
        {"id": "followup_manager", "name": "Follow-up Manager", "role": "Tracks pipeline, classifies replies, schedules follow-ups."},
    ]
