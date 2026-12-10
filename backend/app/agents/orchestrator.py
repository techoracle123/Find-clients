"""Orchestrator — runs the full acquisition workflow for one prospect:
Hunter -> Analyst -> Scorer -> Outreach -> Demo (optional) -> Follow-up."""
from sqlalchemy.orm import Session
from app.agents.analyst import AnalystAgent
from app.agents.demo import DemoAgent
from app.agents.followup import FollowUpAgent
from app.agents.hunter import HunterAgent
from app.agents.outreach import OutreachAgent
from app.agents.scorer import ScorerAgent
from app.models import Prospect


def run_pipeline(db: Session, prospect_id: str, include_demo: bool = False,
                 channels: list[str] | None = None) -> dict:
    prospect = db.get(Prospect, prospect_id)
    if not prospect:
        return {"status": "failed", "summary": "Prospect not found.", "steps": []}
    steps = []
    steps.append(HunterAgent().run(db, prospect))
    steps.append(AnalystAgent().run(db, prospect))
    steps.append(ScorerAgent().run(db, prospect))
    if prospect.opted_out:
        steps.append({"agent": "outreach", "status": "uncertain",
                      "summary": "Outreach skipped: prospect opted out."})
    else:
        steps.append(OutreachAgent().run(db, prospect, channels=channels))
    if include_demo:
        steps.append(DemoAgent().run(db, prospect))
    steps.append(FollowUpAgent().run(db, prospect, create_task=True))
    failed = [s for s in steps if s.get("status") == "failed"]
    return {"status": "failed" if failed else "completed",
            "summary": f"Pipeline for {prospect.business_name}: "
                       f"{len(steps)} step(s), {len(failed)} failed.",
            "steps": steps}
