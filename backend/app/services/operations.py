"""One bounded, restart-safe autonomous operations cycle."""
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import CommunicationLog, Conversation, FollowUp, OpportunityScore, OutreachDraft, Prospect, ResearchReport
from app.services import settings_service

log = logging.getLogger(__name__)


def execute_cycle(db: Session, limit: int = 5) -> dict:
    settings = settings_service.get_all(db)
    if settings.get("emergency_stop") == "true":
        return {"cycle": "halted", "reason": "Emergency stop is active."}
    limit = max(1, min(int(limit), 20))
    from app.services import gmail_oauth
    inbox_result = None
    if settings.get("automation_enabled") == "true" and settings.get("gmail_connected") == "true" and gmail_oauth.TOKEN_PATH.exists():
        try:
            from app.services.gmail_inbox import sync_inbox
            inbox_result = sync_inbox(db, max_results=25)
        except Exception as exc:
            log.warning("Scheduled Gmail sync failed: %s", exc)
            inbox_result = {"errors": 1, "error": str(exc)[:200]}

    from app.agents.agents import Orchestrator
    orch = Orchestrator(db)
    prospects = db.query(Prospect).filter(Prospect.status == "new").order_by(Prospect.id.asc()).limit(limit).all()
    processed, sends = [], []
    for prospect in prospects:
        try:
            outcome = orch.full_workflow(prospect.id)
            score = int(outcome.get("score", {}).get("total", 0))
            entry = {"prospect_id": prospect.id, "score": score, "outreach_prepared": bool(outcome.get("outreach", {}).get("draft_id"))}
            processed.append(entry)
            if settings.get("autonomy_mode") == "autopilot" and settings.get("automation_enabled") == "true":
                threshold = int(settings.get("min_qualification_score", "75"))
                if score >= threshold:
                    draft = (db.query(OutreachDraft).filter_by(prospect_id=prospect.id, channel="email", status="draft")
                             .order_by(OutreachDraft.id.desc()).first())
                    if draft:
                        from app.routers.autonomous import send_draft
                        try:
                            sends.append({"prospect_id": prospect.id, **send_draft(draft.id, db)})
                        except Exception as exc:
                            sends.append({"prospect_id": prospect.id, "sent": False, "reason": getattr(exc, "detail", str(exc))[:240]})
        except Exception as exc:
            log.exception("Autonomous workflow failed for prospect %s", prospect.id)
            processed.append({"prospect_id": prospect.id, "error": str(exc)[:240]})

    # Follow-up drafts are generated only for a prospect with a confirmed initial
    # send and no inbound reply. In approval mode they remain drafts; autopilot
    # sends only through the same independent policy gate as initial outreach.
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    due_tasks = (db.query(FollowUp).filter(FollowUp.status == "pending", FollowUp.due_date <= now)
                 .order_by(FollowUp.due_date.asc()).limit(20).all())
    followups_created = 0
    for task in due_tasks:
        try:
            draft = prepare_followup_draft(db, task, settings)
        except ValueError as exc:
            task.status = "cancelled"
            log.info("Follow-up %s cancelled: %s", task.id, exc)
            continue
        if not draft:
            continue
        followups_created += 1
        if settings.get("autonomy_mode") == "autopilot" and settings.get("automation_enabled") == "true":
            db.flush()
            from app.routers.autonomous import send_draft
            try:
                sends.append({"prospect_id": task.prospect_id, **send_draft(draft.id, db)})
            except Exception as exc:
                sends.append({"prospect_id": task.prospect_id, "sent": False, "followup": True,
                              "reason": getattr(exc, "detail", str(exc))[:240]})
    db.commit()
    return {"cycle": "complete", "processed": processed, "followup_drafts_created": followups_created, "send_attempts": sends,
            "inbox_sync": inbox_result,
            "note": "Only records created by the workflow are reported. Any send must pass the independent policy gate and Gmail provider confirmation."}

def prepare_followup_draft(db: Session, task: FollowUp, settings: dict | None = None) -> OutreachDraft | None:
    """Return (creating if needed) the follow-up draft for one due task.

    Returns ``None`` when a draft already exists (nothing new was created) or the
    prospect is not eligible yet. Raises ``ValueError`` when the task must be
    cancelled: prospect deleted, inbound reply received, pipeline moved on, or no
    confirmed initial send. Never sends anything by itself.
    """
    settings = settings or settings_service.get_all(db)
    # Only no-response chase tasks are automated. Owner reminders such as
    # "Review reply and response draft" must stay pending until the owner acts.
    if not (task.title or "").lower().startswith("follow up"):
        return None
    prospect = db.get(Prospect, task.prospect_id)
    if not prospect:
        raise ValueError("prospect no longer exists")
    inbound = db.query(Conversation).filter_by(prospect_id=prospect.id, direction="inbound").first()
    if inbound:
        raise ValueError("an inbound reply ended the sequence")
    if prospect.status in ("interested", "reply_received", "not_interested", "opted_out", "won", "lost"):
        raise ValueError(f"prospect status is {prospect.status}")
    previous = db.query(CommunicationLog).filter_by(prospect_id=prospect.id, status="sent").first()
    if not previous or prospect.status != "contacted":
        return None  # not contacted yet — keep the task pending rather than creating noise
    exists = (db.query(OutreachDraft)
              .filter(OutreachDraft.prospect_id == prospect.id,
                      OutreachDraft.style == "automated_followup",
                      OutreachDraft.status.in_(["draft", "approved"]))
              .first())
    if exists:
        return None
    report = db.query(ResearchReport).filter_by(prospect_id=prospect.id).order_by(ResearchReport.id.desc()).first()
    service = report.recommended_service if report else "the digital solution we discussed"
    draft = OutreachDraft(prospect_id=prospect.id, channel="email", style="automated_followup",
                          subject="A brief follow-up", status="draft",
                          body=(f"Hello {prospect.business_name} team,\n\n"
                                f"I’m following up once on my earlier email about {service}. "
                                "If this isn’t relevant, just let me know and I won’t follow up further.\n\n"
                                "Best regards,\n[Your name]"))
    db.add(draft)
    task.notes = (task.notes or "") + ("\n" if task.notes else "") + f"Follow-up draft #{draft.id} prepared for owner review."
    return draft
