"""Database engine/session and lightweight migration runner."""
import logging
from datetime import datetime, timezone

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

log = logging.getLogger(__name__)

_is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    # A background discovery thread writes while API requests read; a generous
    # busy timeout plus WAL keeps those from failing with "database is locked".
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=30000")
        finally:
            cursor.close()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

SCHEMA_VERSION = 3


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_column(conn, table: str, column: str, ddl: str) -> None:
    """Add a column to an existing SQLite table when it is missing (safe re-run)."""
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    existing = {row[1] for row in rows}
    if rows and column not in existing:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        log.info("Schema migration: added %s.%s", table, column)


def init_db():
    """Create tables (idempotent), apply column migrations, record schema version."""
    from app import models  # noqa: F401  (register models)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        _ensure_column(conn, "prospects", "last_seen_at", "DATETIME")
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT)"
        ))
        row = conn.execute(text("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")).fetchone()
        if row is None or row[0] < SCHEMA_VERSION:
            conn.execute(text(
                "INSERT INTO schema_version (version, applied_at) VALUES (:v, :t)"
            ), {"v": SCHEMA_VERSION, "t": datetime.now(timezone.utc).isoformat()})
            log.info("Database schema migrated to v%s", SCHEMA_VERSION)
        else:
            log.info("Database schema v%s already present", row[0])


def utcnow():
    return datetime.now(timezone.utc)
