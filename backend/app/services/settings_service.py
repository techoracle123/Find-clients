"""Persistent application settings with sane defaults."""
import json
from sqlalchemy.orm import Session
from app.models import Setting

DEFAULTS = {
    "ollama_url": "http://localhost:11434",
    "ollama_model": "llama3.2:3b",
    "autonomy_mode": "approval_required",  # research_only|drafts_only|approval_required|autopilot
    "daily_sending_limit": "15",
    "min_qualification_score": "75",
    "followup_days": "3",  # Days after a recorded send before the follow-up reminder is due.
    "quiet_hours_start": "21:00",
    "quiet_hours_end": "08:00",
    "timezone_offset_minutes": "60",  # Africa/Lagos is UTC+1; adjust if operating elsewhere.
    "emergency_stop": "false",
    "automation_enabled": "false",
    "revenue_target_monthly": "300000",
    "default_currency": "NGN",
    "target_industries": json.dumps(["Real estate", "Marketing agencies", "Private schools", "Hotels & hospitality", "Professional services", "Logistics", "Retail", "Construction"]),
    "target_countries": json.dumps(["Nigeria", "United Kingdom", "United States", "Canada", "Australia"]),
    "preferred_services": json.dumps(["Business websites", "Landing pages", "Web applications", "Booking systems", "Automation", "Dashboards"]),
    "gmail_client_id": "",
    "gmail_connected": "false",
    "channels": json.dumps({"email": True, "whatsapp": False, "linkedin": False, "instagram": False}),
}


def get_setting(db: Session, key: str) -> str:
    row = db.get(Setting, key)
    if row:
        return row.value
    return DEFAULTS.get(key, "")


def get_all(db: Session) -> dict:
    out = dict(DEFAULTS)
    for row in db.query(Setting).all():
        out[row.key] = row.value
    return out


def set_setting(db: Session, key: str, value: str):
    row = db.get(Setting, key)
    if row:
        row.value = value
    else:
        db.add(Setting(key=key, value=value))
    db.commit()


def is_suppressed(db: Session, prospect) -> bool:
    from app.models import Suppression
    contacts = [c for c in [prospect.email, prospect.phone] if c]
    if prospect.status == "opted_out":
        return True
    if not contacts:
        return False
    return db.query(Suppression).filter(Suppression.contact.in_(contacts)).first() is not None
