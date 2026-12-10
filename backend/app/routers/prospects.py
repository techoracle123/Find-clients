import csv
import io
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Prospect
from app.schemas import ProspectCreate, ProspectOut, ProspectUpdate

logger = logging.getLogger("clienthunter.prospects")
router = APIRouter(prefix="/api/prospects", tags=["prospects"])


def _with_score(db: Session, p: Prospect) -> dict:
    data = ProspectOut.model_validate(p).model_dump()
    if p.scores:
        latest = p.scores[-1]
        data["latest_score"] = latest.total
        data["latest_priority"] = latest.priority
    return data


def find_duplicate(db: Session, business_name: str, website: str = "", exclude_id: str = "") -> Prospect | None:
    q = db.query(Prospect).filter(Prospect.business_name.ilike(f"%{business_name.strip()}%"))
    if exclude_id:
        q = q.filter(Prospect.id != exclude_id)
    for cand in q.all():
        if cand.business_name.strip().lower() == business_name.strip().lower():
            return cand
        if website and cand.website and cand.website.rstrip("/").lower() == website.rstrip("/").lower():
            return cand
    return None


@router.get("", response_model=list[ProspectOut])
def list_prospects(db: Session = Depends(get_db), status: str = "", industry: str = "",
                   country: str = "", search: str = "", limit: int = Query(200, le=1000)):
    q = db.query(Prospect)
    if status:
        q = q.filter(Prospect.status == status)
    if industry:
        q = q.filter(Prospect.industry.ilike(f"%{industry}%"))
    if country:
        q = q.filter(Prospect.country.ilike(f"%{country}%"))
    if search:
        q = q.filter(Prospect.business_name.ilike(f"%{search}%"))
    return [_with_score(db, p) for p in q.order_by(Prospect.created_at.desc()).limit(limit).all()]


@router.post("", response_model=ProspectOut, status_code=201)
def create_prospect(payload: ProspectCreate, db: Session = Depends(get_db)):
    dup = find_duplicate(db, payload.business_name, payload.website)
    if dup:
        raise HTTPException(409, f"Possible duplicate of existing prospect '{dup.business_name}' (id {dup.id}).")
    p = Prospect(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return _with_score(db, p)


@router.get("/{prospect_id}", response_model=ProspectOut)
def get_prospect(prospect_id: str, db: Session = Depends(get_db)):
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    return _with_score(db, p)


@router.patch("/{prospect_id}", response_model=ProspectOut)
def update_prospect(prospect_id: str, payload: ProspectUpdate, db: Session = Depends(get_db)):
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    if payload.opted_out:
        p.status = "opted_out"
    db.commit()
    db.refresh(p)
    return _with_score(db, p)


@router.delete("/{prospect_id}")
def delete_prospect(prospect_id: str, db: Session = Depends(get_db)):
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    db.delete(p)
    db.commit()
    return {"deleted": prospect_id}


@router.get("/{prospect_id}/detail")
def prospect_detail(prospect_id: str, db: Session = Depends(get_db)):
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    return {
        "prospect": _with_score(db, p),
        "evidence": [{"id": e.id, "category": e.category, "finding": e.finding,
                      "evidence_text": e.evidence_text, "source_url": e.source_url,
                      "confidence": e.confidence, "impact": e.impact,
                      "recommendation": e.recommendation,
                      "created_at": e.created_at.isoformat() if e.created_at else None}
                     for e in p.evidence],
        "reports": [{"id": r.id, "summary": r.summary, "business_description": r.business_description,
                     "target_customers": r.target_customers, "digital_infrastructure": r.digital_infrastructure,
                     "weaknesses": r.weaknesses, "recommended_service": r.recommended_service,
                     "decision_maker_role": r.decision_maker_role, "approach_strategy": r.approach_strategy,
                     "created_at": r.created_at.isoformat() if r.created_at else None}
                    for r in p.reports],
        "scores": [{"id": s.id, "total": s.total, "breakdown": s.breakdown,
                    "explanation": s.explanation, "priority": s.priority,
                    "created_at": s.created_at.isoformat() if s.created_at else None}
                   for s in p.scores],
        "outreach": [{"id": o.id, "channel": o.channel, "style": o.style, "subject": o.subject,
                      "body": o.body, "status": o.status,
                      "created_at": o.created_at.isoformat() if o.created_at else None}
                     for o in p.outreach],
        "demos": [{"id": d.id, "title": d.title, "demo_type": d.demo_type, "status": d.status,
                   "path": d.path, "notes": d.notes,
                   "created_at": d.created_at.isoformat() if d.created_at else None}
                  for d in p.demos],
        "proposals": [{"id": pr.id, "title": pr.title, "currency": pr.currency, "amount": pr.amount,
                       "timeline": pr.timeline, "status": pr.status,
                       "created_at": pr.created_at.isoformat() if pr.created_at else None}
                      for pr in p.proposals],
        "followups": [{"id": f.id, "title": f.title, "due_date": f.due_date.isoformat() if f.due_date else None,
                       "status": f.status, "notes": f.notes} for f in p.followups],
        "notes": [{"id": n.id, "direction": n.direction, "channel": n.channel, "text": n.text,
                   "created_at": n.created_at.isoformat() if n.created_at else None}
                  for n in p.notes_log],
    }


@router.post("/{prospect_id}/notes")
def add_note(prospect_id: str, payload: dict, db: Session = Depends(get_db)):
    from app.models import ConversationNote
    p = db.get(Prospect, prospect_id)
    if not p:
        raise HTTPException(404, "Prospect not found.")
    note = ConversationNote(prospect_id=prospect_id, direction=payload.get("direction", "note"),
                            channel=payload.get("channel", "email"), text=payload.get("text", ""))
    db.add(note)
    db.commit()
    return {"id": note.id}


@router.post("/import-csv")
def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = file.file.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    created, skipped, errors = 0, 0, []
    for i, row in enumerate(reader, start=2):
        name = (row.get("business_name") or "").strip()
        if not name:
            errors.append(f"Row {i}: missing business_name")
            continue
        if find_duplicate(db, name, row.get("website", "")):
            skipped += 1
            continue
        p = Prospect(business_name=name, industry=row.get("industry", ""), country=row.get("country", ""),
                     city=row.get("city", ""), website=row.get("website", ""), source="csv_import",
                     discovery_method="csv_import", contact_email=row.get("contact_email", ""),
                     contact_phone=row.get("contact_phone", ""), notes=row.get("notes", ""))
        db.add(p)
        created += 1
    db.commit()
    return {"created": created, "skipped_duplicates": skipped, "errors": errors}


@router.get("/export-csv")
def export_csv(db: Session = Depends(get_db)):
    rows = db.query(Prospect).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "business_name", "industry", "country", "city", "website", "status",
                "contact_name", "contact_email", "contact_phone", "created_at"])
    for p in rows:
        w.writerow([p.id, p.business_name, p.industry, p.country, p.city, p.website, p.status,
                    p.contact_name, p.contact_email, p.contact_phone,
                    p.created_at.isoformat() if p.created_at else ""])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=prospects.csv"})
