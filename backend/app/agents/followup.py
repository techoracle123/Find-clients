"""Agent 7 — FOLLOW-UP INTELLIGENCE. Recommends next actions from pipeline
status. Never sends anything; opted-out prospects are always suppressed."""
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.models import FollowUp, Prospect

RECOMMENDATIONS = {
    "new": "Run research (Intelligence Analyst) to verify the opportunity.",
    "researching": "Score the opportunity, then prepare outreach drafts.",
    "qualified": "Prepare personalised outreach drafts for owner review.",
    "outreach_prepared": "Owner reviews drafts and contacts the prospect personally.",
    "contacted_by_owner": "Record the reply; prepare a follow-up draft if no response in 3 days.",
    "reply_received": "Draft a response for owner approval; identify missing requirements.",
    "interested": "Prepare a proposal draft and schedule a follow-up task.",
    "proposal_requested": "Prepare the proposal; schedule a follow-up task.",
    "proposal_prepared": "Owner sends proposal personally; schedule a follow-up task.",
    "negotiating": "Owner handles negotiation; schedule a follow-up task.",
    "not_interested": "Record the reason; deprioritise.",
    "won": "Record revenue and close the opportunity.",
    "lost": "Record the reason for future prioritisation feedback.",
    "opted_out": "Suppress all outreach. Do not contact again.",
}


class FollowUpAgent(Agent):
    name = "followup"
    system_prompt = "You recommend follow-up actions based on pipeline status. You never send messages."

    def execute(self, db: Session, prospect: Prospect, create_task: bool = False) -> dict:
        rec = RECOMMENDATIONS.get(prospect.status, "Review the prospect record.")
        task_id = None
        if create_task and prospect.status not in ("opted_out", "won", "lost", "not_interested"):
            task = FollowUp(prospect_id=prospect.id, title=f"Follow up: {prospect.business_name}",
                            due_date=datetime.now(timezone.utc) + timedelta(days=3),
                            notes=rec, status="pending")
            db.add(task)
            db.commit()
            task_id = task.id
        return {"status": "completed",
                "summary": f"Follow-up recommendation for {prospect.business_name} "
                           f"(status: {prospect.status}): {rec}",
                "recommendation": rec, "task_id": task_id}
