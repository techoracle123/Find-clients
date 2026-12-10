"""SSE event hub + source presets."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_events_broadcast_and_unsubscribe(fresh_db):
    from app import events
    q = events.subscribe()
    events.broadcast("prospects", {"prospect_id": 1})
    msg = q.get_nowait()
    assert msg["event"] == "prospects" and msg["data"]["prospect_id"] == 1
    events.unsubscribe(q)
    events.broadcast("prospects", {"prospect_id": 2})
    assert q.empty()   # no delivery after unsubscribe


def test_worker_and_research_broadcast(fresh_db, monkeypatch):
    from app import events
    received = []
    q = events.subscribe()
    # research pipeline broadcasts prospect creation
    import app.research as rs

    class FakeResp:
        status_code = 200
        text = "<html><head><title>BCafe</title></head><body><a href='mailto:x@bcafe.example'>e</a></body></html>"

    class FakeClient:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url, headers=None): return FakeResp()

    monkeypatch.setattr(rs, "make_client", lambda timeout=15, headers=None: FakeClient())
    res = rs.research_url("https://bcafe.example")
    assert res["ok"]
    msg = q.get_nowait()
    assert msg["event"] == "prospects" and msg["data"]["created"] is True
    events.unsubscribe(q)


def test_adapter_info_includes_presets(client):
    r = client.get("/api/sources/adapter-info").json()
    assert len(r["presets"]) >= 1
    for p in r["presets"]:
        assert p["adapter_type"] in ("rss", "manual", "directory", "brave_search")
        assert "{keywords}" in p["feed_url"] or p["feed_url"] == "" or p["feed_url"].startswith("https://")
        assert p["note"]
