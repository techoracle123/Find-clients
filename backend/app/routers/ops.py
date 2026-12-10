"""Outreach drafts, demos, proposals, follow-ups, partnerships, revenue,
analytics, settings, backup/restore, daily report."""
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.config import BACKUPS_DIR, settings
from app.database import get_db
from app.models import (AppSetting, Demo, FollowUp, OpportunityScore, OutreachDraft,
                        Partnership, Proposal, Prospect, RevenueEntry)
from app.schemas import (FollowUpCreate, FollowUpUpdate, PartnershipCreate,
                         PartnershipUpdate, ProposalCreate, ProposalUpdate,
                         RevenueCreate, SettingsUpdate, OutreachUpdate)

logger = logging.getLogger("clienthunter.ops")
router = APIRouter(tags=["ops"])


# ---------- Outreach ----------
@router.get("/api/outreach")
def list_outreach(prospect_id: str = "", db: Session = Depends(get_db)):
    q = db.query(OutreachDraft)
    if prospect_id:
        q = q.filter(OutreachDraft.prospect_id == prospect_id)
    return [{"id": o.id, "prospect_id": o.prospect_id, "channel": o.channel, "style": o.style,
             "subject": o.subject, "body": o.body, "status": o.status,
             "created_at": o.created_at.isoformat() if o.created_at else None}
            for o in q.order_by(OutreachDraft.created_at.desc()).all()]


@router.patch("/api/outreach/{draft_id}")
def update_outreach(draft_id: str, payload: OutreachUpdate, db: Session = Depends(get_db)):
    o = db.get(OutreachDraft, draft_id)
    if not o:
        raise HTTPException(404, "Draft not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(o, k, v)
    db.commit()
    return {"id": o.id, "status": o.status}


@router.delete("/api/outreach/{draft_id}")
def delete_outreach(draft_id: str, db: Session = Depends(get_db)):
    o = db.get(OutreachDraft, draft_id)
    if not o:
        raise HTTPException(404, "Draft not found.")
    db.delete(o)
    db.commit()
    return {"deleted": draft_id}


# ---------- Demos ----------
@router.get("/api/demos")
def list_demos(db: Session = Depends(get_db)):
    return [{"id": d.id, "prospect_id": d.prospect_id, "title": d.title, "demo_type": d.demo_type,
             "status": d.status, "path": d.path, "notes": d.notes,
             "created_at": d.created_at.isoformat() if d.created_at else None}
            for d in db.query(Demo).order_by(Demo.created_at.desc()).all()]


@router.get("/api/demos/{demo_id}/preview")
def demo_preview(demo_id: str, db: Session = Depends(get_db)):
    d = db.get(Demo, demo_id)
    if not d:
        raise HTTPException(404, "Demo not found.")
    index = Path(d.path) / "index.html"
    if not index.exists():
        raise HTTPException(404, "Demo files missing on disk.")
    return FileResponse(index, media_type="text/html")


@router.patch("/api/demos/{demo_id}")
def update_demo(demo_id: str, payload: dict, db: Session = Depends(get_db)):
    d = db.get(Demo, demo_id)
    if not d:
        raise HTTPException(404, "Demo not found.")
    if "status" in payload:
        d.status = payload["status"]
    if "title" in payload:
        d.title = payload["title"]
    db.commit()
    return {"id": d.id, "status": d.status}


# ---------- Proposals ----------
@router.get("/api/proposals")
def list_proposals(db: Session = Depends(get_db)):
    return [{"id": p.id, "prospect_id": p.prospect_id, "title": p.title, "currency": p.currency,
             "amount": p.amount, "timeline": p.timeline, "status": p.status,
             "challenge": p.challenge, "solution": p.solution, "scope": p.scope,
             "deliverables": p.deliverables, "stages": p.stages,
             "payment_milestones": p.payment_milestones, "maintenance": p.maintenance,
             "assumptions": p.assumptions, "exclusions": p.exclusions,
             "next_steps": p.next_steps,
             "created_at": p.created_at.isoformat() if p.created_at else None}
            for p in db.query(Proposal).order_by(Proposal.created_at.desc()).all()]


@router.post("/api/proposals", status_code=201)
def create_proposal(payload: ProposalCreate, db: Session = Depends(get_db)):
    if not db.get(Prospect, payload.prospect_id):
        raise HTTPException(404, "Prospect not found.")
    p = Proposal(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id}


@router.patch("/api/proposals/{proposal_id}")
def update_proposal(proposal_id: str, payload: ProposalUpdate, db: Session = Depends(get_db)):
    p = db.get(Proposal, proposal_id)
    if not p:
        raise HTTPException(404, "Proposal not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return {"id": p.id, "status": p.status}


@router.get("/api/proposals/{proposal_id}/pdf")
def proposal_pdf(proposal_id: str, db: Session = Depends(get_db)):
    from fpdf import FPDF
    p = db.get(Proposal, proposal_id)
    if not p:
        raise HTTPException(404, "Proposal not found.")
    prospect = db.get(Prospect, p.prospect_id)
    def safe(s: str) -> str:
        return (s or "").encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, safe(p.title or "Proposal"))
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, safe(f"Prepared for: {prospect.business_name if prospect else ''}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, safe(f"Estimate: {p.currency} {p.amount:,.0f} (estimate only - not an agreed price)"), new_x="LMARGIN", new_y="NEXT")
    for label, val in [("Challenge", p.challenge), ("Solution", p.solution), ("Scope", p.scope),
                       ("Deliverables", p.deliverables), ("Stages", p.stages),
                       ("Timeline", p.timeline), ("Payment milestones", p.payment_milestones),
                       ("Maintenance", p.maintenance), ("Assumptions", p.assumptions),
                       ("Exclusions", p.exclusions), ("Next steps", p.next_steps)]:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, safe(label), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 6, safe(val or "-"))
    out = BACKUPS_DIR / f"proposal-{p.id}.pdf"
    pdf.output(str(out))
    return FileResponse(out, media_type="application/pdf", filename=f"proposal-{p.id}.pdf")


# ---------- Follow-ups ----------
@router.get("/api/followups")
def list_followups(db: Session = Depends(get_db)):
    return [{"id": f.id, "prospect_id": f.prospect_id, "title": f.title,
             "due_date": f.due_date.isoformat() if f.due_date else None,
             "status": f.status, "notes": f.notes,
             "created_at": f.created_at.isoformat() if f.created_at else None}
            for f in db.query(FollowUp).order_by(FollowUp.due_date).all()]


@router.post("/api/followups", status_code=201)
def create_followup(payload: FollowUpCreate, db: Session = Depends(get_db)):
    if not db.get(Prospect, payload.prospect_id):
        raise HTTPException(404, "Prospect not found.")
    f = FollowUp(**payload.model_dump())
    db.add(f)
    db.commit()
    db.refresh(f)
    return {"id": f.id}


@router.patch("/api/followups/{followup_id}")
def update_followup(followup_id: str, payload: FollowUpUpdate, db: Session = Depends(get_db)):
    f = db.get(FollowUp, followup_id)
    if not f:
        raise HTTPException(404, "Follow-up not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(f, k, v)
    db.commit()
    return {"id": f.id, "status": f.status}


@router.delete("/api/followups/{followup_id}")
def delete_followup(followup_id: str, db: Session = Depends(get_db)):
    f = db.get(FollowUp, followup_id)
    if not f:
        raise HTTPException(404, "Follow-up not found.")
    db.delete(f)
    db.commit()
    return {"deleted": followup_id}


# ---------- Partnerships ----------
@router.get("/api/partnerships")
def list_partnerships(db: Session = Depends(get_db)):
    return [{"id": p.id, "business_name": p.business_name, "partner_type": p.partner_type,
             "contact_name": p.contact_name, "contact_email": p.contact_email,
             "status": p.status, "notes": p.notes,
             "created_at": p.created_at.isoformat() if p.created_at else None}
            for p in db.query(Partnership).order_by(Partnership.created_at.desc()).all()]


@router.post("/api/partnerships", status_code=201)
def create_partnership(payload: PartnershipCreate, db: Session = Depends(get_db)):
    p = Partnership(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id}


@router.patch("/api/partnerships/{partner_id}")
def update_partnership(partner_id: str, payload: PartnershipUpdate, db: Session = Depends(get_db)):
    p = db.get(Partnership, partner_id)
    if not p:
        raise HTTPException(404, "Partnership not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return {"id": p.id, "status": p.status}


@router.delete("/api/partnerships/{partner_id}")
def delete_partnership(partner_id: str, db: Session = Depends(get_db)):
    p = db.get(Partnership, partner_id)
    if not p:
        raise HTTPException(404, "Partnership not found.")
    db.delete(p)
    db.commit()
    return {"deleted": partner_id}


# ---------- Revenue ----------
@router.get("/api/revenue")
def list_revenue(db: Session = Depends(get_db)):
    return [{"id": r.id, "prospect_id": r.prospect_id, "title": r.title, "amount": r.amount,
             "currency": r.currency, "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in db.query(RevenueEntry).order_by(RevenueEntry.created_at.desc()).all()]


@router.post("/api/revenue", status_code=201)
def create_revenue(payload: RevenueCreate, db: Session = Depends(get_db)):
    r = RevenueEntry(**payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id}


# ---------- Analytics ----------
@router.get("/api/analytics")
def analytics(db: Session = Depends(get_db)):
    total = db.query(func.count(Prospect.id)).scalar() or 0
    by_status = dict(db.query(Prospect.status, func.count(Prospect.id)).group_by(Prospect.status).all())
    by_industry = dict(db.query(Prospect.industry, func.count(Prospect.id)).group_by(Prospect.industry).all())
    by_country = dict(db.query(Prospect.country, func.count(Prospect.id)).group_by(Prospect.country).all())
    by_source = dict(db.query(Prospect.source, func.count(Prospect.id)).group_by(Prospect.source).all())
    scores = [s.total for s in db.query(OpportunityScore).all()]
    revenue = db.query(func.coalesce(func.sum(RevenueEntry.amount), 0)).scalar() or 0
    qualified = by_status.get("qualified", 0) + by_status.get("outreach_prepared", 0) + \
        by_status.get("contacted_by_owner", 0) + by_status.get("interested", 0)
    contacted = by_status.get("contacted_by_owner", 0) + by_status.get("reply_received", 0) + \
        by_status.get("interested", 0) + by_status.get("proposal_requested", 0) + \
        by_status.get("proposal_prepared", 0) + by_status.get("negotiating", 0) + by_status.get("won", 0)
    replies = by_status.get("reply_received", 0) + by_status.get("interested", 0) + \
        by_status.get("proposal_requested", 0) + by_status.get("proposal_prepared", 0) + \
        by_status.get("negotiating", 0) + by_status.get("won", 0)
    won = by_status.get("won", 0)
    proposals = db.query(func.count(Proposal.id)).scalar() or 0
    researched = db.query(func.count(Prospect.id)).filter(Prospect.last_researched_at.isnot(None)).scalar() or 0
    return {
        "total_prospects": total, "researched": researched, "qualified": qualified,
        "contacted": contacted, "replies": replies, "interested": by_status.get("interested", 0),
        "proposals": proposals, "won": won, "lost": by_status.get("lost", 0),
        "opted_out": by_status.get("opted_out", 0), "revenue": float(revenue),
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
        "conversion_contact_to_reply": round(replies / contacted * 100, 1) if contacted else 0,
        "conversion_reply_to_won": round(won / replies * 100, 1) if replies else 0,
        "by_status": by_status, "by_industry": by_industry, "by_country": by_country,
        "by_source": by_source,
        "score_distribution": {"high": sum(1 for s in scores if s >= 80),
                               "medium": sum(1 for s in scores if 60 <= s < 80),
                               "low": sum(1 for s in scores if 40 <= s < 60),
                               "deprioritise": sum(1 for s in scores if s < 40)},
    }


@router.get("/api/dashboard/overview")
def overview(db: Session = Depends(get_db)):
    a = analytics(db)
    recent = db.query(Prospect).order_by(Prospect.created_at.desc()).limit(5).all()
    top_scores = db.query(OpportunityScore).order_by(OpportunityScore.total.desc()).limit(5).all()
    due = db.query(FollowUp).filter(FollowUp.status == "pending").order_by(FollowUp.due_date).limit(5).all()
    return {
        **a,
        "recent_discoveries": [{"id": p.id, "business_name": p.business_name, "industry": p.industry,
                                "country": p.country, "status": p.status} for p in recent],
        "priority_opportunities": [{"prospect_id": s.prospect_id, "total": s.total, "priority": s.priority}
                                   for s in top_scores],
        "upcoming_followups": [{"id": f.id, "prospect_id": f.prospect_id, "title": f.title,
                                "due_date": f.due_date.isoformat() if f.due_date else None} for f in due],
        "drafts_awaiting_approval": db.query(func.count(OutreachDraft.id)).filter(
            OutreachDraft.status == "draft").scalar() or 0,
    }


@router.get("/api/daily-report")
def daily_report(db: Session = Depends(get_db)):
    a = analytics(db)
    top = db.query(OpportunityScore).order_by(OpportunityScore.total.desc()).limit(5).all()
    due = db.query(FollowUp).filter(FollowUp.status == "pending").all()
    lines = [
        "CLIENTHUNTER AI — Daily Intelligence Report",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        f"Total prospects: {a['total_prospects']} | Researched: {a['researched']} | Qualified: {a['qualified']}",
        f"Contacted (owner-recorded): {a['contacted']} | Replies: {a['replies']} | Won: {a['won']}",
        f"Revenue recorded: {a['revenue']:,.0f} | Avg score: {a['avg_score']}",
        "",
        "Strongest prospects:",
    ]
    for s in top:
        p = db.get(Prospect, s.prospect_id)
        lines.append(f"- {p.business_name if p else s.prospect_id}: {s.total:.0f}/100 ({s.priority})")
    lines += ["", f"Follow-ups pending: {len(due)}"]
    for f in due[:10]:
        lines.append(f"- {f.title} (due: {f.due_date.isoformat() if f.due_date else 'unscheduled'})")
    lines += ["", "Note: This report contains only real database records. No figures are invented."]
    return PlainTextResponse("\n".join(lines))


# ---------- Settings ----------
@router.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    rows = db.query(AppSetting).all()
    data = {r.key: r.value for r in rows}
    return {"values": data, "defaults": {
        "ollama_url": settings.ollama_url, "ollama_model": settings.ollama_model,
        "default_currency": settings.default_currency,
        "revenue_target_monthly": settings.revenue_target_monthly,
        "target_industries": "real estate, schools, hotels, logistics, agencies, retail",
        "target_countries": "Nigeria, United Kingdom, United States",
    }}


@router.post("/api/settings")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    for k, v in payload.values.items():
        row = db.get(AppSetting, str(k))
        if row:
            row.value = str(v)
        else:
            db.add(AppSetting(key=str(k), value=str(v)))
    db.commit()
    return {"updated": list(payload.values.keys())}


# ---------- Backup / restore ----------
def _db_path() -> Path:
    url = settings.database_url
    return Path(url.replace("sqlite:///", ""))


@router.post("/api/backup")
def backup():
    src = _db_path()
    if not src.exists():
        raise HTTPException(404, "Database file not found.")
    dest = BACKUPS_DIR / f"clienthunter-backup-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.db"
    shutil.copy2(src, dest)
    return {"backup": str(dest), "size_bytes": dest.stat().st_size}


@router.get("/api/backups")
def list_backups():
    return [{"name": p.name, "size_bytes": p.stat().st_size,
             "modified": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()}
            for p in sorted(BACKUPS_DIR.glob("*.db"))]


@router.post("/api/restore")
def restore(payload: dict):
    name = Path(payload.get("backup", "")).name
    src = BACKUPS_DIR / name
    if not src.exists():
        raise HTTPException(404, "Backup not found.")
    dest = _db_path()
    safety = BACKUPS_DIR / f"pre-restore-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.db"
    if dest.exists():
        shutil.copy2(dest, safety)
    shutil.copy2(src, dest)
    return {"restored_from": str(src), "safety_backup": str(safety),
            "warning": "Restart the backend for the restored database to take effect."}
