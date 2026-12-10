"""Background discovery worker: starts with the backend, independent of the dashboard.
Bounded queue/concurrency, safe recovery of interrupted tasks, conservative pacing.
Continues storing non-AI research when Ollama is unavailable."""
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .adapters.registry import build_adapter
from .config import settings
from .db import db_conn, now_iso, recover_interrupted_tasks
from .research import research_url

STATE_LOCK = threading.Lock()
_worker_state: dict[str, Any] = {
    "running": False, "started_at": None, "last_tick_at": None,
    "tasks_processed": 0, "errors": 0, "message": "not started",
}


def worker_state() -> dict[str, Any]:
    with STATE_LOCK:
        return dict(_worker_state)


def enqueue_task(task_type: str, prospect_id: Optional[int] = None, source_id: Optional[int] = None,
                 payload: Optional[dict] = None) -> int:
    with db_conn() as conn:
        cur = conn.execute(
            "INSERT INTO tasks(type,prospect_id,source_id,status,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (task_type, prospect_id, source_id, "queued", json.dumps(payload or {}), now_iso(), now_iso()),
        )
        return int(cur.lastrowid)


def _claim_task() -> Optional[dict[str, Any]]:
    with db_conn() as conn:
        now = now_iso()
        row = conn.execute(
            """SELECT * FROM tasks WHERE status='queued' AND (next_retry_at IS NULL OR next_retry_at<=?)
               ORDER BY id LIMIT 1""", (now,),
        ).fetchone()
        if row is None:
            return None
        conn.execute("UPDATE tasks SET status='running', attempts=attempts+1, updated_at=? WHERE id=? AND status='queued'",
                     (now, row["id"]))
        updated = conn.execute("SELECT * FROM tasks WHERE id=?", (row["id"],)).fetchone()
        return dict(updated) if updated and updated["status"] == "running" else None


def _finish_task(task_id: int, ok: bool, error: str = "") -> None:
    with db_conn() as conn:
        row = conn.execute("SELECT attempts, max_attempts FROM tasks WHERE id=?", (task_id,)).fetchone()
        if ok:
            conn.execute("UPDATE tasks SET status='done', error='', updated_at=? WHERE id=?", (now_iso(), task_id))
        else:
            attempts = row["attempts"] if row else 99
            max_attempts = row["max_attempts"] if row else 3
            if attempts >= max_attempts:
                conn.execute("UPDATE tasks SET status='failed', error=?, updated_at=? WHERE id=?",
                             (error[:1000], now_iso(), task_id))
            else:
                backoff = min(2 ** attempts * 60, 3600)
                next_retry = (datetime.now(timezone.utc) + timedelta(seconds=backoff)).isoformat()
                conn.execute("UPDATE tasks SET status='queued', error=?, next_retry_at=?, updated_at=? WHERE id=?",
                             (error[:1000], next_retry, now_iso(), task_id))


def _process_task(task: dict[str, Any]) -> bool:
    ttype = task["type"]
    payload = json.loads(task.get("payload") or "{}")
    if ttype == "research_url":
        url = payload.get("url")
        if not url:
            _finish_task(task["id"], False, "missing url")
            return False
        res = research_url(url, source_type=payload.get("source_type", "manual"), prospect_id=task.get("prospect_id"))
        _finish_task(task["id"], bool(res.get("ok")), res.get("error", ""))
        return bool(res.get("ok"))
    if ttype == "discover_source":
        with db_conn() as conn:
            row = conn.execute("SELECT * FROM sources WHERE id=?", (task.get("source_id"),)).fetchone()
        if row is None:
            _finish_task(task["id"], False, "source not found")
            return False
        source = dict(row)
        try:
            adapter = build_adapter(source)
            result = adapter.discover()
            adapter.record_status(result.ok, result.error)
            if not result.ok:
                _finish_task(task["id"], False, result.error)
                return False
            for item in result.items:
                # Prevent duplicate queued research for the same URL
                with db_conn() as conn:
                    dup = conn.execute(
                        "SELECT id FROM tasks WHERE type='research_url' AND status IN ('queued','running') AND payload LIKE ?",
                        (f'%"{item.url}"%',),
                    ).fetchone()
                if dup:
                    continue
                enqueue_task("research_url", source_id=source["id"],
                             payload={"url": item.url, "source_type": source["adapter_type"],
                                      "title": item.title, "snippet": item.snippet})
            _finish_task(task["id"], True)
            return True
        except Exception as e:  # noqa: BLE001
            try:
                adapter.record_status(False, str(e)[:500])
            except Exception:  # noqa: BLE001
                pass
            _finish_task(task["id"], False, str(e)[:500])
            return False
    if ttype == "ai_analyze":
        from .ollama_client import analyze
        with db_conn() as conn:
            row = conn.execute("SELECT * FROM prospects WHERE id=?", (task.get("prospect_id"),)).fetchone()
        if row is None:
            _finish_task(task["id"], False, "prospect not found")
            return False
        res = analyze(dict(row))
        _finish_task(task["id"], res.get("status") == "completed", res.get("error", ""))
        return res.get("status") == "completed"
    _finish_task(task["id"], False, f"unknown task type {ttype}")
    return False


def _schedule_due_sources() -> None:
    now = datetime.now(timezone.utc)
    with db_conn() as conn:
        rows = conn.execute("SELECT * FROM sources WHERE enabled=1").fetchall()
        for row in rows:
            s = dict(row)
            last = s.get("last_checked_at")
            interval = int(s.get("schedule_minutes") or 360)
            due = True
            if last:
                try:
                    last_dt = datetime.fromisoformat(last)
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                    due = (now - last_dt) >= timedelta(minutes=interval)
                except ValueError:
                    due = True
            if not due:
                continue
            # Avoid duplicate queued discovery for the same source
            dup = conn.execute(
                "SELECT id FROM tasks WHERE type='discover_source' AND source_id=? AND status IN ('queued','running')",
                (s["id"],),
            ).fetchone()
            if dup:
                continue
            conn.execute(
                "INSERT INTO tasks(type,source_id,status,payload,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                ("discover_source", s["id"], "queued", "{}", now_iso(), now_iso()),
            )


def _tick() -> None:
    _schedule_due_sources()
    task = _claim_task()
    if task is None:
        return
    try:
        ok = _process_task(task)
        with STATE_LOCK:
            _worker_state["tasks_processed"] += 1
            if not ok:
                _worker_state["errors"] += 1
    except Exception as e:  # noqa: BLE001
        _finish_task(task["id"], False, f"worker exception: {str(e)[:200]}")
        with STATE_LOCK:
            _worker_state["errors"] += 1
    # Live dashboard update only on real activity (not every idle tick)
    from . import events
    events.broadcast("tasks", worker_state())


def _loop(stop_event: threading.Event) -> None:
    with STATE_LOCK:
        _worker_state["running"] = True
        _worker_state["started_at"] = now_iso()
        if not _worker_state.get("message", "").startswith("running (recovered"):
            _worker_state["message"] = "running"
    while not stop_event.is_set():
        try:
            _tick()
        except Exception:  # noqa: BLE001
            with STATE_LOCK:
                _worker_state["errors"] += 1
        with STATE_LOCK:
            _worker_state["last_tick_at"] = now_iso()
        stop_event.wait(settings.worker_poll_seconds)
    with STATE_LOCK:
        _worker_state.update({"running": False, "message": "stopped"})


class Worker:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        recovered = recover_interrupted_tasks()
        with STATE_LOCK:
            _worker_state["message"] = f"running (recovered {recovered} interrupted task(s))"
        self._stop.clear()
        self._thread = threading.Thread(target=_loop, args=(self._stop,), daemon=True, name="clienthunter-worker")
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)


worker = Worker()
