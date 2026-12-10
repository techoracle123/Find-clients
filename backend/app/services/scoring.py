"""Opportunity scoring (0-100) — deterministic, explainable, evidence-based."""
from app.models import Prospect, ResearchReport


def score_prospect(prospect: Prospect, report: ResearchReport | None) -> dict:
    breakdown = {}
    reasons = []

    # 1. Identifiable digital problem (25)
    problem = 0
    findings = (report.findings if report else []) or []
    verified_problems = [f for f in findings if f.get("confidence") == "verified"]
    if not prospect.website:
        problem = 22
        reasons.append("No website recorded (+22 digital problem).")
    elif report and not report.website_analysis.get("reachable", True):
        problem = 20
        reasons.append("Website unreachable during research (+20).")
    elif len(verified_problems) >= 2:
        problem = 18
        reasons.append(f"{len(verified_problems)} verified website issues found (+18).")
    elif len(verified_problems) == 1:
        problem = 12
        reasons.append("1 verified website issue found (+12).")
    elif report:
        problem = 5
        reasons.append("No strong digital problem verified yet (+5).")
    else:
        problem = 0
        reasons.append("Not researched yet — no digital problem evidence (0).")
    breakdown["digital_problem"] = problem

    # 2. Business activity (20)
    activity = 0
    if prospect.description and len(prospect.description) > 40:
        activity += 10
        reasons.append("Business description present (+10 activity).")
    if prospect.website and report and report.website_analysis.get("reachable"):
        activity += 5
        reasons.append("Live website indicates active business (+5).")
    if prospect.social_links:
        activity += 5
        reasons.append("Social presence recorded (+5).")
    if activity == 0:
        reasons.append("Little activity evidence yet (0).")
    breakdown["business_activity"] = min(activity, 20)

    # 3. Commercial fit (20)
    fit = 10
    if prospect.industry:
        fit += 5
        reasons.append(f"Industry recorded: {prospect.industry} (+5 commercial fit).")
    if prospect.country:
        fit += 5
        reasons.append(f"Market recorded: {prospect.country} (+5).")
    breakdown["commercial_fit"] = min(fit, 20)

    # 4. Decision-maker accessibility (15)
    access = 0
    if prospect.email:
        access += 6
        reasons.append("Public business email available (+6 access).")
    if prospect.phone:
        access += 4
        reasons.append("Public phone available (+4).")
    if prospect.decision_maker_role:
        access += 5
        reasons.append(f"Decision-maker role identified: {prospect.decision_maker_role} (+5).")
    if access == 0:
        reasons.append("No public contact route recorded yet (0 access).")
    breakdown["decision_maker_access"] = min(access, 15)

    # 5. Service fit (10)
    service_fit = 5
    if report and report.recommended_service:
        service_fit = 9
        reasons.append(f"Recommended service: {report.recommended_service} (+9 service fit).")
    elif prospect.opportunity_hypothesis:
        service_fit = 7
        reasons.append("Opportunity hypothesis recorded (+7 service fit).")
    breakdown["service_fit"] = service_fit

    # 6. Buying signals (10)
    signals = 0
    if prospect.opportunity_hypothesis and any(k in prospect.opportunity_hypothesis.lower() for k in ["expansion", "launch", "hiring", "request", "new"]):
        signals = 8
        reasons.append("Buying-signal language in hypothesis (+8).")
    elif prospect.tags and any("signal" in t.lower() for t in prospect.tags):
        signals = 6
        reasons.append("Buying-signal tag present (+6).")
    else:
        reasons.append("No buying signal recorded yet (0).")
    breakdown["buying_signals"] = signals

    total = sum(breakdown.values())
    priority = "high" if total >= 80 else "medium" if total >= 60 else "low" if total >= 40 else "deprioritise"
    explanation = (
        "Score is a prioritisation estimate, NOT proof the business can afford or wants services. "
        + " ".join(reasons)
    )
    return {"total": total, "breakdown": breakdown, "explanation": explanation, "priority": priority}
