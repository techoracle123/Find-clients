"""CLIENTHUNTER AI backend application."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db
from app.routers import (
    agents, analytics, autonomous, demos, discovery, followups,
    health, intelligence, outreach, partnerships, prospects,
    proposals, scoring, settings_router,
)
from app.tasks.scheduler import start_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("clienthunter")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    from app.services import discovery_engine
    if settings.discovery_autostart:
        discovery_engine.start_engine()
        log.info("Autonomous discovery engine autostarted")
    else:
        log.info("Discovery engine autostart disabled (CH_DISCOVERY_AUTOSTART=false)")
    log.info("CLIENTHUNTER AI backend started (db=%s)", settings.database_url)
    try:
        yield
    finally:
        discovery_engine.stop_engine()


app = FastAPI(title="CLIENTHUNTER AI", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in [
    health.router, prospects.router, discovery.router, intelligence.router,
    scoring.router, outreach.router, demos.router, proposals.router,
    followups.router, partnerships.router, analytics.router,
    settings_router.router, agents.router, autonomous.router,
]:
    app.include_router(router, prefix="/api")

# Serve generated demo previews
demos_dir = Path(settings.demos_dir)
demos_dir.mkdir(parents=True, exist_ok=True)
app.mount("/demos", StaticFiles(directory=str(demos_dir)), name="demos")

@app.get("/")
def root():
    return {"name": "CLIENTHUNTER AI", "version": "1.0.0", "docs": "/docs", "health": "/api/health"}
