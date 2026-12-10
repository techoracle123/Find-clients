"""Database engine/session and lightweight migration runner."""
import logging
from datetime import datetime, timezone

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

log = logging.getLogger(__name__)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

SCHEMA_VERSION = 2


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create tables (idempotent) and record schema version."""
    from app import models  # noqa: F401  (register models)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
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
