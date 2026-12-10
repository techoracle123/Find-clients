from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DEMOS_DIR = BASE_DIR / "demos"
DEMOS_DIR.mkdir(exist_ok=True)
BACKUPS_DIR = DATA_DIR / "backups"
BACKUPS_DIR.mkdir(exist_ok=True)


class Settings(BaseSettings):
    app_name: str = "CLIENTHUNTER AI"
    database_url: str = f"sqlite:///{DATA_DIR / 'clienthunter.db'}"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout: float = 30.0
    research_timeout: float = 15.0
    research_max_pages: int = 3
    research_rate_limit_seconds: float = 1.0
    default_currency: str = "NGN"
    revenue_target_monthly: float = 300000.0
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    class Config:
        env_prefix = "CLIENTHUNTER_"


settings = Settings()
