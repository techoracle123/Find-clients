"""Health checks: backend, DB, Ollama, scheduler."""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.agents.llm import OllamaClient
from app.database import get_db
from app.services import settings_service

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass
    ollama = OllamaClient(
        settings_service.get_setting(db, "ollama_url"),
        settings_service.get_setting(db, "ollama_model"),
    ).available()
    return {
        "status": "ok" if db_ok else "degraded",
        "backend": "ok",
        "database": "ok" if db_ok else "error",
        "ollama": ollama,
        "model": settings_service.get_setting(db, "ollama_model"),
        "autonomy_mode": settings_service.get_setting(db, "autonomy_mode"),
        "emergency_stop": settings_service.get_setting(db, "emergency_stop") == "true",
    }
