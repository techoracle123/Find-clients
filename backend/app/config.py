"""Application configuration (environment-driven, local-first)."""
from pathlib import Path

from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parents[2]  # repository root
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    app_name: str = "CLIENTHUNTER AI"
    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str = f"sqlite:///{DATA_DIR / 'clienthunter.db'}"
    demos_dir: str = str(BASE_DIR / "demos")
    backups_dir: str = str(DATA_DIR / "backups")
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout: float = 60.0
    research_timeout: float = 15.0
    research_max_pages: int = 5
    research_rate_limit_sec: float = 1.0
    discovery_autostart: bool = True  # tests set CH_DISCOVERY_AUTOSTART=false

    model_config = {"env_prefix": "CH_"}


settings = Settings()
Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.demos_dir).mkdir(parents=True, exist_ok=True)
Path(settings.backups_dir).mkdir(parents=True, exist_ok=True)
