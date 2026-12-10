"""Settings, backup/restore, logs, Gmail connection status."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import AgentExecution, AuditLog
from app.schemas import SettingUpdate
from app.services import settings_service
from app.services import gmail_oauth

router = APIRouter(tags=["settings"])


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    values = settings_service.get_all(db)
    for private_key in ("gmail_oauth_state", "gmail_oauth_state_expires"):
        values.pop(private_key, None)
    return values


@router.post("/settings")
def update_setting(payload: SettingUpdate, db: Session = Depends(get_db)):
    if payload.key in {"gmail_connected", "gmail_account_email", "gmail_oauth_state", "gmail_oauth_state_expires"}:
        raise HTTPException(403, f"'{payload.key}' is managed by the Gmail OAuth flow and cannot be set through general settings.")
    settings_service.set_setting(db, payload.key, payload.value)
    db.add(AuditLog(action="setting_updated", details=f"{payload.key} = {payload.value[:100]}"))
    db.commit()
    return {"key": payload.key, "value": payload.value}


@router.get("/settings/gmail-status")
def gmail_status(db: Session = Depends(get_db)):
    token_file_present = gmail_oauth.TOKEN_PATH.exists()
    connected = settings_service.get_setting(db, "gmail_connected") == "true" and token_file_present and gmail_oauth.configured()
    return {
        "connected": connected,
        "client_id_configured": gmail_oauth.configured(),
        "token_file_present": token_file_present,
        "note": ("Gmail API authorization uses CH_GMAIL_CLIENT_ID, CH_GMAIL_CLIENT_SECRET and CH_GMAIL_REDIRECT_URI. "
                 "OAuth tokens are encrypted locally; inbox import is limited to senders matching existing prospect emails. "
                 "Replies are classified and logged, never automatically answered."),
        "channels": json.loads(settings_service.get_setting(db, "channels") or "{}"),
    }


@router.post("/settings/gmail-connect")
def gmail_connect(db: Session = Depends(get_db)):
    """Start Google OAuth authorization with state protection."""
    if not gmail_oauth.configured():
        raise HTTPException(400, "Configure CH_GMAIL_CLIENT_ID, CH_GMAIL_CLIENT_SECRET and CH_GMAIL_REDIRECT_URI environment variables. See docs/GMAIL_SETUP.md.")
    state = secrets.token_urlsafe(32)
    settings_service.set_setting(db, "gmail_oauth_state", state)
    settings_service.set_setting(db, "gmail_oauth_state_expires", str(int(time.time()) + 600))
    try:
        url = gmail_oauth.authorization_url(state)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.add(AuditLog(action="gmail_oauth_started", details="Owner initiated Google OAuth; authorization not yet complete."))
    db.commit()
    return {"auth_url": url, "note": "Authorize the requested Gmail scopes in Google. Google redirects to the configured localhost callback; tokens are encrypted at rest."}


@router.get("/settings/gmail-callback", response_class=HTMLResponse)
def gmail_callback(code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    expected = settings_service.get_setting(db, "gmail_oauth_state")
    expiry = int(settings_service.get_setting(db, "gmail_oauth_state_expires") or "0")
    settings_service.set_setting(db, "gmail_oauth_state", "")
    settings_service.set_setting(db, "gmail_oauth_state_expires", "0")
    if error:
        settings_service.set_setting(db, "gmail_connected", "false")
        db.add(AuditLog(action="gmail_oauth_denied", details=f"Google authorization returned error: {error[:120]}"))
        db.commit()
        return HTMLResponse("<h2>Gmail was not connected.</h2><p>You can close this window. Nothing was sent.</p>", status_code=400)
    if not code or not state or not expected or not secrets.compare_digest(state, expected) or expiry < int(time.time()):
        settings_service.set_setting(db, "gmail_connected", "false")
        db.add(AuditLog(action="gmail_oauth_rejected", details="Missing, expired, or invalid OAuth state; Gmail remains disconnected."))
        db.commit()
        raise HTTPException(400, "Invalid or expired OAuth state. Restart Gmail connection from Settings.")
    try:
        gmail_oauth.exchange_code(code)
        profile = gmail_oauth.verify_profile()
    except Exception as exc:
        gmail_oauth.delete_tokens()
        settings_service.set_setting(db, "gmail_connected", "false")
        db.add(AuditLog(action="gmail_oauth_failed", details=str(exc)[:300]))
        db.commit()
        raise HTTPException(502, f"Gmail authorization could not be verified; no messages can be sent: {exc}") from exc
    settings_service.set_setting(db, "gmail_connected", "true")
    settings_service.set_setting(db, "gmail_account_email", profile.get("emailAddress", ""))
    db.add(AuditLog(action="gmail_connected", details=f"OAuth tokens exchanged and Gmail profile verified for {profile.get('emailAddress', 'account')}"))
    db.commit()
    return HTMLResponse("<h2>Gmail connected and verified.</h2><p>Return to CLIENTHUNTER AI. No message was sent by connecting.</p>")


@router.post("/settings/gmail-disconnect")
def gmail_disconnect(db: Session = Depends(get_db)):
    # Revoke best-effort before deleting local token material.
    try:
        tokens = gmail_oauth.load_tokens()
        token = tokens.get("refresh_token") or tokens.get("access_token")
        if token:
            import httpx
            httpx.post("https://oauth2.googleapis.com/revoke", data={"token": token}, timeout=10)
    except Exception:
        pass
    gmail_oauth.delete_tokens()
    settings_service.set_setting(db, "gmail_connected", "false")
    settings_service.set_setting(db, "gmail_account_email", "")
    db.add(AuditLog(action="gmail_disconnected", details="Owner disconnected Gmail; local OAuth token file deleted."))
    db.commit()
    return {"connected": False}


@router.post("/gmail/sync")
def gmail_sync(db: Session = Depends(get_db)):
    if settings_service.get_setting(db, "gmail_connected") != "true" or not gmail_oauth.TOKEN_PATH.exists():
        raise HTTPException(403, "Gmail is not connected. No inbox was read.")
    try:
        from app.services.gmail_inbox import sync_inbox
        result = sync_inbox(db)
        db.add(AuditLog(action="gmail_inbox_sync", details=json.dumps(result)))
        db.commit()
        return result
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/backup")
def backup(db: Session = Depends(get_db)):
    src = Path(settings.database_url.replace("sqlite:///", ""))
    dest_dir = Path(settings.backups_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = dest_dir / f"clienthunter-backup-{stamp}.db"
    # SQLite's online backup API gives a consistent snapshot even if the DB is open.
    with sqlite3.connect(src) as source_db, sqlite3.connect(dest) as dest_db:
        source_db.backup(dest_db)
    db.add(AuditLog(action="backup_created", details=str(dest)))
    db.commit()
    return {"backup": str(dest), "size_bytes": dest.stat().st_size}


@router.get("/backups")
def list_backups():
    d = Path(settings.backups_dir)
    return [{"name": p.name, "size_bytes": p.stat().st_size} for p in sorted(d.glob("*.db"))]


@router.post("/restore")
async def restore(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Restore DB from a backup file. WARNING: replaces current database."""
    dest = Path(settings.database_url.replace("sqlite:///", ""))
    tmp = dest.with_suffix(".restore.db")
    tmp.write_bytes(await file.read())
    # Basic format + structural validation before replacing a live database.
    try:
        with sqlite3.connect(tmp) as check_db:
            integrity = check_db.execute("PRAGMA quick_check").fetchone()
            tables = {row[0] for row in check_db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tmp.read_bytes()[:16] != b"SQLite format 3\x00" or not integrity or integrity[0] != "ok" or "prospects" not in tables:
            raise ValueError("not a valid CLIENTHUNTER SQLite backup")
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise HTTPException(400, f"Invalid SQLite backup: {exc}") from exc
    # Close the request session and use SQLite's backup API so restore also works
    # when the target file is open (notably on Windows), without raw file replacement.
    if settings_service.get_setting(db, "automation_enabled") == "true":
        tmp.unlink(missing_ok=True)
        raise HTTPException(409, "Pause autonomous operations before restoring the database.")
    from app.database import engine
    db.close()
    engine.dispose()
    try:
        with sqlite3.connect(tmp) as source_db, sqlite3.connect(dest) as target_db:
            source_db.backup(target_db)
    finally:
        engine.dispose()
        tmp.unlink(missing_ok=True)
    db.add(AuditLog(action="database_restored", details=f"Restored from {file.filename}"))
    db.commit()
    return {"restored": True, "note": "Restore completed and database integrity was checked."}


@router.get("/logs")
def logs(db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(100).all()
    return [{"id": r.id, "action": r.action, "details": r.details,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.get("/agents/history")
def agent_history(db: Session = Depends(get_db)):
    rows = db.query(AgentExecution).order_by(AgentExecution.id.desc()).limit(100).all()
    return [{"id": r.id, "agent": r.agent_name, "prospect_id": r.prospect_id, "status": r.status,
             "output": r.output_summary, "error": r.error, "duration_ms": r.duration_ms,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]
