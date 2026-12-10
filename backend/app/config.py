"""Central configuration — all secrets from environment, never hardcoded."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _get_bool(name: str, default: bool = False) -> bool:
    v = os.environ.get(name, "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return default


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


class Settings:
    host: str = _get("CLIENTHUNTER_HOST", "127.0.0.1")
    port: int = _get_int("CLIENTHUNTER_PORT", 8000)
    db_path: str = _get("CLIENTHUNTER_DB_PATH", "data/clienthunter.db")
    local_token: str = _get("CLIENTHUNTER_LOCAL_TOKEN", "")
    worker_enabled: bool = _get_bool("CLIENTHUNTER_WORKER_ENABLED", True)
    worker_concurrency: int = max(1, min(2, _get_int("CLIENTHUNTER_WORKER_CONCURRENCY", 1)))
    worker_poll_seconds: int = max(2, _get_int("CLIENTHUNTER_WORKER_POLL_SECONDS", 5))
    ollama_enabled: bool = _get_bool("OLLAMA_ENABLED", False)
    ollama_base_url: str = _get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = _get("OLLAMA_MODEL", "llama3.1:8b")
    ollama_timeout: int = _get_int("OLLAMA_TIMEOUT_SECONDS", 120)
    brave_api_key: str = _get("BRAVE_SEARCH_API_KEY", "")
    brave_base_url: str = _get("BRAVE_SEARCH_BASE_URL", "https://api.search.brave.com/res/v1/web/search")
    gmail_client_id: str = _get("GMAIL_CLIENT_ID", "")
    gmail_client_secret: str = _get("GMAIL_CLIENT_SECRET", "")
    gmail_redirect_uri: str = _get("GMAIL_REDIRECT_URI", "http://127.0.0.1:8000/api/outreach/gmail/callback")
    gmail_scopes: str = _get("GMAIL_SCOPES", "https://www.googleapis.com/auth/gmail.send")
    token_encryption_key: str = _get("CLIENTHUNTER_TOKEN_ENCRYPTION_KEY", "")
    outreach_daily_limit: int = _get_int("OUTREACH_DAILY_LIMIT", 20)
    quiet_start_hour: int = _get_int("OUTREACH_QUIET_START_HOUR", 21)
    quiet_end_hour: int = _get_int("OUTREACH_QUIET_END_HOUR", 8)

    @property
    def db_file(self) -> Path:
        p = Path(self.db_path)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def gmail_configured(self) -> bool:
        return bool(self.gmail_client_id and self.gmail_client_secret)

    @property
    def search_configured(self) -> bool:
        return bool(self.brave_api_key)


settings = Settings()
