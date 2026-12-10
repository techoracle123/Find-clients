"""Agent 2 — INTELLIGENCE ANALYST. Turns website evidence into a research
report, separating verified facts from hypotheses."""
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.agents.ollama_client import generate
from app.models import Evidence, Prospect, ResearchReport
from app.research.website import analyse_website

INDUSTRY_SERVICE = {
    "real estate": "Property listing platform with search, filters and enquiry capture",
    "school": "School website with admissions portal and online application forms",
    "hotel": "Hotel website with room listings and online reservation system",
    "hospitality": "Hotel website with room listings and online reservation system",
    "logistics": "Shipment tracking dashboard and customer portal",
    "healthcare": "Clinic website with appointment booking (privacy-compliant)",
    "retail": "E-commerce storefront with catalogue, cart and checkout",
    "agency": "White-label development partnership — client portal and project dashboard",
    "marketing": "White-label development partnership — client portal and project dashboard",
    "consultancy": "Professional website with appointment booking and client onboarding portal",
    "construction": "Company website with project portfolio and quote-request workflow",
    "training": "Training institute website with course listings and online enrolment",
}


def recommend_service(industry: str, evidence: list[dict]) -> str:
    ind = (industry or "").lower()
    for key, service in INDUSTRY_SERVICE.items():
        if key in ind:
            return service
    cats = {e["category"] for e in evidence}
    if "booking_process" in cats:
        return "Online booking/reservation system"
    if "enquiry_process" in cats:
        return "Business website with enquiry forms and lead notifications"
    if "mobile" in cats or "seo" in cats:
        return "Modern mobile-first business website"
    return "Professional business website"


class AnalystAgent(Agent):
    name = "analyst"
    system_prompt = (
        "You are a business intelligence analyst. You only state facts supported "
        "by the evidence provided. You label anything unconfirmed as a hypothesis."
    )

    def execute(self, db: Session, prospect: Prospect) -> dict:
        url = prospect.website or prospect.source_url
        result = analyse_website(url) if url else {
            "ok": False, "evidence": [], "facts": {},
            "error": "No website URL on record — research limited to supplied fields.",
        }
        # Persist evidence (replace previous website evidence for this prospect)
        db.query(Evidence).filter(Evidence.prospect_id == prospect.id).delete()
        for ev in result["evidence"]:
            db.add(Evidence(prospect_id=prospect.id, **ev))
        db.commit()

        evidence = result["evidence"]
        facts = result["facts"]
        service = recommend_service(prospect.industry, evidence)
        weaknesses = [e["finding"] for e in evidence if e["category"] in
                      ("mobile", "seo", "enquiry_process", "security", "contact_access",
                       "accessibility", "content", "website_status")]

        summary = (
            f"{prospect.business_name} ({prospect.industry or 'industry not recorded'}"
            f"{', ' + prospect.city if prospect.city else ''}"
            f"{', ' + prospect.country if prospect.country else ''}). "
            f"Website research {'succeeded' if result['ok'] else 'could not be completed'}"
            f"{': ' + result['error'] if result['error'] else ''} "
            f"{len(evidence)} evidence item(s) recorded. "
            f"Recommended service: {service}."
        )
        # Optional LLM enrichment — never required, never trusted over evidence.
        llm = generate(self.system_prompt,
                       f"Business: {prospect.business_name}\nIndustry: {prospect.industry}\n"
                       f"Evidence: {[e['finding'] for e in evidence][:8]}\n"
                       "Write a 2-sentence approach strategy. Facts only.")
        report = ResearchReport(
            prospect_id=prospect.id,
            summary=summary,
            business_description=f"{prospect.business_name} — {prospect.industry or 'industry unknown'}"
                                 f"{' in ' + prospect.city if prospect.city else ''}"
                                 f"{' , ' + prospect.country if prospect.country else ''}. "
                                 f"Source: {prospect.source}.",
            target_customers="To be confirmed from business website/content (hypothesis).",
            digital_infrastructure=(
                f"Website: {facts.get('final_url', url or 'none recorded')}; "
                f"title: {facts.get('title', '—')}; forms: {facts.get('form_count', '—')}; "
                f"social links: {len(facts.get('social_links', []))}."
            ),
            weaknesses=weaknesses,
            recommended_service=service,
            decision_maker_role=prospect.contact_role or "Business owner / marketing lead (to confirm)",
            approach_strategy=(llm.strip() if llm else
                               f"Lead with the strongest verified finding, propose {service}, "
                               "and offer a demonstration concept before discussing price."),
            raw={"facts": facts, "research_ok": result["ok"], "error": result["error"]},
        )
        db.add(report)
        prospect.last_researched_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        if prospect.status == "new":
            prospect.status = "researching"
        db.commit()
        status = "completed" if result["ok"] else "uncertain"
        return {"status": status, "summary": summary, "report_id": report.id,
                "evidence_count": len(evidence), "recommended_service": service}
