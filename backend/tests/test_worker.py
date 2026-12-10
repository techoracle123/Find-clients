"""Worker: recovery, claim/finish, retries, bounded queue behaviour. No network."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_recover_interrupted_tasks(fresh_db):
    from app.db import db_conn, init_db, now_iso, recover_interrupted_tasks
    init_db()
    with db_conn() as conn:
        conn.execute("INSERT INTO tasks(type,status,created_at,updated_at) VALUES('research_url','running',?,?)", (now_iso(), now_iso()))
        conn.execute("INSERT INTO tasks(type,status,created_at,updated_at) VALUES('research_url','queued',?,?)", (now_iso(), now_iso()))
    n = recover_interrupted_tasks()
    assert n == 1
    with db_conn() as conn:
        states = [r["status"] for r in conn.execute("SELECT status FROM tasks")]
    assert states.count("running") == 0 and states.count("queued") == 2


def test_claim_task_marks_running(fresh_db):
    from app.db import db_conn
    from app.worker import _claim_task, enqueue_task
    tid = enqueue_task("research_url", payload={"url": "https://x.example"})
    task = _claim_task()
    assert task is not None and task["id"] == tid
    assert task["status"] == "running" and task["attempts"] == 1
    assert _claim_task() is None   # nothing else queued


def test_finish_task_failure_retries_then_fails(fresh_db):
    from app.db import db_conn
    from app.worker import _finish_task, enqueue_task
    tid = enqueue_task("research_url", payload={"url": "https://x.example"})
    with db_conn() as conn:
        conn.execute("UPDATE tasks SET status='running', attempts=1 WHERE id=?", (tid,))
    _finish_task(tid, False, "first fail")
    with db_conn() as conn:
        row = conn.execute("SELECT status,next_retry_at,error FROM tasks WHERE id=?", (tid,)).fetchone()
    assert row["status"] == "queued" and row["next_retry_at"]   # backoff scheduled
    with db_conn() as conn:
        conn.execute("UPDATE tasks SET status='running', attempts=max_attempts WHERE id=?", (tid,))
    _finish_task(tid, False, "final fail")
    with db_conn() as conn:
        row = conn.execute("SELECT status,error FROM tasks WHERE id=?", (tid,)).fetchone()
    assert row["status"] == "failed" and "final fail" in row["error"]


def test_process_research_task(fresh_db, monkeypatch):
    from app import worker as w
    from app.db import db_conn
    monkeypatch.setattr(w, "research_url", lambda url, source_type="manual", prospect_id=None: {"ok": True, "prospect_id": 1})
    tid = w.enqueue_task("research_url", payload={"url": "https://biz.example"})
    task = w._claim_task()
    assert w._process_task(task) is True
    with db_conn() as conn:
        row = conn.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()
    assert row["status"] == "done"


def test_process_research_task_failure(fresh_db, monkeypatch):
    from app import worker as w
    monkeypatch.setattr(w, "research_url", lambda url, source_type="manual", prospect_id=None: {"ok": False, "error": "bad"})
    tid = w.enqueue_task("research_url", payload={"url": "https://bad.example"})
    task = w._claim_task()
    assert w._process_task(task) is False


def test_discover_source_enqueues_research(fresh_db, monkeypatch):
    from app import worker as w
    from app.adapters.base import AdapterResult, DiscoveredItem
    from app.db import db_conn, now_iso

    class FakeAdapter:
        def __init__(self, row):
            self.row = row
        def discover(self):
            return AdapterResult(ok=True, items=[DiscoveredItem(title="A", url="https://a.example")])
        def record_status(self, ok, error=""):
            pass

    monkeypatch.setattr(w, "build_adapter", FakeAdapter)
    with db_conn() as conn:
        cur = conn.execute("INSERT INTO sources(name,adapter_type,config,created_at) VALUES('s','rss','{}',?)", (now_iso(),))
        sid = cur.lastrowid

    def run_discover(task_id):
        with db_conn() as conn:
            conn.execute("UPDATE tasks SET status='running', attempts=1 WHERE id=?", (task_id,))
        task = {"id": task_id, "type": "discover_source", "source_id": sid,
                "prospect_id": None, "payload": "{}", "attempts": 1, "max_attempts": 3}
        return w._process_task(task)

    tid = w.enqueue_task("discover_source", source_id=sid)
    assert run_discover(tid) is True
    with db_conn() as conn:
        research = conn.execute("SELECT COUNT(*) c FROM tasks WHERE type='research_url'").fetchone()["c"]
        done = conn.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()["status"]
    assert research == 1 and done == "done"

    # second run: duplicate URL suppressed, no new research task
    tid2 = w.enqueue_task("discover_source", source_id=sid)
    assert run_discover(tid2) is True
    with db_conn() as conn:
        research = conn.execute("SELECT COUNT(*) c FROM tasks WHERE type='research_url'").fetchone()["c"]
    assert research == 1


def test_schedule_due_sources(fresh_db):
    from app import worker as w
    from app.db import db_conn, now_iso
    with db_conn() as conn:
        conn.execute("INSERT INTO sources(name,adapter_type,config,enabled,schedule_minutes,created_at) VALUES('a','rss','{}',1,360,?)", (now_iso(),))
    w._schedule_due_sources()
    with db_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM tasks WHERE type='discover_source'").fetchone()["c"]
    assert n == 1
    w._schedule_due_sources()   # duplicate suppression
    with db_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM tasks WHERE type='discover_source'").fetchone()["c"]
    assert n == 1
