"""Agent 4 — OUTREACH PREPARATION. Drafts personalised messages from real
research evidence. NEVER sends anything. Opted-out prospects are suppressed."""
from sqlalchemy.orm import Session
from app.agents.base import Agent
from app.models import OutreachDraft, Prospect

CHANNELS = ["email", "linkedin", "whatsapp", "instagram", "followup", "video_script", "audit"]


def _top_finding(prospect) -> str:
    verified = [e for e in prospect.evidence if e.confidence == "verified"]
    if verified:
        return verified[0].finding
    if prospect.evidence:
        return prospect.evidence[0].finding
    return "your current online presence"


def _service(prospect) -> str:
    if prospect.reports:
        return prospect.reports[-1].recommended_service or "a modern business website"
    return "a modern business website"


def build_draft(prospect, channel: str, style: str) -> tuple[str, str]:
    name = prospect.business_name
    finding = _top_finding(prospect)
    service = _service(prospect)
    who = prospect.contact_name or "the team"
    tone = {
        "professional": "I hope you are well.",
        "friendly": "Hope you are doing well!",
        "direct": "I will keep this brief.",
        "consultative": "I have been reviewing how businesses like yours attract customers online.",
        "partnership": "I work with agencies and businesses on the technical side of digital projects.",
    }.get(style, "I hope you are well.")

    if channel == "email":
        subject = f"A quick idea for {name}'s online presence"
        body = (f"Dear {who},\n\n{tone}\n\n"
                f"I recently looked at {name}'s online presence and noticed: {finding}\n\n"
                f"I build {service} for businesses in {prospect.industry or 'your industry'}. "
                f"Rather than a generic pitch, I would be happy to show you a short demonstration "
                f"concept tailored to {name} — no obligation.\n\n"
                f"Would a brief call this week be useful?\n\n"
                f"Best regards,\n[Your name]\n[Your business]")
        return subject, body
    if channel == "linkedin":
        return "", (f"Hi {who} — {tone} I came across {name} and noticed {finding} "
                    f"I help businesses with {service}. Happy to share a tailored demo concept "
                    f"if useful. — [Your name]")
    if channel == "whatsapp":
        return "", (f"Hello {who}, this is [Your name]. {tone} I noticed {finding} "
                    f"with {name}. I build {service} and can share a short demo concept. "
                    f"Would you like me to send it over?")
    if channel == "instagram":
        return "", (f"Hi {who} 👋 {tone} Love what {name} is doing. Noticed {finding} — "
                    f"I build {service} and could share a quick concept. Interested?")
    if channel == "followup":
        return f"Following up — {name}", (
            f"Hi {who},\n\nJust following up on my earlier message about {name}. "
            f"The key point: {finding}\n\nI can share a tailored demonstration of {service} "
            f"whenever it suits you. No pressure either way.\n\nBest regards,\n[Your name]")
    if channel == "video_script":
        return "Video script", (
            f"[30-second script for {name}]\n"
            f"0-5s: 'Hi, I was looking at {name} online and spotted something worth fixing.'\n"
            f"5-15s: 'I noticed {finding}'\n"
            f"15-25s: 'I build {service}. Here is a quick concept I put together for you.'\n"
            f"25-30s: 'If it is useful, I would love 10 minutes to walk you through it.'")
    if channel == "audit":
        items = "\n".join(f"- {e.finding} (source: {e.source_url})" for e in prospect.evidence[:8]) or \
                "- No research evidence recorded yet. Run research first."
        return f"Website audit summary — {name}", (
            f"Website audit summary for {name}\n\nVerified observations:\n{items}\n\n"
            f"Recommended next step: {service}.")
    return "", ""


class OutreachAgent(Agent):
    name = "outreach"
    system_prompt = "You write short, honest, personalised outreach drafts. You never send messages."

    def execute(self, db: Session, prospect: Prospect, channels=None, styles=None) -> dict:
        if prospect.opted_out or prospect.status == "opted_out":
            return {"status": "uncertain",
                    "summary": f"Outreach suppressed for {prospect.business_name}: prospect opted out."}
        channels = channels or ["email", "linkedin", "whatsapp"]
        styles = styles or ["professional"]
        created = []
        for channel in channels:
            if channel not in CHANNELS:
                continue
            for style in styles:
                subject, body = build_draft(prospect, channel, style)
                draft = OutreachDraft(prospect_id=prospect.id, channel=channel, style=style,
                                      subject=subject, body=body, status="draft")
                db.add(draft)
                created.append(draft.id)
        if prospect.status in ("qualified", "researching"):
            prospect.status = "outreach_prepared"
        db.commit()
        return {"status": "completed",
                "summary": f"Prepared {len(created)} outreach draft(s) for {prospect.business_name} "
                           f"(channels: {', '.join(channels)}). All drafts await owner review — nothing was sent.",
                "draft_ids": created}
