"""Owner-sent outreach bookkeeping.

CLIENTHUNTER never sends on the owner's behalf in this path. The owner copies a
draft, sends it from their own mail client or social account, and records that
fact here. Recording must do the same bookkeeping a provider-confirmed send
does, otherwise the pipeline (contacted counts, follow-up scheduling, analytics)
silently breaks for the manual workflow:

* an audit-trail ``CommunicationLog`` row with ``status="sent"``,
* the prospect moved to ``contacted`` (only from pre-contact states),
* a single pending follow-up task, and
* an ``AuditLog`` note that the send happened outside CLIENTHUNTER.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import AuditLog, CommunicationLog, FollowUp, OutreachDraft, Prospect
from app.services import settings_service

# States that mean "no outreach has gone out yet". A later pipeline state
# (interested, proposal_prepared, negotiating, ...) must never be regressed.
PRE_CONTACT_STATES = {"new", "researching", "researched", "qualified", "outreach_prepared"}

# Draft statuses that mean the owner already recorded this send.
ALREADY_RECORDED = {"recorded", "sent"}

DEFAULT_FOLLOWUP_DAYS = 3


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _followup_days(db: Session) -> int:
    raw = settings_service.get_setting(db, "followup_days") or str(DEFAULT_FOLLOWUP_DAYS)
    try:
        return max(1, min(int(float(raw)), 60))
    except (TypeError, ValueError):
        return DEFAULT_FOLLOWUP_DAYS


def record_manual_send(db: Session, draft_id: int, note: str = "", followup_days: int | None = None) -> dict:
    """Record that the owner personally sent this draft.

    Raises ``LookupError`` when the draft/prospect is missing and ``ValueError``
    when the prospect is suppressed/opted out. Calling it twice for the same
    draft is safe: side effects happen once and the second call reports
    ``already_recorded``.
    """
    draft = db.get(OutreachDraft, draft_id)
    if not draft:
        raise LookupError("Draft not found.")
    prospect = db.get(Prospect, draft.prospect_id)
    if not prospect:
        raise LookupError("Prospect for this draft no longer exists.")

    if settings_service.is_suppressed(db, prospect):
        raise ValueError("Prospect is opted out / suppressed — this send cannot be recorded as outreach.")

    followup_due = None
    if draft.status in ALREADY_RECORDED:
        pending = (db.query(FollowUp).filter_by(prospect_id=prospect.id, status="pending")
                   .order_by(FollowUp.due_date.asc()).first())
        return {
            "draft_id": draft.id, "status": draft.status, "already_recorded": True,
            "prospect_id": prospect.id, "prospect_status": prospect.status,
            "followup_due": pending.due_date.isoformat() if pending and pending.due_date else None,
            "note": "This draft was already recorded as sent; nothing was duplicated.",
        }

    channel = draft.channel or "email"
    clean_note = (note or "").strip()[:400]
    draft.status = "recorded"

    details = f"Owner recorded a manual {channel} send outside CLIENTHUNTER"
    if draft.subject:
        details += f" — subject: {draft.subject[:160]}"
    if clean_note:
        details += f" — note: {clean_note}"
    db.add(CommunicationLog(prospect_id=prospect.id, channel=channel, status="sent", details=details))

    if prospect.status in PRE_CONTACT_STATES:
        prospect.status = "contacted"

    if draft.style == "automated_followup":
        # The reminder was actioned. Close the due task and stop here so the owner
        # is never stuck in an endless automatic chase of the same prospect.
        now = _utcnow_naive()
        due = (db.query(FollowUp)
               .filter(FollowUp.prospect_id == prospect.id, FollowUp.status == "pending",
                       FollowUp.due_date.isnot(None), FollowUp.due_date <= now).all())
        for task in due:
            task.status = "done"
            task.notes = ((task.notes or "") + "\n").lstrip("\n") + "Follow-up sent by the owner."
        db.add(AuditLog(action="manual_send_recorded",
                        details=f"Prospect #{prospect.id} ({prospect.business_name}) — follow-up draft "
                                f"#{draft.id} sent by the owner; {len(due)} due task(s) closed."))
        db.commit()
        db.refresh(draft)
        return {
            "draft_id": draft.id, "status": draft.status, "already_recorded": False,
            "prospect_id": prospect.id, "prospect_status": prospect.status,
            "followup_due": None, "followup_closed": len(due),
            "note": "Follow-up recorded as sent by you. Closed the due reminder; nothing was sent by CLIENTHUNTER.",
        }

    # One pending reminder per prospect; re-recording an older draft must not stack them up.
    existing = db.query(FollowUp).filter_by(prospect_id=prospect.id, status="pending").first()
    if existing:
        followup_due = existing.due_date.isoformat() if existing.due_date else None
    else:
        days = followup_days if followup_days is not None else _followup_days(db)
        days = max(1, min(int(days), 60))
        due = _utcnow_naive() + timedelta(days=days)
        db.add(FollowUp(prospect_id=prospect.id, title=f"Follow up after {channel} outreach",
                        due_date=due, status="pending",
                        notes="Scheduled when the owner recorded a manual send."))
        followup_due = due.isoformat()

    db.add(AuditLog(action="manual_send_recorded",
                    details=f"Prospect #{prospect.id} ({prospect.business_name}) — draft #{draft.id}, "
                            f"channel {channel}, sent by the owner outside CLIENTHUNTER."))
    db.commit()
    db.refresh(draft)

    return {
        "draft_id": draft.id, "status": draft.status, "already_recorded": False,
        "prospect_id": prospect.id, "prospect_status": prospect.status,
        "followup_due": followup_due,
        "note": "Recorded as sent by you. Follow-up scheduled; CLIENTHUNTER did not send anything.",
    }
