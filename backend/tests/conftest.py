"""Test isolation: point DB at a temp file before app import. No network in tests."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_tmp = tempfile.mkdtemp(prefix="clienthunter-test-")
os.environ["CLIENTHUNTER_DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["CLIENTHUNTER_WORKER_ENABLED"] = "false"
os.environ["OLLAMA_ENABLED"] = "false"
os.environ["CLIENTHUNTER_LOCAL_TOKEN"] = ""

import pytest  # noqa: E402


@pytest.fixture()
def fresh_db():
    from app.config import settings
    from app.db import init_db
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(settings.db_file) + suffix)
        if p.exists():
            p.unlink()
    init_db()
    yield settings.db_file


@pytest.fixture()
def client(fresh_db):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c
