"""Core workflow tests: prospect -> research -> score -> outreach -> demo -> proposal."""
import os
import sys
import tempfile
from pathlib import Path

# Never let tests mutate the owner's normal local CRM database.
_test_root = Path(tempfile.gettempdir()) / f"clienthunter-tests-{os.getpid()}"
_test_root.mkdir(parents=True, exist_ok=True)
os.environ["CH_DATABASE_URL"] = f"sqlite:///{_test_root / 'clienthunter.db'}"
os.environ["CH_BACKUPS_DIR"] = str(_test_root / "backups")
os.environ["CH_DEMOS_DIR"] = str(_test_root / "demos")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, SessionLocal, init_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    init_db()
    db = SessionLocal()
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(table.delete())
    db.commit()
    db.close()
    yield


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_prospect_crud_and_duplicate():
    r = client.post("/api/prospects", json={"business_name": "Test Hotel", "industry": "Hotels", "website": "https://example.com"})
    assert r.status_code == 201
    pid = r.json()["id"]
    # duplicate website blocked
    r2 = client.post("/api/prospects", json={"business_name": "Test Hotel 2", "website": "https://example.com"})
    assert r2.status_code == 409
    # update status
    r3 = client.patch(f"/api/prospects/{pid}", json={"status": "qualified"})
    assert r3.json()["status"] == "qualified"


def test_research_score_outreach_demo_proposal():
    r = client.post("/api/prospects", json={
        "business_name": "Sunrise School", "industry": "Private schools",
        "country": "Nigeria", "city": "Lagos", "website": "https://example.com",
        "email": "info@example.com", "description": "A private school in Lagos offering primary and secondary education.",
    })
    pid = r.json()["id"]
    res = client.post(f"/api/prospects/{pid}/research")
    assert res.status_code == 200
    assert "recommended_service" in res.json()
    sc = client.post(f"/api/prospects/{pid}/score")
    assert sc.status_code == 200
    assert 0 <= sc.json()["total"] <= 100
    assert "breakdown" in sc.json()
    out = client.post(f"/api/prospects/{pid}/outreach", json={"channel": "email", "style": "professional"})
    assert out.status_code == 200
    assert "body" in out.json()
    demo = client.post(f"/api/prospects/{pid}/demo", params={"demo_type": "website"})
    assert demo.status_code == 200
    prop = client.post(f"/api/prospects/{pid}/proposal", json={"currency": "NGN", "estimate_low": 150000, "estimate_high": 300000})
    assert prop.status_code == 200
    pdf = client.get(f"/api/proposals/{prop.json()['proposal_id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"


def test_opt_out_blocks_outreach():
    r = client.post("/api/prospects", json={"business_name": "Opt Out Co", "email": "x@y.com"})
    pid = r.json()["id"]
    client.patch(f"/api/prospects/{pid}", json={"status": "opted_out"})
    out = client.post(f"/api/prospects/{pid}/outreach", json={"channel": "email"})
    assert out.status_code == 400


def test_reply_classification():
    r = client.post("/api/prospects", json={"business_name": "Reply Co", "email": "a@b.com"})
    pid = r.json()["id"]
    conv = client.post(f"/api/prospects/{pid}/conversation", json={"message": "How much would it cost?"})
    assert conv.json()["classification"] == "requests_pricing"
    assert conv.json()["response_draft_prepared"] is True
    conv2 = client.post(f"/api/prospects/{pid}/conversation", json={"message": "Please stop contacting us"})
    assert conv2.json()["classification"] == "opt_out"
    assert not [f for f in client.get("/api/followups").json() if f["prospect_id"] == pid and f["status"] == "pending"]


def test_analytics_real_data():
    client.post("/api/prospects", json={"business_name": "Analytics Co"})
    a = client.get("/api/analytics/overview")
    assert a.status_code == 200
    assert a.json()["total_prospects"] >= 1


def test_autonomous_send_blocked_without_gmail():
    r = client.post("/api/prospects", json={"business_name": "Send Test", "email": "s@t.com"})
    pid = r.json()["id"]
    draft = client.post(f"/api/prospects/{pid}/outreach", json={"channel": "email"})
    did = draft.json()["draft_id"]
    send = client.post(f"/api/autonomous/send/{did}")
    assert send.status_code == 403  # Gmail not connected — honestly blocked


def test_csv_export():
    client.post("/api/prospects", json={"business_name": "CSV Co"})
    r = client.get("/api/export/prospects.csv")
    assert r.status_code == 200
    assert "CSV Co" in r.text


def test_gmail_callback_requires_valid_oauth_state():
    callback = client.get("/api/settings/gmail-callback", params={"code": "not-a-real-code", "state": "invalid"})
    assert callback.status_code == 400
    assert client.get("/api/settings/gmail-status").json()["connected"] is False


def test_non_email_channel_cannot_be_sent():
    p = client.post("/api/prospects", json={"business_name": "Social Draft Co"}).json()
    draft = client.post(f"/api/prospects/{p['id']}/outreach", json={"channel": "linkedin"}).json()
    client.patch(f"/api/outreach/{draft['draft_id']}", params={"status": "approved"})
    send = client.post(f"/api/autonomous/send/{draft['draft_id']}")
    assert send.status_code == 403
    assert "only implemented for email" in send.json()["detail"]


def test_osm_discovery_uses_candidate_records_and_attribution(monkeypatch):
    from app.services import osm_discovery

    class FakeResponse:
        def __init__(self, payload): self.payload = payload; self.status_code = 200
        def raise_for_status(self): pass
        def json(self): return self.payload

    class FakeClient:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def get(self, *args, **kwargs): return FakeResponse([{"lat": "12.0", "lon": "8.5"}])
        def post(self, *args, **kwargs):
            return FakeResponse({"elements": [{"type": "node", "id": 12345,
                "tags": {"name": "Kano Learning Centre", "amenity": "school", "website": "learn.example.ng", "email": "info@learn.example.ng"}}]})

    monkeypatch.setattr(osm_discovery.httpx, "Client", FakeClient)
    monkeypatch.setattr(osm_discovery, "_polite_wait", lambda *args: None)
    response = client.post("/api/discovery/openstreetmap", json={"city": "Kano", "country": "Nigeria", "industry": "Private school"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["created"][0]["business_name"] == "Kano Learning Centre"
    assert result["attribution"] == "© OpenStreetMap contributors"
    assert "verify" in result["notice"].lower()


def test_database_backup_and_restore_roundtrip():
    first = client.post("/api/prospects", json={"business_name": "Before Restore"})
    assert first.status_code == 201
    backup = client.post("/api/backup")
    assert backup.status_code == 200
    backup_path = Path(backup.json()["backup"])
    client.post("/api/prospects", json={"business_name": "After Backup"})
    with backup_path.open("rb") as file:
        restored = client.post("/api/restore", files={"file": (backup_path.name, file, "application/octet-stream")})
    assert restored.status_code == 200, restored.text
    names = [p["business_name"] for p in client.get("/api/prospects").json()]
    assert "Before Restore" in names
    assert "After Backup" not in names


def test_gmail_tokens_encrypted_at_rest(tmp_path, monkeypatch):
    from app.services import gmail_oauth
    monkeypatch.setattr(gmail_oauth, "DATA_DIR", tmp_path)
    monkeypatch.setattr(gmail_oauth, "KEY_PATH", tmp_path / ".key")
    monkeypatch.setattr(gmail_oauth, "TOKEN_PATH", tmp_path / ".tokens.enc")
    secret = {"access_token": "secret-access-token", "refresh_token": "secret-refresh-token"}
    gmail_oauth.save_tokens(secret)
    ciphertext = gmail_oauth.TOKEN_PATH.read_bytes()
    assert b"secret-access-token" not in ciphertext
    assert gmail_oauth.load_tokens() == secret


def test_gmail_inbox_sync_matches_prospect_and_is_idempotent(monkeypatch):
    import base64
    from app.database import SessionLocal
    from app.services import gmail_inbox

    prospect = client.post("/api/prospects", json={"business_name": "Inbox Co", "email": "reply@inbox.example"}).json()
    body = base64.urlsafe_b64encode(b"Could you send me the pricing?").decode().rstrip("=")
    def fake_request(method, endpoint, **kwargs):
        class R:
            status_code = 200
            def json(self):
                if endpoint == "messages": return {"messages": [{"id": "gmail-message-1"}]}
                return {"id": "gmail-message-1", "threadId": "thread-1", "snippet": "pricing",
                        "payload": {"mimeType": "text/plain", "headers": [
                            {"name": "From", "value": "Business <reply@inbox.example>"},
                            {"name": "Subject", "value": "Question"}], "body": {"data": body}}}
        return R()
    monkeypatch.setattr(gmail_inbox, "gmail_request", fake_request)
    db = SessionLocal()
    try:
        first = gmail_inbox.sync_inbox(db)
        second = gmail_inbox.sync_inbox(db)
    finally:
        db.close()
    assert first["processed"] == 1
    assert second["already_seen"] == 1
    detail = client.get(f"/api/prospects/{prospect['id']}/profile").json()
    conversations = [c for c in client.get("/api/conversations").json() if c["prospect_id"] == prospect["id"]]
    assert any(c["classification"] == "requests_pricing" for c in conversations)
    assert any(d["style"] == "reply" for d in detail["drafts"])


def test_automated_followup_draft_requires_confirmed_initial_send_and_real_linebreaks():
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models import CommunicationLog, FollowUp, OutreachDraft, Prospect as PROSPECT_MODEL
    from app.services.operations import execute_cycle

    contacted = client.post("/api/prospects", json={"business_name": "Followup Co", "email": "f@up.example"}).json()
    ignored = client.post("/api/prospects", json={"business_name": "No Send Co", "email": "n@s.example"}).json()
    db = SessionLocal()
    try:
        past = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
        for pid in (contacted["id"], ignored["id"]):
            # "No Send Co" has neither a confirmed initial send nor contacted status.
            db.add(FollowUp(prospect_id=pid, title="Follow up", due_date=past, status="pending"))
        db.query(PROSPECT_MODEL).filter(PROSPECT_MODEL.id == contacted["id"]).update({"status": "contacted"})
        db.add(CommunicationLog(prospect_id=contacted["id"], channel="email", status="sent", details="provider message id stub"))
        db.commit()
        result = execute_cycle(db)
    finally:
        db.close()

    assert result["cycle"] == "complete"
    assert result["followup_drafts_created"] == 1
    assert result["send_attempts"] == []  # approval-first default: nothing is sent
    db = SessionLocal()
    try:
        drafts = db.query(OutreachDraft).filter_by(style="automated_followup").all()
        assert len(drafts) == 1
        assert drafts[0].prospect_id == contacted["id"]
        assert "\n\n" in drafts[0].body
        assert "\\n" not in drafts[0].body  # no literal backslash-n leaking into the email
        assert "[Your name]" in drafts[0].body
    finally:
        db.close()


def test_manual_send_records_pipeline_effects_and_is_idempotent():
    from app.database import SessionLocal
    from app.models import AuditLog, CommunicationLog, FollowUp, Prospect

    created = client.post("/api/prospects", json={"business_name": "Manual Send Co", "email": "owner@manual.example"}).json()
    pid = created["id"]
    draft = client.post(f"/api/prospects/{pid}/outreach", json={"channel": "email", "style": "professional"}).json()
    did = draft["draft_id"]

    # The owner sends it themselves; recording must do real bookkeeping, not just flip a flag.
    rec = client.post(f"/api/outreach/{did}/record-sent")
    assert rec.status_code == 200, rec.text
    body = rec.json()
    assert body["status"] == "recorded"
    assert body["prospect_status"] == "contacted"
    assert body["followup_due"] is not None
    assert body["already_recorded"] is False

    db = SessionLocal()
    try:
        logs = db.query(CommunicationLog).filter_by(prospect_id=pid, status="sent").all()
        assert len(logs) == 1 and "manual" in logs[0].details.lower()
        pending = db.query(FollowUp).filter_by(prospect_id=pid, status="pending").all()
        assert len(pending) == 1
        assert db.get(Prospect, pid).status == "contacted"
        assert db.query(AuditLog).filter_by(action="manual_send_recorded").count() >= 1
    finally:
        db.close()

    # Analytics reflect the real state.
    overview = client.get("/api/analytics/overview").json()
    assert overview["contacted"] == 1
    assert overview["followups_pending"] == 1

    # Recording twice must not duplicate logs, follow-ups or change the outcome.
    again = client.post(f"/api/outreach/{did}/record-sent").json()
    assert again["already_recorded"] is True
    db = SessionLocal()
    try:
        assert db.query(CommunicationLog).filter_by(prospect_id=pid, status="sent").count() == 1
        assert db.query(FollowUp).filter_by(prospect_id=pid, status="pending").count() == 1
    finally:
        db.close()

    # The legacy "Mark sent by me" URL performs the same bookkeeping.
    second = client.post(f"/api/prospects/{pid}/outreach", json={"channel": "linkedin", "style": "short"}).json()
    legacy = client.patch(f"/api/outreach/{second['draft_id']}", params={"status": "recorded"})
    assert legacy.status_code == 200, legacy.text
    assert legacy.json()["status"] == "recorded"
    assert legacy.json()["prospect_status"] == "contacted"


def test_manual_send_blocked_for_opted_out_and_unknown_draft():
    p = client.post("/api/prospects", json={"business_name": "Blocked Manual Co", "email": "no@manual.example"}).json()
    draft = client.post(f"/api/prospects/{p['id']}/outreach", json={"channel": "whatsapp"}).json()
    client.patch(f"/api/prospects/{p['id']}", json={"status": "opted_out"})
    blocked = client.post(f"/api/outreach/{draft['draft_id']}/record-sent")
    assert blocked.status_code == 400
    assert "opted out" in blocked.json()["detail"].lower() or "suppressed" in blocked.json()["detail"].lower()
    assert client.post("/api/outreach/999999/record-sent").status_code == 404


def test_manual_send_then_due_followup_draft_is_generated():
    """The manual path feeds the same gated follow-up engine as a provider send."""
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models import FollowUp, OutreachDraft
    from app.services.operations import execute_cycle

    p = client.post("/api/prospects", json={"business_name": "Manual Followup Co", "email": "mf@manual.example"}).json()
    draft = client.post(f"/api/prospects/{p['id']}/outreach", json={"channel": "email"}).json()
    assert client.post(f"/api/outreach/{draft['draft_id']}/record-sent").status_code == 200

    db = SessionLocal()
    try:
        # Make the scheduled reminder due now, as it would be a few days later.
        db.query(FollowUp).filter_by(prospect_id=p["id"], status="pending").update(
            {"due_date": datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5)})
        db.commit()
        result = execute_cycle(db)
        assert result["followup_drafts_created"] == 1
        assert result["send_attempts"] == []
        fu = db.query(OutreachDraft).filter_by(prospect_id=p["id"], style="automated_followup").all()
        assert len(fu) == 1 and "\n\n" in fu[0].body
    finally:
        db.close()


def test_followup_draft_can_be_prepared_on_demand_and_recording_closes_task():
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models import FollowUp

    p = client.post("/api/prospects", json={"business_name": "On Demand Co", "email": "od@manual.example"}).json()
    draft = client.post(f"/api/prospects/{p['id']}/outreach", json={"channel": "email"}).json()
    assert client.post(f"/api/outreach/{draft['draft_id']}/record-sent").status_code == 200

    db = SessionLocal()
    try:
        task = db.query(FollowUp).filter_by(prospect_id=p["id"], status="pending").first()
        task.due_date = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        db.commit()
        fid = task.id
    finally:
        db.close()

    prepared = client.post(f"/api/followups/{fid}/prepare-draft")
    assert prepared.status_code == 200, prepared.text
    payload = prepared.json()
    assert payload["created"] is True
    assert "\n\n" in payload["body"] and "\\n" not in payload["body"]

    # Asking again returns the same draft instead of duplicating it.
    again = client.post(f"/api/followups/{fid}/prepare-draft").json()
    assert again["draft_id"] == payload["draft_id"] and again["created"] is False

    rec = client.post(f"/api/outreach/{payload['draft_id']}/record-sent")
    assert rec.status_code == 200, rec.text
    assert rec.json()["followup_closed"] == 1

    db = SessionLocal()
    try:
        assert db.query(FollowUp).filter_by(prospect_id=p["id"], status="pending").count() == 0
        assert db.get(FollowUp, fid).status == "done"
    finally:
        db.close()


def test_followup_draft_refused_without_confirmed_send():
    p = client.post("/api/prospects", json={"business_name": "No Send Followup Co"}).json()
    task = client.post(f"/api/prospects/{p['id']}/followup", json={"title": "Check in"}).json()
    res = client.post(f"/api/followups/{task['id']}/prepare-draft")
    assert res.status_code == 409
    assert "confirmed initial send" in res.json()["detail"].lower()


def test_cycle_leaves_owner_review_reminders_pending():
    """A reply creates a 'review the reply' reminder; automation must not cancel or chase it."""
    from app.database import SessionLocal
    from app.models import FollowUp
    from app.services.operations import execute_cycle

    p = client.post("/api/prospects", json={"business_name": "Review Reminder Co", "email": "rr@manual.example"}).json()
    draft = client.post(f"/api/prospects/{p['id']}/outreach", json={"channel": "email"}).json()
    client.post(f"/api/outreach/{draft['draft_id']}/record-sent")
    client.post(f"/api/prospects/{p['id']}/conversation", json={"message": "Please send a proposal"})

    db = SessionLocal()
    try:
        result = execute_cycle(db)
        assert result["followup_drafts_created"] == 0
        rows = db.query(FollowUp).filter_by(prospect_id=p["id"]).all()
        review = [f for f in rows if f.title.startswith("Review reply")]
        assert len(review) == 1 and review[0].status == "pending"
        # The original chase reminder was cancelled by the reply itself.
        assert not [f for f in rows if f.status == "pending" and f.title.startswith("Follow up")]
    finally:
        db.close()
