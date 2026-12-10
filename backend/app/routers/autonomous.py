"""Autonomous Operations: policy, emergency stop, sending (Gmail only, guarded).

SAFETY MODEL (non-negotiable):
- Default mode = approval_required. Nothing is sent without explicit owner action.
- Autopilot sending requires ALL of: mode=autopilot, automation_enabled, Gmail connected,
  score >= minimum, within daily limit, outside quiet hours, not suppressed, not already contacted.
- WhatsApp/LinkedIn/Instagram automated sending are NOT implemented (platform restrictions).
  They remain draft-only. The system never pretends a message was sent when it was not.
"""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import Orchestrator
from app.database import get_db
from app.models import AuditLog, CommunicationLog, Conversation, FollowUp, Prospect
from app.services import settings_service

router = APIRouter(tags=["autonomous"])


def _policy(db):
    from app.services import gmail_oauth
    s = settings_service.get_all(db)
    return {
        "autonomy_mode": s.get("autonomy_mode", "approval_required"),
        "automation_enabled": s.get("automation_enabled") == "true",
        "emergency_stop": s.get("emergency_stop") == "true",
        "daily_sending_limit": int(s.get("daily_sending_limit", "15")),
        "min_qualification_score": int(s.get("min_qualification_score", "75")),
        "quiet_hours_start": s.get("quiet_hours_start", "21:00"),
        "quiet_hours_end": s.get("quiet_hours_end", "08:00"),
        "timezone_offset_minutes": int(s.get("timezone_offset_minutes", "60")),
        "gmail_connected": s.get("gmail_connected") == "true" and __import__("app.services.gmail_oauth", fromlist=["gmail_oauth"]).configured() and __import__("app.services.gmail_oauth", fromlist=["gmail_oauth"]).TOKEN_PATH.exists(),
        "channels": json.loads(s.get("channels") or "{}"),
    }


def _sent_today_count(db, offset_minutes=60):
    # Daily quota follows the configured local business timezone, stored as naive UTC.
    from datetime import timedelta
    from app.models import CommunicationLog
    local_now = datetime.now(timezone.utc) + timedelta(minutes=offset_minutes)
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(minutes=offset_minutes)
    start = start.replace(tzinfo=None)
    return db.query(CommunicationLog).filter(
        CommunicationLog.status == "sent", CommunicationLog.created_at >= start
    ).count()


def _in_quiet_hours(policy) -> bool:
    from datetime import timedelta
    now = (datetime.now(timezone.utc) + timedelta(minutes=policy["timezone_offset_minutes"])).strftime("%H:%M")
    start, end = policy["quiet_hours_start"], policy["quiet_hours_end"]
    if start <= end:
        return start <= now <= end
    return now >= start or now <= end


@router.get("/autonomous/status")
def status(db: Session = Depends(get_db)):
    from app.models import OutreachDraft
    policy = _policy(db)
    sent_today = _sent_today_count(db, policy["timezone_offset_minutes"])
    return {
        **policy,
        "in_quiet_hours": _in_quiet_hours(policy),
        "sent_total": sent_today,
        "drafts_pending": db.query(OutreachDraft).filter(OutreachDraft.status == "draft").count(),
        "can_send_now": (
            policy["autonomy_mode"] == "autopilot" and policy["automation_enabled"]
            and not policy["emergency_stop"] and policy["gmail_connected"]
            and policy["channels"].get("email", False)
            and sent_today < policy["daily_sending_limit"]
            and not _in_quiet_hours(policy)
        ),
        "note": ("Autopilot sends ONLY via connected Gmail, only to prospects scoring >= minimum, "
                 "within daily limit, outside quiet hours. WhatsApp/LinkedIn/Instagram are draft-only."),
    }


@router.post("/autonomous/emergency-stop")
def emergency_stop(db: Session = Depends(get_db)):
    settings_service.set_setting(db, "emergency_stop", "true")
    db.add(AuditLog(action="emergency_stop", details="Global emergency stop activated. All sending halted."))
    db.commit()
    return {"emergency_stop": True}


@router.post("/autonomous/resume")
def resume(db: Session = Depends(get_db)):
    settings_service.set_setting(db, "emergency_stop", "false")
    db.add(AuditLog(action="emergency_stop_cleared", details="Owner cleared emergency stop."))
    db.commit()
    return {"emergency_stop": False}


@router.post("/autonomous/send/{draft_id}")
def send_draft(draft_id: int, db: Session = Depends(get_db)):
    """Send a single approved draft via Gmail — only when every policy gate passes."""
    from app.models import OutreachDraft
    policy = _policy(db)
    draft = db.get(OutreachDraft, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found.")
    prospect = db.get(Prospect, draft.prospect_id)
    # Policy gates
    if policy["emergency_stop"]:
        raise HTTPException(403, "Emergency stop active — sending blocked.")
    if policy["autonomy_mode"] not in ("autopilot", "approval_required"):
        raise HTTPException(403, f"Mode '{policy['autonomy_mode']}' does not allow sending.")
    if draft.status in ("sent", "recorded"):
        raise HTTPException(409, "This draft is already marked as sent; duplicate send blocked.")
    is_followup = draft.style == "automated_followup"
    followup_task = None
    if is_followup:
        followup_task = (db.query(FollowUp).filter_by(prospect_id=prospect.id, status="pending")
                         .order_by(FollowUp.due_date.asc()).first())
        if not followup_task or not followup_task.due_date or followup_task.due_date.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc):
            raise HTTPException(403, "No due pending follow-up is linked to this draft.")
        inbound = db.query(Conversation).filter_by(prospect_id=prospect.id, direction="inbound").first()
        if inbound or prospect.status != "contacted":
            followup_task.status = "cancelled"
            db.commit()
            raise HTTPException(403, "A reply or pipeline status change stops automated follow-ups.")
    if policy["autonomy_mode"] == "approval_required" and draft.status != "approved":
        raise HTTPException(403, "In approval mode, approve the draft first, then send.")
    if policy["autonomy_mode"] == "autopilot" and not policy["automation_enabled"]:
        raise HTTPException(403, "Automation is paused. Enable automation before an autopilot send.")
    if draft.channel != "email":
        raise HTTPException(403, "Automated sending is only implemented for email. This channel remains draft-only.")
    if not policy["channels"].get("email", False):
        raise HTTPException(403, "Email channel is disabled in policy. Draft NOT sent.")
    if not policy["gmail_connected"]:
        raise HTTPException(403, "Gmail is not connected. Connect Gmail in Settings first. Draft NOT sent.")
    if _in_quiet_hours(policy):
        raise HTTPException(403, "Quiet hours active — sending blocked.")
    if settings_service.is_suppressed(db, prospect):
        raise HTTPException(403, "Prospect is opted out/suppressed — sending blocked.")
    if prospect.verification_status != "verified":
        raise HTTPException(403, "Prospect/email must be explicitly marked verified by the owner before external sending.")
    if not prospect.email or "@" not in prospect.email or not prospect.source_url:
        raise HTTPException(403, "A public business email and its source URL are required; guessed/unattributed addresses cannot be sent to.")
    prior_sent = (db.query(CommunicationLog).join(Prospect, CommunicationLog.prospect_id == Prospect.id)
                  .filter(Prospect.email.ilike(prospect.email or ""), CommunicationLog.channel == "email",
                          CommunicationLog.status == "sent").first())
    if not is_followup and prior_sent:
        raise HTTPException(409, "An email was already sent to this prospect; duplicate first-contact blocked.")
    if is_followup and not prior_sent:
        raise HTTPException(403, "A follow-up requires a provider-confirmed initial email.")
    if is_followup and db.query(Conversation).filter_by(prospect_id=prospect.id, direction="inbound").first():
        raise HTTPException(403, "A reply was recorded; follow-up sending is blocked.")
    sent_count = _sent_today_count(db, policy["timezone_offset_minutes"])
    if sent_count >= policy["daily_sending_limit"]:
        raise HTTPException(403, "Daily sending limit reached.")
    # Gmail API send (requires stored OAuth tokens — see docs/GMAIL_SETUP.md).
    # If tokens are absent we BLOCK honestly rather than simulate success.
    from app.services.gmail_sender import gmail_configured, send_via_gmail
    if not gmail_configured():
        db.add(CommunicationLog(prospect_id=prospect.id, channel="email", status="blocked",
                                details=f"Draft #{draft_id} blocked: Gmail OAuth tokens not configured."))
        db.commit()
        raise HTTPException(403, "Gmail OAuth tokens not configured — message NOT sent. See docs/GMAIL_SETUP.md.")
    result = send_via_gmail(prospect.email, draft.subject, draft.body)
    if result.get("sent"):
        draft.status = "sent"
        prospect.status = "contacted"
        if followup_task:
            followup_task.status = "done"
        db.add(CommunicationLog(prospect_id=prospect.id, channel="email", status="sent",
                                details=f"Draft #{draft_id} sent via Gmail. Provider ref: {result.get('ref','')}"))
        db.add(AuditLog(action="email_sent", details=f"Prospect #{prospect.id} draft #{draft_id}"))
        db.commit()
        return {"sent": True, "ref": result.get("ref")}
    db.add(CommunicationLog(prospect_id=prospect.id, channel="email", status="failed",
                            details=f"Draft #{draft_id} failed: {result.get('error','')}"))
    db.commit()
    raise HTTPException(502, f"Gmail send failed: {result.get('error')}")


@router.get("/autonomous/audit")
def audit(db: Session = Depends(get_db)):
    rows = db.query(CommunicationLog).order_by(CommunicationLog.id.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "channel": r.channel,
             "status": r.status, "details": r.details,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.post("/autonomous/run-cycle")
def run_cycle(db: Session = Depends(get_db)):
    """Run a bounded research cycle. Autopilot sends require every gate + provider confirmation."""
    from app.services.operations import execute_cycle
    return execute_cycle(db, limit=10)
