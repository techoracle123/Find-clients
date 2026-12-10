"""Research pipeline: provenance statuses, job exclusion, score persistence. Mocked fetch."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

BIZ_HTML = """<html><head><title>Zenith Cafe</title>
<meta name="description" content="Coffee shop in Kano">
<meta name="viewport" content="width=device-width">
<script type="application/ld+json">{"@type":"LocalBusiness","name":"Zenith Cafe","address":{"addressLocality":"Kano","addressCountry":"NG"}}</script>
</head><body><a href="mailto:hi@zenithcafe.example">hi@zenithcafe.example</a>
<a href="tel:+2348011112222">+2348011112222</a></body></html>"""


def test_research_url_creates_prospect_with_provenance(fresh_db, monkeypatch):
    import app.research as rs
    from app.db import db_conn

    class FakeResp:
        status_code = 200
        text = BIZ_HTML

    class FakeClient:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, headers=None): return FakeResp()

    monkeypatch.setattr(rs, "make_client", lambda timeout=15, headers=None: FakeClient())
    res = rs.research_url("https://zenithcafe.example")
    assert res["ok"] and res["created"]
    pid = res["prospect_id"]
    with db_conn() as conn:
        prov = {r["field_name"]: r["status"] for r in conn.execute(
            "SELECT field_name,status FROM field_provenance WHERE prospect_id=?", (pid,))}
        factors = conn.execute("SELECT COUNT(*) c FROM score_factors WHERE prospect_id=?", (pid,)).fetchone()["c"]
        ev = conn.execute("SELECT COUNT(*) c FROM evidence WHERE prospect_id=?", (pid,)).fetchone()["c"]
        contacts = {r["channel"]: r for r in conn.execute(
            "SELECT channel,status,source_url,value FROM contacts WHERE prospect_id=?", (pid,))}
    assert prov["business_name"] == "verified"       # JSON-LD on own domain
    assert prov["public_email"] == "observed"        # never promoted to verified
    assert factors == 7
    assert ev == 1
    assert contacts["email"]["value"] == "hi@zenithcafe.example" and contacts["email"]["status"] == "observed"
    assert contacts["phone"]["value"] == "+2348011112222"
    # score persisted
    with db_conn() as conn:
        row = conn.execute("SELECT score, score_band FROM prospects WHERE id=?", (pid,)).fetchone()
    assert row["score"] > 0 and row["score_band"] in ("very_low", "low", "medium", "high", "hot")


def test_research_url_skips_job_postings(fresh_db, monkeypatch):
    import app.research as rs

    class FakeResp:
        status_code = 200
        text = "<html><body><h1>Job Vacancy: Barista</h1><p>We are hiring. Job description here. Apply now for this job.</p></body></html>"

    class FakeClient:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, headers=None): return FakeResp()

    monkeypatch.setattr(rs, "make_client", lambda timeout=15, headers=None: FakeClient())
    res = rs.research_url("https://jobs.example/1")
    assert res["ok"] and res.get("skipped")
    from app.db import db_conn
    with db_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM prospects").fetchone()["c"]
    assert n == 0


def test_research_url_fetch_failure(fresh_db, monkeypatch):
    import app.research as rs

    class FakeClient:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, headers=None): raise RuntimeError("timeout")

    monkeypatch.setattr(rs, "make_client", lambda timeout=15, headers=None: FakeClient())
    res = rs.research_url("https://down.example")
    assert not res["ok"] and "timeout" in res["error"]


def test_secrets_store_roundtrip():
    import os
    from cryptography.fernet import Fernet
    os.environ["CLIENTHUNTER_TOKEN_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
    from importlib import reload
    from app import config, secrets_store
    reload(config)
    reload(secrets_store)
    enc = secrets_store.encrypt_secret("tok123")
    assert enc != "tok123"
    assert secrets_store.decrypt_secret(enc) == "tok123"
    os.environ["CLIENTHUNTER_TOKEN_ENCRYPTION_KEY"] = ""


def test_secrets_store_fails_closed():
    import os
    os.environ["CLIENTHUNTER_TOKEN_ENCRYPTION_KEY"] = ""
    from importlib import reload
    from app import config, secrets_store
    reload(config)
    reload(secrets_store)
    import pytest
    with pytest.raises(secrets_store.SecretStoreError):
        secrets_store.encrypt_secret("x")
