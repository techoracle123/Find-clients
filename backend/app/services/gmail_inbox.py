"""Authorized Gmail reply polling and idempotent association with known prospects."""
from __future__ import annotations

import base64
import logging
import re
from email.utils import parseaddr

from sqlalchemy.orm import Session

from app.models import GmailProcessedMessage, Prospect
from app.services.gmail_oauth import gmail_request

log = logging.getLogger(__name__)


def _headers(message: dict) -> dict[str, str]:
    return {h.get("name", "").lower(): h.get("value", "") for h in message.get("payload", {}).get("headers", [])}


def _body(payload: dict) -> str:
    pieces: list[str] = []
    def walk(part):
        data = part.get("body", {}).get("data")
        if data and part.get("mimeType") in ("text/plain", "text/html"):
            try:
                decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
                if part.get("mimeType") == "text/html":
                    decoded = re.sub(r"<[^>]+>", " ", decoded)
                    decoded = re.sub(r"\s+", " ", decoded)
                pieces.append(decoded)
            except Exception:
                pass
        for child in part.get("parts", []):
            walk(child)
    walk(payload)
    text = next((t for t in pieces if t.strip()), "")
    # Remove quoted reply blocks/signatures enough for classification without treating
    # quoted original outreach as prospect intent.
    text = re.split(r"\n\s*(?:On .{1,200}wrote:|From: .{1,200}|-{2,}\s*Original Message)", text, maxsplit=1, flags=re.I)[0]
    return text.strip()[:12000]


def sync_inbox(db: Session, max_results: int = 25) -> dict:
    max_results = max(1, min(int(max_results), 50))
    query = "newer_than:14d -from:me"
    listing = gmail_request("GET", "messages", params={"q": query, "maxResults": max_results})
    if listing.status_code != 200:
        raise RuntimeError(f"Gmail inbox listing failed (HTTP {listing.status_code}).")
    messages = listing.json().get("messages", [])
    processed = unmatched = ignored = errors = 0
    from app.agents.agents import FollowUpAgent
    for item in messages:
        message_id = item.get("id")
        if not message_id or db.query(GmailProcessedMessage).filter_by(message_id=message_id).first():
            ignored += 1
            continue
        try:
            detail = gmail_request("GET", f"messages/{message_id}", params={"format": "full"})
            if detail.status_code != 200:
                errors += 1
                continue
            data = detail.json()
            hdr = _headers(data)
            sender = parseaddr(hdr.get("from", ""))[1].strip().lower()
            if not sender:
                unmatched += 1
                continue
            prospect = db.query(Prospect).filter(Prospect.email.ilike(sender)).first()
            # Only classify replies that map to a recorded prospect public business
            # email. Unrelated personal inbox messages are never imported.
            if not prospect:
                unmatched += 1
                continue
            body = _body(data.get("payload", {})) or data.get("snippet", "")
            if not body:
                unmatched += 1
                continue
            outcome = FollowUpAgent(db).classify_reply(prospect.id, body)
            db.add(GmailProcessedMessage(message_id=message_id, thread_id=data.get("threadId", ""),
                                         prospect_id=prospect.id, classification=outcome.get("classification", "")))
            db.commit()
            processed += 1
        except Exception as exc:
            db.rollback()
            errors += 1
            log.warning("Could not process Gmail message %s: %s", message_id, exc)
    return {"scanned": len(messages), "processed": processed, "unmatched": unmatched,
            "already_seen": ignored, "errors": errors,
            "note": "Only messages from email addresses already recorded on prospects are imported. No reply is sent automatically."}
