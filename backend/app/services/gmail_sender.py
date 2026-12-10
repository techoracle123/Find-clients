"""Gmail API send adapter. It requires real OAuth tokens and confirms provider IDs."""
import logging
from app.services.gmail_oauth import TOKEN_PATH, configured, gmail_request, load_tokens

log = logging.getLogger(__name__)


def gmail_configured() -> bool:
    if not configured() or not TOKEN_PATH.exists():
        return False
    try:
        tokens = load_tokens()
        return bool(tokens.get("access_token") and tokens.get("refresh_token"))
    except Exception:
        return False


def send_via_gmail(to: str, subject: str, body: str) -> dict:
    """Send a single email using the user's delegated Gmail OAuth grant."""
    if not to or "@" not in to:
        return {"sent": False, "error": "No verified public business recipient email is recorded."}
    if not gmail_configured():
        return {"sent": False, "error": "Gmail OAuth is not connected/configured."}
    try:
        import base64
        from email.mime.text import MIMEText
        msg = MIMEText(body, "plain", "utf-8")
        msg["To"] = to
        msg["Subject"] = subject or "A question about your business"
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        response = gmail_request("POST", "messages/send", json={"raw": raw})
        if response.status_code in (200, 201):
            payload = response.json()
            if payload.get("id"):
                return {"sent": True, "ref": payload["id"], "thread_id": payload.get("threadId", "")}
            return {"sent": False, "error": "Gmail response had no provider message ID; send is not counted as successful."}
        log.warning("Gmail send returned HTTP %s", response.status_code)
        return {"sent": False, "error": f"Gmail API returned HTTP {response.status_code}: {response.text[:180]}"}
    except Exception as exc:
        log.warning("Gmail send failed: %s", exc)
        return {"sent": False, "error": str(exc)[:300]}
