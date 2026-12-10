"""Prospect CRM: CRUD, search, filters, CSV import/export, duplicates."""
import csv
import io
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import OpportunityScore, Prospect
from app.schemas import ProspectCreate, ProspectOut, ProspectUpdate

router = APIRouter(tags=["prospects"])


def _with_score(db, p):
    latest = (db.query(OpportunityScore)
              .filter(OpportunityScore.prospect_id == p.id)
              .order_by(OpportunityScore.id.desc()).first())
    out = ProspectOut.model_validate(p)
    out.latest_score = latest.total if latest else None
    return out


@router.get("/prospects", response_model=list[ProspectOut])
def list_prospects(db: Session = Depends(get_db), search: str = "", status: str = "",
                   industry: str = "", country: str = "", limit: int = Query(100, le=500), offset: int = 0):
    q = db.query(Prospect)
    if search:
        q = q.filter(Prospect.business_name.ilike(f"%{search}%"))
    if status:
        q = q.filter(Prospect.status == status)
    if industry:
        q = q.filter(Prospect.industry.ilike(f"%{industry}%"))
    if country:
        q = q.filter(Prospect.country.ilike(f"%{country}%"))
    rows = q.order_by(Prospect.id.desc()).offset(offset).limit(limit).all()
    return [_with_score(db, p) for p in rows]


@router.post("/prospects", response_model=ProspectOut, status_code=201)
def create_prospect(payload: ProspectCreate, db: Session = Depends(get_db)):
    # Duplicate detection by website or name+city
    if payload.website:
        dup = db.query(Prospect).filter(Prospect.website == payload.website).first()
        if dup:
            raise HTTPException(409, f"Duplicate website — existing prospect #{dup.id} ({dup.business_name}).")
    dup = db.query(Prospect).filter(
        Prospect.business_name.ilike(payload.business_name),
        Prospect.city.ilike(payload.city or ""),
    ).first()
    if dup:
        raise HTTPException(409, f"Possible duplicate — existing prospect #{dup.id} ({dup.business_name}).")
    p = Prospect(**payload.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return _with_score(db, p)


@router.get("/prospects/{pid}", response_model=ProspectOut)
def get_prospect(pid: int, db: Session = Depends(get_db)):
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    return _with_score(db, p)


@router.patch("/prospects/{pid}", response_model=ProspectOut)
def update_prospect(pid: int, payload: ProspectUpdate, db: Session = Depends(get_db)):
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit(); db.refresh(p)
    return _with_score(db, p)


@router.delete("/prospects/{pid}")
def delete_prospect(pid: int, db: Session = Depends(get_db)):
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    db.delete(p); db.commit()
    return {"deleted": pid}


@router.get("/prospects/{pid}/profile")
def prospect_profile(pid: int, db: Session = Depends(get_db)):
    """Full profile: prospect + reports + scores + drafts + demos + proposals + followups + evidence."""
    from app.models import Demo, Evidence, FollowUp, OutreachDraft, Proposal, ResearchReport
    p = db.get(Prospect, pid)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    def rows(q):
        return [{"id": r.id, **{c.name: getattr(r, c.name) for c in r.__table__.columns if c.name not in ("prospect_id",)}}
                for r in q]
    return {
        "prospect": _with_score(db, p).model_dump(mode="json"),
        "reports": rows(db.query(ResearchReport).filter_by(prospect_id=pid).order_by(ResearchReport.id.desc()).all()),
        "scores": rows(db.query(OpportunityScore).filter_by(prospect_id=pid).order_by(OpportunityScore.id.desc()).all()),
        "drafts": rows(db.query(OutreachDraft).filter_by(prospect_id=pid).order_by(OutreachDraft.id.desc()).all()),
        "demos": rows(db.query(Demo).filter_by(prospect_id=pid).order_by(Demo.id.desc()).all()),
        "proposals": rows(db.query(Proposal).filter_by(prospect_id=pid).order_by(Proposal.id.desc()).all()),
        "followups": rows(db.query(FollowUp).filter_by(prospect_id=pid).order_by(FollowUp.id.desc()).all()),
        "evidence": rows(db.query(Evidence).filter_by(prospect_id=pid).order_by(Evidence.id.desc()).all()),
    }


@router.get("/export/prospects.csv")
def export_csv(db: Session = Depends(get_db)):
    rows = db.query(Prospect).order_by(Prospect.id).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "business_name", "industry", "country", "city", "website", "email", "phone",
                "status", "source", "source_url", "verification_status", "created_at"])
    for p in rows:
        w.writerow([p.id, p.business_name, p.industry, p.country, p.city, p.website, p.email, p.phone,
                    p.status, p.source, p.source_url, p.verification_status, p.created_at])
    return StreamingResponse(io.StringIO(buf.getvalue()), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=prospects.csv"})


@router.post("/import/prospects-csv")
async def import_csv_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = (await file.read()).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(content))
    created, skipped = 0, 0
    for row in reader:
        name = (row.get("business_name") or "").strip()
        if not name:
            skipped += 1; continue
        website = (row.get("website") or "").strip()
        if website and db.query(Prospect).filter(Prospect.website == website).first():
            skipped += 1; continue
        db.add(Prospect(
            business_name=name, industry=row.get("industry", ""), country=row.get("country", ""),
            city=row.get("city", ""), website=website, email=row.get("email", ""),
            phone=row.get("phone", ""), source="csv_import", discovery_method="csv_import",
        ))
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}
