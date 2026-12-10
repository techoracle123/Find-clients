"""API tests — FastAPI TestClient, isolated DB, no network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["db"] is True
    assert "worker" in data and "ollama" in data


def test_overview_empty_state(client):
    r = client.get("/api/overview")
    data = r.json()
    assert data["counts"]["prospects"] == 0
    assert data["recent"] == []      # genuine empty state


def test_prospect_crud(client):
    r = client.post("/api/prospects", json={"business_name": "Acme Ltd", "official_site": "https://acme.example"})
    assert r.status_code == 200
    pid = r.json()["prospect_id"]
    r2 = client.get(f"/api/prospects/{pid}")
    assert r2.status_code == 200
    assert r2.json()["prospect"]["business_name"] == "Acme Ltd"
    r3 = client.delete(f"/api/prospects/{pid}")
    assert r3.status_code == 200
    assert client.get(f"/api/prospects/{pid}").status_code == 404


def test_prospect_validation(client):
    r = client.post("/api/prospects", json={"business_name": ""})
    assert r.status_code == 422       # input validation


def test_prospects_filter_sort_paginate(client):
    for i in range(30):
        client.post("/api/prospects", json={"business_name": f"Biz {i}", "status": "new" if i % 2 else "contacted"})
    r = client.get("/api/prospects?page=1&size=10&sort=name&order=asc&status=new")
    data = r.json()
    assert data["total"] == 15
    assert len(data["items"]) == 10
    names = [i["business_name"] for i in data["items"]]
    assert names == sorted(names, key=lambda n: n)   # ascending by name


def test_csv_export_import(client):
    client.post("/api/prospects", json={"business_name": "Exportable", "industry": "Food"})
    r = client.get("/api/prospects/export/csv")
    assert r.status_code == 200
    assert "Exportable" in r.text
    assert "business_name" in r.text.splitlines()[0]
    # import with a merge + an error row
    r2 = client.post("/api/prospects/import", json={"rows": [
        {"business_name": "Exportable", "city": "Kano"},          # merge
        {"business_name": "New Co", "public_email": "a@newco.example"},
        {"business_name": ""},
    ]})
    data = r2.json()
    assert data["imported"] == 1 and data["merged"] == 1 and len(data["errors"]) == 1


def test_sources_lifecycle(client):
    r = client.get("/api/sources/adapter-info")
    assert r.status_code == 200
    adapters = r.json()["adapters"]
    assert any(a["type"] == "rss" for a in adapters)
    r2 = client.post("/api/sources", json={
        "name": "Kano news", "adapter_type": "rss",
        "config": {"feed_url": "https://feed.example/rss"}, "keywords": "bakery",
    })
    sid = r2.json()["source_id"]
    assert client.get("/api/sources").json()["items"][0]["id"] == sid
    r3 = client.put(f"/api/sources/{sid}", json={"name": "Kano news 2", "adapter_type": "rss", "config": {}})
    assert r3.status_code == 200
    assert client.delete(f"/api/sources/{sid}").status_code == 200


def test_source_unknown_adapter_rejected(client):
    r = client.post("/api/sources", json={"name": "x", "adapter_type": "scraper_magic"})
    assert r.status_code == 400


def test_discovery_state(client):
    r = client.get("/api/discovery")
    data = r.json()
    assert "worker" in data and "tasks" in data and "sources" in data


def test_outreach_draft_approve_gating(client):
    pid = client.post("/api/prospects", json={"business_name": "Out Co"}).json()["prospect_id"]
    mid = client.post("/api/outreach/draft", json={"prospect_id": pid, "subject": "Hi", "body": "Body"}).json()["message_id"]
    # send blocked in research_only mode
    r = client.post(f"/api/outreach/{mid}/send")
    assert r.status_code == 403
    client.put("/api/settings", json={"outreach_mode": "approval_before_send"})
    # unapproved -> 400
    assert client.post(f"/api/outreach/{mid}/send").status_code == 400
    assert client.post(f"/api/outreach/{mid}/approve").status_code == 200
    # approved but no Gmail OAuth -> 503 disabled (honest)
    r2 = client.post(f"/api/outreach/{mid}/send")
    assert r2.status_code in (503, 501)
    assert "disabled" in r2.text.lower() or "not enabled" in r2.text.lower()


def test_emergency_stop_blocks_sending(client):
    pid = client.post("/api/prospects", json={"business_name": "E Co"}).json()["prospect_id"]
    mid = client.post("/api/outreach/draft", json={"prospect_id": pid, "subject": "s", "body": "b"}).json()["message_id"]
    client.put("/api/settings", json={"outreach_mode": "approval_before_send"})
    client.post(f"/api/outreach/{mid}/approve")
    assert client.post("/api/outreach/emergency-stop").status_code == 200
    r = client.post(f"/api/outreach/{mid}/send")
    assert r.status_code == 403 and "Emergency stop" in r.json()["detail"]
    client.post("/api/outreach/emergency-resume")


def test_suppression(client):
    r = client.post("/api/outreach/suppress", params={"value": "blocked@ex.example", "reason": "opt-out"})
    assert r.status_code == 200
    items = client.get("/api/outreach").json()["suppressions"]
    assert any(i["email_or_domain"] == "blocked@ex.example" for i in items)


def test_settings_roundtrip(client):
    client.put("/api/settings", json={"daily_limit": "5", "owner_services": "SEO", "hack": "nope"})
    s = client.get("/api/settings").json()["settings"]
    assert s["daily_limit"] == "5" and s["owner_services"] == "SEO"
    assert "hack" not in s


def test_analytics_never_infers(client):
    r = client.get("/api/analytics")
    data = r.json()
    assert "note" in data
    assert data["outreach"] == {}


def test_backup_restore(client, tmp_path):
    client.post("/api/prospects", json={"business_name": "Backup Me"})
    r = client.post("/api/backup")
    assert r.status_code == 200
    path = r.json()["path"]
    assert Path(path).exists()
    r2 = client.post("/api/restore", json={"path": path})
    assert r2.status_code == 200
    # data still present after restore
    assert client.get("/api/prospects").json()["total"] >= 1


def test_audit_trail(client):
    client.post("/api/prospects", json={"business_name": "Audited"})
    r = client.get("/api/audit")
    actions = [i["action"] for i in r.json()["items"]]
    assert "prospect.create" in actions


def test_local_token_enforced():
    import os
    os.environ["CLIENTHUNTER_LOCAL_TOKEN"] = "secret123"
    from importlib import reload
    from app import config
    reload(config)
    from app import main as mainmod
    from fastapi.testclient import TestClient
    # rebuild app dependency by re-importing settings binding
    mainmod.settings.local_token = "secret123"
    with TestClient(mainmod.app) as c:
        assert c.get("/api/prospects").status_code == 401
        assert c.get("/api/prospects", headers={"X-Local-Token": "secret123"}).status_code == 200
    mainmod.settings.local_token = ""
    os.environ["CLIENTHUNTER_LOCAL_TOKEN"] = ""
