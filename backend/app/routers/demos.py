"""Demo Studio endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.agents import DemoBuilderAgent
from app.database import get_db
from app.models import Demo

router = APIRouter(tags=["demos"])


@router.post("/prospects/{pid}/demo")
def build(pid: int, demo_type: str = "website", db: Session = Depends(get_db)):
    agent = DemoBuilderAgent(db)
    try:
        return agent.build(pid, demo_type)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/demos")
def list_demos(db: Session = Depends(get_db)):
    rows = db.query(Demo).order_by(Demo.id.desc()).limit(100).all()
    return [{"id": r.id, "prospect_id": r.prospect_id, "title": r.title, "demo_type": r.demo_type,
             "path": r.path, "status": r.status,
             "preview": f"/demos/{r.path}/index.html",
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


@router.patch("/demos/{did}")
def update_demo(did: int, status: str, db: Session = Depends(get_db)):
    d = db.get(Demo, did)
    if not d:
        raise HTTPException(404, "Demo not found.")
    if status not in ("draft", "approved", "deployed"):
        raise HTTPException(400, "status must be draft|approved|deployed")
    d.status = status
    db.commit()
    return {"id": d.id, "status": d.status,
            "note": "Public deployment requires owner approval + separate static hosting (e.g. Cloudflare Pages). Backend does not auto-publish."}
