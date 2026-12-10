"""The seven specialised CLIENTHUNTER AI agents.

Each agent performs a REAL task against the database. Ollama (when available)
enhances text; deterministic fallback logic guarantees the system works offline.
No agent invents facts — uncertainty is returned explicitly.
"""
import json
import logging
from datetime import datetime, timedelta, timezone

from app.agents.base import BaseAgent
from app.database import utcnow
from app.models import (
    BuyingSignal, Demo, Evidence, FollowUp, OpportunityScore,
    OutreachDraft, Proposal, ResearchReport,
)
from app.services import research as research_svc
from app.services import scoring as scoring_svc
from app.services import settings_service

log = logging.getLogger(__name__)


def _get_prospect(db, prospect_id):
    from app.models import Prospect
    p = db.get(Prospect, prospect_id)
    if not p:
        raise ValueError(f"Prospect {prospect_id} not found.")
    return p


def _latest_report(db, prospect_id):
    return (db.query(ResearchReport)
            .filter(ResearchReport.prospect_id == prospect_id)
            .order_by(ResearchReport.id.desc()).first())


def _recommend_service(industry: str, analysis: dict) -> str:
    ind = (industry or "").lower()
    if "real estate" in ind or "property" in ind:
        return "Property listing platform with search & enquiry forms"
    if "school" in ind or "education" in ind or "training" in ind:
        return "School website with online admissions portal"
    if "hotel" in ind or "hospitality" in ind:
        return "Hotel website with booking/reservation system"
    if "logistics" in ind or "transport" in ind:
        return "Shipment tracking dashboard & customer portal"
    if "agency" in ind or "marketing" in ind or "creative" in ind:
        return "White-label development partnership (client portals & websites)"
    if "health" in ind or "clinic" in ind:
        return "Clinic website with appointment booking (privacy-compliant)"
    if "retail" in ind or "shop" in ind:
        return "E-commerce-ready business website with catalogue"
    if "construction" in ind:
        return "Construction company website with project portfolio & quote requests"
    if not analysis.get("reachable", True) or not analysis.get("url"):
        return "Professional business website (none/unreachable currently)"
    if analysis.get("forms", 0) == 0:
        return "Website redesign with enquiry/booking workflow"
    return "Website optimisation & workflow automation review"


class HunterAgent(BaseAgent):
    """Discovers businesses from supplied URLs / manual entries (no fabrication)."""
    name = "hunter"
    system_prompt = "You are the Hunter agent. You only report businesses with a real source. Never invent businesses."

    def discover_from_urls(self, urls: list[str], country="", city="", industry="") -> dict:
        def _run():
            created, skipped = [], []
            for url in urls:
                url = url.strip()
                if not url:
                    continue
                # Duplicate detection by website
                existing = self.db.query(_get_prospect.__globals__["Prospect"]).filter_by(website=url).first() if False else None
                from app.models import Prospect
                existing = self.db.query(Prospect).filter(Prospect.website == url).first()
                if existing:
                    skipped.append({"url": url, "reason": f"Duplicate of prospect #{existing.id}"})
                    continue
                analysis = research_svc.analyse_website(url)
                name = analysis.get("title") or url
                p = Prospect(
                    business_name=name[:300], industry=industry, country=country, city=city,
                    website=url, source="url_research", source_url=url,
                    discovery_method="website_url", verification_status="partially_verified",
                    opportunity_hypothesis="Discovered via website URL research — requires qualification.",
                )
                self.db.add(p)
                self.db.flush()
                created.append({"id": p.id, "business_name": p.business_name, "url": url})
            self.db.commit()
            return {"created": created, "skipped": skipped}
        return self.run(None, f"Discover from {len(urls)} URLs", _run)


class IntelligenceAnalystAgent(BaseAgent):
    """Investigates a prospect's digital presence with evidence."""
    name = "intelligence_analyst"
    system_prompt = "You are the Intelligence Analyst. Separate verified facts from hypotheses. Never invent findings."

    def investigate(self, prospect_id: int) -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            p.status = "researching"
            analysis = research_svc.analyse_website(p.website)
            findings = analysis.get("findings", [])
            # Add inferred/unknown context findings
            if p.description:
                findings.append({"finding": f"Business description on record: {p.description[:200]}",
                                 "confidence": "inferred", "evidence": "Prospect record",
                                 "impact": "Context for service recommendation.", "recommendation": "Confirm services with owner."})
            else:
                findings.append({"finding": "No business description recorded",
                                 "confidence": "unknown", "evidence": "Empty description field",
                                 "impact": "Harder to tailor outreach.", "recommendation": "Add description from public sources."})
            recommended = _recommend_service(p.industry, analysis)
            verified = sum(1 for f in findings if f.get("confidence") == "verified")
            confidence = "high" if verified >= 2 else "medium" if verified == 1 else "low"
            summary = (f"Investigated {p.business_name} ({p.industry or 'industry unknown'}, "
                       f"{p.city or p.country or 'location unknown'}). Website reachable: "
                       f"{analysis.get('reachable')}. {verified} verified finding(s). "
                       f"Recommended service: {recommended}.")
            report = ResearchReport(
                prospect_id=p.id, summary=summary, findings=findings,
                website_analysis=analysis, recommended_service=recommended, confidence=confidence,
            )
            self.db.add(report)
            for f in findings:
                self.db.add(Evidence(
                    prospect_id=p.id, finding=f.get("finding", ""), evidence_text=f.get("evidence", ""),
                    source_url=p.website, confidence=f.get("confidence", "unknown"),
                    impact=f.get("impact", ""), recommendation=f.get("recommendation", ""),
                    category="website",
                ))
            # Public contacts from analysis
            contacts = research_svc.extract_public_contacts(analysis)
            # Only capture contact channels directly linked from the official website;
            # never guess addresses. Owner verification remains required before sending.
            if not p.email and contacts.get("public_emails"):
                p.email = contacts["public_emails"][0]
            if not p.phone and contacts.get("public_phones"):
                p.phone = contacts["public_phones"][0]
            if contacts["social_links"] and not p.social_links:
                p.social_links = {"social": contacts["social_links"]}
            p.last_researched_at = utcnow()
            p.verification_status = "partially_verified" if analysis.get("reachable") else "unverified"
            self.db.commit()
            return {"report_id": report.id, "summary": summary, "recommended_service": recommended,
                    "confidence": confidence, "findings": len(findings)}
        return self.run(prospect_id, f"Investigate prospect {prospect_id}", _run)


class OpportunityScorerAgent(BaseAgent):
    """Scores prospects 0-100 with full explanation."""
    name = "opportunity_scorer"
    system_prompt = "You are the Opportunity Scorer. Explain every score. A score is not proof of purchasing intent."

    def score(self, prospect_id: int) -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            report = _latest_report(self.db, prospect_id)
            result = scoring_svc.score_prospect(p, report)
            s = OpportunityScore(prospect_id=p.id, total=result["total"],
                                 breakdown=result["breakdown"], explanation=result["explanation"],
                                 priority=result["priority"])
            self.db.add(s)
            if result["total"] >= 60 and p.status in ("new", "researching"):
                p.status = "qualified"
            self.db.commit()
            return {"score_id": s.id, **result}
        return self.run(prospect_id, f"Score prospect {prospect_id}", _run)


class OutreachAgent(BaseAgent):
    """Prepares personalised drafts. NEVER sends. Respects opt-outs."""
    name = "outreach_specialist"
    system_prompt = "You are the Outreach Specialist. Write natural, personalised messages using only verified observations. Never fabricate."

    def prepare(self, prospect_id: int, channel="email", style="professional") -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            if settings_service.is_suppressed(self.db, p):
                raise ValueError("Prospect is opted out / suppressed — outreach preparation blocked.")
            report = _latest_report(self.db, prospect_id)
            service = report.recommended_service if report else (p.opportunity_hypothesis or "digital solutions")
            verified_findings = [f.get("finding", "") for f in (report.findings if report and report.findings else [])
                                 if f.get("confidence") == "verified"]
            top_finding = verified_findings[0] if verified_findings else ""
            subject, body = self._compose(p, service, top_finding, channel, style)
            # Local model is a writing assistant only; only observations explicitly
            # labelled verified are passed as evidence, and drafts always require review.
            if channel in ("email", "linkedin", "whatsapp", "instagram"):
                ai_draft = self.ai_json(
                    "Return JSON with string keys subject and body. Write a concise, natural, non-deceptive outreach draft. "
                    "Use only the supplied business record and VERIFIED observations. Never claim a meeting, personal visit, relationship, result, testimonial, price, deadline, or fact that is not explicitly supplied. "
                    "If verified observations are empty, do not imply that you audited or found a problem; ask a neutral question. The service is only a proposal, not an existing agreement. Do not send anything."
                    f"\nProspect data: {json.dumps({'business_name': p.business_name, 'industry': p.industry, 'city': p.city, 'country': p.country, 'website': p.website, 'proposed_service': service, 'verified_observations': verified_findings, 'requested_channel': channel, 'style': style}, ensure_ascii=False)}"
                )
                if ai_draft and isinstance(ai_draft.get("body"), str) and 20 <= len(ai_draft["body"]) <= 5000:
                    subject = str(ai_draft.get("subject") or subject)[:500]
                    body = ai_draft["body"].strip()
            draft = OutreachDraft(prospect_id=p.id, channel=channel, style=style,
                                  subject=subject, body=body, status="draft")
            self.db.add(draft)
            if p.status in ("new", "researching", "qualified"):
                p.status = "outreach_prepared"
            self.db.commit()
            return {"draft_id": draft.id, "subject": subject, "body": body}
        return self.run(prospect_id, f"Prepare {channel} draft for prospect {prospect_id}", _run)

    def _compose(self, p, service, finding, channel, style):
        name = p.business_name
        loc = p.city or p.country or "your area"
        obs = f" I noticed {finding[0].lower() + finding[1:]}." if finding else ""
        if channel == "email":
            subject = f"Quick idea for {name}'s online presence"
            body = (
                f"Hello {name} team,\n\n"
                f"I build websites and software tools for businesses. "
                f"I’m reaching out to ask whether a {service} is relevant to your current priorities.{obs}\n\n"
                f"Would you be open to a short conversation about what would be most useful? No obligation — I can share a brief concept first.\n\n"
                f"Best regards,\n[Your name]\n"
                f"(Draft prepared by CLIENTHUNTER AI — review before sending. Based only on public information.)"
            )
            return subject, body
        if channel == "linkedin":
            return "", (f"Hi {name} team — I build digital solutions such as {service}. "
                        f"Would this be relevant to any current priorities?{obs} "
                        f"Happy to share an independent concept if useful.")
        if channel == "whatsapp":
            return "", (f"Hello {name} team, I build digital solutions such as {service}. "
                        f"Would this be relevant to your current priorities?{obs} "
                        f"If this is not relevant, please let me know and I will not follow up.")
        if channel == "instagram":
            return "", (f"Hi {name} team! I build digital solutions such as {service}. "
                        f"Would it be useful to share an independent concept?{obs} "
                        f"If not, no problem — I will not follow up.")
        if channel == "video_script":
            return "60-second video script", (
                f"[0-10s] Hi, I'm [Your name]. I help {p.industry or 'businesses'} in {loc} grow online.\n"
                f"[10-30s] I’m reaching out to ask about your priorities. {finding or 'I do not yet know whether a specific digital improvement is needed.'}\n"
                f"[30-50s] If useful, I can prepare an independent {service} concept for discussion.\n"
                f"[50-60s] I'd love to show you a free concept. Would you be open to a 10-minute chat?")
        if channel == "audit":
            return f"Website audit summary — {name}", (
                f"Website audit summary for {name} (based on public website review):\n"
                f"- Finding: {finding or 'No verified finding is available; further manual review is needed.'}\n"
                f"- Recommended service: {service}\n"
                f"- Next step: short call to confirm priorities.\n"
                f"This is an independent summary, not affiliated with {name}.")
        # follow-up
        return "Following up — quick idea for your business", (
            f"Hello {name} team,\n\nJust following up on my earlier note about a {service}. "
            f"Happy to share a short concept if useful — no pressure at all.\n\nBest regards,\n[Your name]")


class DemoBuilderAgent(BaseAgent):
    """Generates a real, previewable static demo project per prospect."""
    name = "demo_builder"
    system_prompt = "You are the Demo Builder. Generate original concepts. Never copy copyrighted content or impersonate the prospect."

    def build(self, prospect_id: int, demo_type="website") -> dict:
        def _run():
            from app.services import demo_gen
            p = _get_prospect(self.db, prospect_id)
            report = _latest_report(self.db, prospect_id)
            service = report.recommended_service if report else "Business website"
            demo = demo_gen.generate_demo(p, service, demo_type)
            self.db.add(demo)
            self.db.commit()
            return {"demo_id": demo.id, "title": demo.title, "path": demo.path, "preview": f"/demos/{demo.path}/index.html"}
        return self.run(prospect_id, f"Build demo for prospect {prospect_id}", _run)


class ProposalAgent(BaseAgent):
    """Prepares a structured proposal from verified requirements."""
    name = "proposal_specialist"
    system_prompt = "You are the Proposal Specialist. Mark estimates as estimates. Never invent agreed prices."

    def prepare(self, prospect_id: int, currency="NGN", estimate_low=0, estimate_high=0, requirements="") -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            report = _latest_report(self.db, prospect_id)
            service = report.recommended_service if report else "Digital solution"
            content = {
                "client": p.business_name, "industry": p.industry, "location": f"{p.city}, {p.country}",
                "challenge": (report.summary if report else "Requirements to be confirmed with client."),
                "solution": service,
                "scope": ["Discovery & requirements confirmation", "Design & development", "Testing & launch support"],
                "deliverables": [service, "Mobile-responsive design", "Contact/enquiry workflow"],
                "stages": ["1. Confirm requirements", "2. Design concept", "3. Build", "4. Review & launch"],
                "timeline": "To be confirmed after requirements call (estimate only).",
                "pricing_note": "All figures are ESTIMATES pending confirmed requirements. No price is agreed until a written agreement is signed.",
                "assumptions": ["Client provides accurate business information and assets.", "Content is original or licensed."],
                "exclusions": ["Ongoing hosting/domain fees unless stated.", "Third-party subscriptions."],
                "maintenance": "Optional monthly maintenance available on request.",
                "next_steps": ["Short requirements call", "Approve concept", "Agree scope & price in writing"],
                "requirements_input": requirements,
            }
            prop = Proposal(prospect_id=p.id, title=f"Proposal — {service} for {p.business_name}",
                            content=content, currency=currency,
                            estimate_low=estimate_low, estimate_high=estimate_high, status="draft")
            self.db.add(prop)
            if p.status in ("interested", "proposal_requested", "contacted", "reply_received"):
                p.status = "proposal_prepared"
            self.db.commit()
            return {"proposal_id": prop.id, "title": prop.title}
        return self.run(prospect_id, f"Prepare proposal for prospect {prospect_id}", _run)


class FollowUpAgent(BaseAgent):
    """Tracks pipeline, schedules follow-ups, classifies replies. Never sends."""
    name = "followup_manager"
    system_prompt = "You are the Follow-up Manager. Recommend next actions. Never send messages automatically."

    def classify_reply(self, prospect_id: int, message: str) -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            m = message.lower()
            if any(k in m for k in ["stop", "unsubscribe", "don't contact", "do not contact", "remove me"]):
                cls = "opt_out"
                p.status = "opted_out"
                from app.models import Suppression
                if p.email:
                    self.db.add(Suppression(contact=p.email, reason="opt_out"))
            elif any(k in m for k in ["how much", "price", "pricing", "cost", "quote"]):
                cls, p.status = "requests_pricing", "interested"
            elif any(k in m for k in ["proposal", "send me"]):
                cls, p.status = "requests_proposal", "proposal_requested"
            elif any(k in m for k in ["demo", "show me", "example"]):
                cls, p.status = "requests_demo", "interested"
            elif any(k in m for k in ["not interested", "no thanks", "not for us"]):
                cls, p.status = "not_interested", "not_interested"
            elif any(k in m for k in ["meeting", "call", "talk", "schedule"]):
                cls, p.status = "requests_meeting", "interested"
            elif any(k in m for k in ["interested", "yes", "tell me more", "more info"]):
                cls, p.status = "interested", "interested"
            elif any(k in m for k in ["out of office", "on leave", "auto-reply"]):
                cls = "out_of_office"
            else:
                cls = "unclear"
            from app.models import Conversation, OutreachDraft
            # An inbound reply ends the current no-response reminder sequence.
            self.db.query(FollowUp).filter_by(prospect_id=p.id, status="pending").update({"status": "cancelled"})
            self.db.add(Conversation(prospect_id=p.id, channel="email", direction="inbound",
                                     message=message, classification=cls))
            # Prepare a non-committal response for human review; never auto-send a reply.
            if cls in ("interested", "requests_pricing", "requests_demo", "requests_proposal", "requests_meeting", "unclear"):
                if cls == "requests_pricing":
                    response_body = ("Thanks for asking about pricing. I’d like to understand the requirements before giving an estimate. "
                                     "Could you share the main features and any existing systems involved? Any figures would be a non-binding estimate until scope is confirmed.")
                elif cls == "requests_proposal":
                    response_body = ("Thanks for your interest. I can prepare a proposal after confirming the requirements. "
                                     "Could you share the main goals, required features, and preferred stakeholders for a short discovery discussion?")
                elif cls == "requests_demo":
                    response_body = ("Thanks for your interest. I can share an independent demonstration concept. "
                                     "Which workflow or feature would be most useful to see? The concept will not connect to your systems.")
                elif cls == "requests_meeting":
                    response_body = ("Thanks, I’d be glad to discuss this. Please suggest a couple of times and your time zone, and I’ll confirm availability personally.")
                else:
                    response_body = ("Thanks for getting back to me. I’d be happy to learn more about your priorities and share a relevant idea. "
                                     "What would be the most useful outcome for your team?")
                self.db.add(OutreachDraft(prospect_id=p.id, channel="email", style="reply",
                                          subject="Re: your reply", body=response_body,
                                          status="draft"))
                self.db.add(FollowUp(prospect_id=p.id, title="Review reply and response draft",
                                     due_date=utcnow(), notes=f"Inbound reply classified as {cls}. Review the response draft; do not send without owner approval."))
            self.db.commit()
            return {"classification": cls, "new_status": p.status, "response_draft_prepared": cls in ("interested", "requests_pricing", "requests_demo", "requests_proposal", "requests_meeting", "unclear")}
        return self.run(prospect_id, f"Classify reply for prospect {prospect_id}", _run)

    def schedule(self, prospect_id: int, days=3, title="Follow up") -> dict:
        def _run():
            p = _get_prospect(self.db, prospect_id)
            if settings_service.is_suppressed(self.db, p):
                raise ValueError("Prospect is opted out — follow-up blocked.")
            fu = FollowUp(prospect_id=p.id, title=title, due_date=utcnow() + timedelta(days=days))
            self.db.add(fu)
            self.db.commit()
            return {"followup_id": fu.id, "due_date": fu.due_date.isoformat()}
        return self.run(prospect_id, f"Schedule follow-up for prospect {prospect_id}", _run)


class Orchestrator:
    """Runs individual agents or the full acquisition workflow."""
    def __init__(self, db):
        self.db = db
        self.hunter = HunterAgent(db)
        self.analyst = IntelligenceAnalystAgent(db)
        self.scorer = OpportunityScorerAgent(db)
        self.outreach = OutreachAgent(db)
        self.demo = DemoBuilderAgent(db)
        self.proposal = ProposalAgent(db)
        self.followup = FollowUpAgent(db)

    def full_workflow(self, prospect_id: int) -> dict:
        steps = {}
        steps["investigate"] = self.analyst.investigate(prospect_id)
        steps["score"] = self.scorer.score(prospect_id)
        if steps["score"]["total"] >= 40:
            steps["outreach"] = self.outreach.prepare(prospect_id, "email", "professional")
        else:
            steps["outreach"] = {"skipped": "Score below 40 — deprioritised."}
        steps["followup"] = self.followup.schedule(prospect_id, days=3)
        return steps
