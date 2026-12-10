"""Agent 3 — OPPORTUNITY SCORER. Deterministic 0-100 scoring with a full
explanation. A score is a prioritisation estimate, never proof of intent."""
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.models import OpportunityScore, Prospect

WEIGHTS = {
    "digital_problem": 25, "business_activity": 20, "commercial_fit": 20,
    "decision_maker_access": 15, "service_fit": 10, "buying_signals": 10,
}


def priority_for(total: float) -> str:
    if total >= 80:
        return "high"
    if total >= 60:
        return "medium"
    if total >= 40:
        return "low"
    return "deprioritise"


class ScorerAgent(Agent):
    name = "scorer"
    system_prompt = "You score business opportunities 0-100 and explain every point."

    def execute(self, db: Session, prospect: Prospect) -> dict:
        ev = prospect.evidence
        cats = {e.category for e in ev}
        verified = [e for e in ev if e.confidence == "verified"]
        reasons = []

        digital_problem = 0
        if "website_status" in cats and any("could not be reached" in e.finding or "HTTP" in e.finding for e in ev):
            digital_problem = 25; reasons.append("Website unreachable/broken (+25).")
        elif "mobile" in cats or "enquiry_process" in cats or "seo" in cats:
            digital_problem = 18; reasons.append("Observable website weakness found (+18).")
        elif ev:
            digital_problem = 8; reasons.append("Website exists; limited weakness evidence (+8).")
        else:
            reasons.append("No research evidence yet (+0).")

        activity = 0
        if prospect.website or prospect.source_url:
            activity += 10; reasons.append("Public web presence on record (+10).")
        if any(e.category == "social_presence" and "detected" in e.finding for e in ev):
            activity += 10; reasons.append("Active social presence detected (+10).")
        elif prospect.notes or prospect.opportunity_hypothesis:
            activity += 5; reasons.append("Business activity noted by owner (+5).")

        commercial = 0
        if prospect.industry.strip():
            commercial += 10; reasons.append("Industry recorded (+10).")
        if prospect.country.strip() and prospect.city.strip():
            commercial += 5; reasons.append("Specific market identified (+5).")
        if prospect.opportunity_hypothesis.strip():
            commercial += 5; reasons.append("Owner hypothesis recorded (+5).")

        access = 0
        if prospect.contact_email.strip() or prospect.contact_phone.strip():
            access = 15; reasons.append("Direct contact details on record (+15).")
        elif prospect.contact_name.strip() or prospect.contact_role.strip():
            access = 8; reasons.append("Named contact/role on record (+8).")
        elif prospect.website:
            access = 5; reasons.append("Contact likely via website (+5).")

        service_fit = 10 if prospect.industry.strip() else 0
        if service_fit:
            reasons.append("Industry maps to offered services (+10).")

        signals = 0
        tags = (prospect.tags or "").lower()
        if any(t in tags for t in ("expansion", "launch", "hiring", "request", "buying")):
            signals = 10; reasons.append("Buying-signal tag present (+10).")
        elif prospect.opportunity_hypothesis.strip():
            signals = 5; reasons.append("Opportunity hypothesis suggests a signal (+5).")

        breakdown = {
            "digital_problem": digital_problem, "business_activity": activity,
            "commercial_fit": commercial, "decision_maker_access": access,
            "service_fit": service_fit, "buying_signals": signals,
        }
        total = float(sum(breakdown.values()))
        priority = priority_for(total)
        explanation = (" ".join(reasons) +
                       f" Total {total:.0f}/100 ({priority} priority). "
                       "This is a prioritisation estimate, not proof the business can afford "
                       "or wants these services.")
        score = OpportunityScore(prospect_id=prospect.id, total=total, breakdown=breakdown,
                                 explanation=explanation, priority=priority)
        db.add(score)
        if priority in ("high", "medium") and prospect.status in ("new", "researching"):
            prospect.status = "qualified"
        db.commit()
        return {"status": "completed",
                "summary": f"{prospect.business_name} scored {total:.0f}/100 ({priority}). "
                           f"Verified evidence items: {len(verified)}.",
                "total": total, "breakdown": breakdown, "priority": priority}
