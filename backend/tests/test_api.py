import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] is True


def test_prospect_crud_and_duplicate(client):
    name = f"Pytest School {uuid.uuid4().hex[:8]}"
    r = client.post("/api/prospects", json={"business_name": name, "industry": "school",
                                            "country": "Nigeria", "city": "Kano"})
    assert r.status_code == 201
    pid = r.json()["id"]
    dup = client.post("/api/prospects", json={"business_name": name})
    assert dup.status_code == 409
    got = client.get(f"/api/prospects/{pid}")
    assert got.status_code == 200
    patched = client.patch(f"/api/prospects/{pid}", json={"status": "qualified"})
    assert patched.json()["status"] == "qualified"


def test_scoring_and_outreach_suppression(client):
    name = f"Pytest Optout {uuid.uuid4().hex[:8]}"
    r = client.post("/api/prospects", json={"business_name": name, "industry": "retail"})
    pid = r.json()["id"]
    score = client.post(f"/api/agents/score/{pid}")
    assert score.status_code == 200
    assert 0 <= score.json()["total"] <= 100
    client.patch(f"/api/prospects/{pid}", json={"opted_out": True})
    out = client.post(f"/api/agents/outreach/{pid}", json={"channels": ["email"]})
    assert out.json()["status"] == "uncertain"


def test_analytics_shape(client):
    r = client.get("/api/analytics")
    assert r.status_code == 200
    body = r.json()
    for key in ("total_prospects", "researched", "qualified", "revenue", "by_status"):
        assert key in body


def test_backup(client):
    r = client.post("/api/backup")
    assert r.status_code == 200
    assert r.json()["size_bytes"] > 0
    assert len(client.get("/api/backups").json()) >= 1
