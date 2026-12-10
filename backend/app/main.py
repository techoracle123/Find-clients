import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db
from app.routers import agents, discovery, ops, prospects

logger = logging.getLogger("clienthunter")

app = FastAPI(title="CLIENTHUNTER AI", version="1.0.0",
              description="Local-first AI client acquisition system. "
                          "The app never sends messages — the owner handles all communication.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(prospects.router)
app.include_router(agents.router)
app.include_router(discovery.router)
app.include_router(ops.router)


@app.on_event("startup")
def startup():
    init_db()
    logger.info("CLIENTHUNTER AI backend started")


@app.get("/api/health")
def health():
    from app.agents.ollama_client import health as ollama_health
    from sqlalchemy import text
    from app.database import engine
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok,
            "ollama": ollama_health(), "app": settings.app_name}


@app.get("/")
def root():
    return {"name": "CLIENTHUNTER AI", "version": "1.0.0",
            "docs": "/docs", "health": "/api/health",
            "note": "Local-first. No messages are ever sent automatically."}
