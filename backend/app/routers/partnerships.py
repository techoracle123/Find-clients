"""Agency partnership pipeline."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Partnership
from app.schemas import PartnershipCreate

router = APIRouter(tags=["partnerships"])


@router.get("/partnerships")
def list_partnerships(db: Session = Depends(get_db)):
    rows = db.query(Partnership).order_by(Partnership.id.desc()).all()
    return [{"id": r.id, "business_name": r.business_name, "partner_type": r.partner_type,
             "contact": r.contact, "status": r.status, "notes": r.notes} for r in rows]


@router.post("/partnerships")
def create_partnership(payload: PartnershipCreate, db: Session = Depends(get_db)):
    p = Partnership(**payload.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return {"id": p.id, "business_name": p.business_name, "status": p.status}


@router.patch("/partnerships/{pid}")
def update_partnership(pid: int, status: str = None, notes: str = None, db: Session = Depends(get_db)):
    p = db.get(Partnership, pid)
    if not p:
        raise HTTPException(404, "Partnership not found.")
    if status:
        p.status = status
    if notes is not None:
        p.notes = notes
    db.commit()
    return {"id": p.id, "status": p.status}
