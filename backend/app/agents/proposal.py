"""Agent 6 — PROPOSAL SPECIALIST. Builds a proposal skeleton from verified
research. Prices are estimates the owner must confirm — never invented
' agreed' prices."""
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.models import Proposal, Prospect


class ProposalAgent(Agent):
    name = "proposal"
    system_prompt = "You draft professional proposals from verified requirements only."

    def execute(self, db: Session, prospect: Prospect, currency: str = "NGN", amount: float = 0.0) -> dict:
        report = prospect.reports[-1] if prospect.reports else None
        service = report.recommended_service if report else "Professional business website"
        weaknesses = "; ".join(report.weaknesses[:3]) if report and report.weaknesses else "online presence gaps identified in research"
        proposal = Proposal(
            prospect_id=prospect.id,
            title=f"Proposal: {service} for {prospect.business_name}",
            currency=currency, amount=amount,
            timeline="To be confirmed with client (estimate only).",
            challenge=f"Research identified: {weaknesses}.",
            solution=f"Design and build: {service}.",
            scope=f"Discovery, design, development, testing and handover of {service}.",
            deliverables="Responsive website/application, admin handover, basic training, launch support.",
            stages="1) Discovery 2) Design 3) Build 4) Test 5) Launch",
            payment_milestones="To be agreed with client before work begins.",
            maintenance="Optional monthly maintenance — to be quoted separately.",
            assumptions="Client provides accurate content, branding and access. Estimates only — no price is agreed until both parties confirm in writing.",
            exclusions="Domain/hosting fees, third-party licences, paid advertising, content writing beyond agreed pages.",
            next_steps="Owner reviews this draft, confirms pricing, then sends it personally to the prospect.",
            status="draft",
        )
        db.add(proposal)
        db.commit()
        return {"status": "completed",
                "summary": f"Proposal draft created for {prospect.business_name} ({service}). "
                           "Amount is an owner-confirmed estimate, not an agreed price.",
                "proposal_id": proposal.id}
