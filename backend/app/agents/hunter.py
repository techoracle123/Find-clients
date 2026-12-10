"""Agent 1 — HUNTER. Validates a discovered prospect and records its
discovery evidence. Never fabricates businesses: it only assesses records
the owner supplied or that were created from a researched URL."""
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.models import Prospect


class HunterAgent(Agent):
    name = "hunter"
    system_prompt = (
        "You validate business discovery records. You never invent businesses, "
        "websites, or contact details. You flag records that need verification."
    )

    def execute(self, db: Session, prospect: Prospect) -> dict:
        issues = []
        if not prospect.business_name.strip():
            issues.append("Missing business name.")
        if not prospect.industry.strip():
            issues.append("Industry not recorded — needed for service matching.")
        if not prospect.website.strip() and not prospect.source_url.strip():
            issues.append("No website or source URL — verify the business exists.")
        if not prospect.source.strip():
            issues.append("Discovery source not recorded.")
        if prospect.opted_out:
            issues.append("Prospect has opted out — suppress from outreach.")
        if issues:
            prospect.verification_status = "unverified"
            return {"status": "uncertain",
                    "summary": f"Hunter flagged {prospect.business_name}: " + " ".join(issues),
                    "issues": issues}
        if prospect.verification_status == "unverified":
            prospect.verification_status = "partially_verified"
        db.commit()
        return {"status": "completed",
                "summary": f"Hunter validated discovery record for {prospect.business_name} "
                           f"({prospect.industry or 'industry unknown'}, source: {prospect.source}).",
                "issues": []}
