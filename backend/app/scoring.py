"""Explainable 0–100 scoring. A score is prioritisation, not a prediction of a sale.

Weights (max): digital need 25, commercial suitability 20, activity 15,
service compatibility 15, buying signals 10, contact accessibility 10,
evidence reliability 5. Total 100.
Bands: 80–100 Hot, 60–79 High, 40–59 Medium, 20–39 Low, 0–19 Very Low.
"""
from dataclasses import dataclass

WEIGHTS = {
    "digital_need": 25,
    "commercial_suitability": 20,
    "activity": 15,
    "service_compatibility": 15,
    "buying_signals": 10,
    "contact_accessibility": 10,
    "evidence_reliability": 5,
}


@dataclass
class ScoreFactor:
    factor: str
    weight_max: int
    points: int
    explanation: str
    evidence_refs: list[str]


def band_for(score: int) -> str:
    if score >= 80:
        return "hot"
    if score >= 60:
        return "high"
    if score >= 40:
        return "medium"
    if score >= 20:
        return "low"
    return "very_low"


def compute_score(signals: dict) -> tuple[int, str, list[ScoreFactor]]:
    """signals keys (all optional, missing = unknown, scored conservatively):
    has_website, website_quality ('good'|'basic'|'poor'|'none'), has_mobile_meta,
    has_contact_form, has_booking, business_name, description, industry, location,
    public_email, public_phone, has_official_profile, evidence_count,
    verified_field_count, last_activity_days (int|None), buying_signal (bool),
    service_fit ('strong'|'partial'|'weak'|'unknown'), commercial_fit ('strong'|'partial'|'weak'|'unknown')
    """
    factors: list[ScoreFactor] = []

    # Digital need (25) — missing evidence is "unknown", not "no website"
    wq = signals.get("website_quality")
    if wq == "none":
        pts, exp = 25, "No website observed — highest digital need."
    elif wq == "poor":
        pts, exp = 20, "Website present but poor quality (missing mobile/contact basics)."
    elif wq == "basic":
        pts, exp = 12, "Basic website present; gaps remain."
    elif wq == "good":
        pts, exp = 5, "Good website observed; lower digital need."
    else:
        pts, exp = 10, "Website status unknown — conservative partial credit."
    if signals.get("has_contact_form") and wq not in (None, "none"):
        pts = max(0, pts - 3)
        exp += " Contact/enquiry form present (−3)."
    factors.append(ScoreFactor("digital_need", 25, pts, exp, []))

    # Commercial suitability (20)
    cf = signals.get("commercial_fit", "unknown")
    if cf == "strong":
        pts, exp = 20, "Clear commercial business with description and location."
    elif cf == "partial":
        pts, exp = 12, "Partial commercial evidence."
    elif cf == "weak":
        pts, exp = 5, "Weak commercial evidence."
    else:
        pts, exp = 8, "Commercial fit unknown — conservative partial credit."
    factors.append(ScoreFactor("commercial_suitability", 20, pts, exp, []))

    # Activity (15)
    days = signals.get("last_activity_days")
    if days is None:
        pts, exp = 5, "Activity unknown."
    elif days <= 30:
        pts, exp = 15, f"Active within {days} days."
    elif days <= 90:
        pts, exp = 11, f"Active within {days} days."
    elif days <= 365:
        pts, exp = 6, f"Last activity {days} days ago."
    else:
        pts, exp = 2, f"Stale activity ({days} days)."
    factors.append(ScoreFactor("activity", 15, pts, exp, []))

    # Service compatibility (15)
    sf = signals.get("service_fit", "unknown")
    if sf == "strong":
        pts, exp = 15, "Strong fit for owner's digital services."
    elif sf == "partial":
        pts, exp = 9, "Partial service fit."
    elif sf == "weak":
        pts, exp = 3, "Weak service fit."
    else:
        pts, exp = 6, "Service fit unknown."
    factors.append(ScoreFactor("service_compatibility", 15, pts, exp, []))

    # Buying signals (10)
    if signals.get("buying_signal"):
        pts, exp = 10, "Explicit buying signal observed (e.g. request for digital services)."
    else:
        pts, exp = 0, "No buying signal observed."
    factors.append(ScoreFactor("buying_signals", 10, pts, exp, []))

    # Contact accessibility (10)
    pts = 0
    parts = []
    if signals.get("public_email"):
        pts += 5
        parts.append("public email")
    if signals.get("public_phone"):
        pts += 3
        parts.append("public phone")
    if signals.get("has_official_profile"):
        pts += 2
        parts.append("official profile")
    exp = ("Contact channels: " + ", ".join(parts) + ".") if parts else "No public contact channel observed."
    factors.append(ScoreFactor("contact_accessibility", 10, pts, exp, []))

    # Evidence reliability (5)
    ec = int(signals.get("evidence_count") or 0)
    vc = int(signals.get("verified_field_count") or 0)
    if ec >= 3 and vc >= 3:
        pts, exp = 5, f"{ec} evidence items, {vc} verified fields."
    elif ec >= 1:
        pts, exp = 3, f"{ec} evidence item(s), {vc} verified field(s)."
    else:
        pts, exp = 0, "No evidence recorded."
    factors.append(ScoreFactor("evidence_reliability", 5, pts, exp, []))

    total = sum(f.points for f in factors)
    total = max(0, min(100, total))
    return total, band_for(total), factors


def recommend_services(signals: dict, owner_services: str = "") -> list[str]:
    recs: list[str] = []
    wq = signals.get("website_quality", "none")
    if wq == "none":
        recs.append("New website design & build")
    elif wq in ("poor", "basic"):
        recs.append("Website redesign / rebuild")
    if not signals.get("has_mobile_meta") and wq != "none":
        recs.append("Mobile-responsive optimisation")
    if not signals.get("has_contact_form"):
        recs.append("Enquiry / booking flow implementation")
    if not signals.get("public_email"):
        recs.append("Business email setup")
    if signals.get("buying_signal"):
        recs.append("Respond to stated digital-services request")
    if not recs:
        recs.append("SEO & performance audit")
    return recs[:5]
