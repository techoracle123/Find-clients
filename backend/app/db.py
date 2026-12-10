"""SQLite persistence — stdlib sqlite3, WAL mode, migrations, online backup."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from .config import settings

_lock = threading.Lock()

SCHEMA_VERSION = 1

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prospects (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  business_name TEXT NOT NULL,
  normalized_name TEXT NOT NULL DEFAULT '',
  normalized_domain TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  industry TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  region TEXT NOT NULL DEFAULT '',
  official_site TEXT NOT NULL DEFAULT '',
  public_email TEXT NOT NULL DEFAULT '',
  public_phone TEXT NOT NULL DEFAULT '',
  official_profiles TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'new',
  score INTEGER NOT NULL DEFAULT 0,
  score_band TEXT NOT NULL DEFAULT 'unscored',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_researched_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_prospects_score ON prospects(score DESC);
CREATE INDEX IF NOT EXISTS idx_prospects_normalized ON prospects(normalized_name, normalized_domain);
CREATE INDEX IF NOT EXISTS idx_prospects_status ON prospects(status);

CREATE TABLE IF NOT EXISTS field_provenance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
  field_name TEXT NOT NULL,
  value TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'observed',
  source_url TEXT NOT NULL DEFAULT '',
  evidence_id INTEGER,
  observed_at TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_prov_prospect ON field_provenance(prospect_id);

CREATE TABLE IF NOT EXISTS evidence (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER REFERENCES prospects(id) ON DELETE CASCADE,
  source_url TEXT NOT NULL,
  source_type TEXT NOT NULL DEFAULT 'web',
  title TEXT NOT NULL DEFAULT '',
  snippet TEXT NOT NULL DEFAULT '',
  fetched_at TEXT NOT NULL,
  http_status INTEGER,
  content_hash TEXT NOT NULL DEFAULT '',
  raw_excerpt TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_evidence_prospect ON evidence(prospect_id);
CREATE INDEX IF NOT EXISTS idx_evidence_url ON evidence(source_url);

CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  adapter_type TEXT NOT NULL,
  config TEXT NOT NULL DEFAULT '{}',
  enabled INTEGER NOT NULL DEFAULT 1,
  market TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  industry TEXT NOT NULL DEFAULT '',
  keywords TEXT NOT NULL DEFAULT '',
  schedule_minutes INTEGER NOT NULL DEFAULT 360,
  last_checked_at TEXT,
  last_success_at TEXT,
  last_error TEXT NOT NULL DEFAULT '',
  last_error_at TEXT,
  status TEXT NOT NULL DEFAULT 'unchecked',
  rate_limit_per_min INTEGER NOT NULL DEFAULT 6,
  timeout_sec INTEGER NOT NULL DEFAULT 15,
  max_retries INTEGER NOT NULL DEFAULT 2,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL,
  prospect_id INTEGER REFERENCES prospects(id) ON DELETE CASCADE,
  source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  next_retry_at TEXT,
  error TEXT NOT NULL DEFAULT '',
  payload TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);

CREATE TABLE IF NOT EXISTS score_factors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
  factor TEXT NOT NULL,
  weight_max INTEGER NOT NULL,
  points INTEGER NOT NULL,
  explanation TEXT NOT NULL DEFAULT '',
  evidence_refs TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_factors_prospect ON score_factors(prospect_id);

CREATE TABLE IF NOT EXISTS contacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
  channel TEXT NOT NULL,
  value TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'observed',
  source_url TEXT NOT NULL DEFAULT '',
  last_checked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_contacts_prospect ON contacts(prospect_id);

CREATE TABLE IF NOT EXISTS outreach_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
  channel TEXT NOT NULL DEFAULT 'gmail',
  subject TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  provider_message_id TEXT NOT NULL DEFAULT '',
  delivery_status TEXT NOT NULL DEFAULT 'not_sent',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  approved_by TEXT NOT NULL DEFAULT '',
  sent_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_outreach_prospect ON outreach_messages(prospect_id);

CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  action TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local-owner',
  details TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS suppressions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email_or_domain TEXT NOT NULL UNIQUE,
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_analyses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
  model TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'queued',
  input_hash TEXT NOT NULL DEFAULT '',
  output TEXT NOT NULL DEFAULT '{}',
  error TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or settings.db_file
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


@contextmanager
def db_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    with _lock:
        conn = get_conn(db_path)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    with db_conn(db_path) as conn:
        conn.executescript(SCHEMA)
        row = conn.execute("SELECT value FROM schema_meta WHERE key='version'").fetchone()
        if row is None:
            conn.execute("INSERT INTO schema_meta(key,value) VALUES('version',?)", (str(SCHEMA_VERSION),))
        # Seed default settings (idempotent)
        defaults = {
            "outreach_mode": "research_only",
            "emergency_stop": "false",
            "daily_limit": str(settings.outreach_daily_limit),
            "quiet_start_hour": str(settings.quiet_start_hour),
            "quiet_end_hour": str(settings.quiet_end_hour),
            "owner_services": "Web design, Web development, SEO, E-commerce, Business automation, Social media management",
            "owner_name": "",
            "owner_business": "",
            "default_market": "Nigeria",
            "default_country": "Nigeria",
            "default_industry": "",
            "default_keywords": "",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))


def get_setting(key: str, default: str = "") -> str:
    with db_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with db_conn() as conn:
        conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def audit(action: str, details: Optional[dict[str, Any]] = None, actor: str = "local-owner") -> None:
    with db_conn() as conn:
        conn.execute(
            "INSERT INTO audit_logs(action,actor,details,created_at) VALUES(?,?,?,?)",
            (action, actor, json.dumps(details or {}), now_iso()),
        )


def recover_interrupted_tasks() -> int:
    """Mark running tasks as queued on startup (safe recovery)."""
    with db_conn() as conn:
        cur = conn.execute("UPDATE tasks SET status='queued', updated_at=? WHERE status='running'", (now_iso(),))
        return cur.rowcount


def backup_db(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = get_conn()
    try:
        dst = sqlite3.connect(str(dest))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return dest


def restore_db(src: Path) -> None:
    if not src.exists():
        raise FileNotFoundError(f"Backup not found: {src}")
    # Validate it is a sqlite db
    test = sqlite3.connect(str(src))
    try:
        test.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
    finally:
        test.close()
    target = settings.db_file
    # Online backup copy: backup current first
    if target.exists():
        backup_db(target.with_suffix(".pre-restore.bak"))
    with sqlite3.connect(str(target)) as dst:
        with sqlite3.connect(str(src)) as s:
            s.backup(dst)
    init_db()
