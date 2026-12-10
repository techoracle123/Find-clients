"""Real analytics from database records only. No invented figures."""
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import (
    Conversation, Demo, FollowUp, OpportunityScore, OutreachDraft,
    Proposal, Prospect, Revenue,
)

router = APIRouter(tags=["analytics"])


@router.get("/analytics/overview")
def overview(db: Session = Depends(get_db)):
    total = db.query(Prospect).count()
    researched = db.query(Prospect).filter(Prospect.last_researched_at.isnot(None)).count()
    qualified = db.query(Prospect).filter(Prospect.status.in_(["qualified", "outreach_prepared", "contacted", "reply_received", "interested", "proposal_requested", "proposal_prepared", "negotiating", "won"])).count()
    contacted = db.query(Prospect).filter(Prospect.status.in_(["contacted", "reply_received", "interested", "proposal_requested", "proposal_prepared", "negotiating", "won"])).count()
    replies = db.query(Conversation).filter(Conversation.direction == "inbound").count()
    interested = db.query(Prospect).filter(Prospect.status == "interested").count()
    proposals = db.query(Proposal).count()
    won = db.query(Prospect).filter(Prospect.status == "won").count()
    lost = db.query(Prospect).filter(Prospect.status == "lost").count()
    revenue = db.query(func.coalesce(func.sum(Revenue.amount), 0)).scalar() or 0
    avg_score = db.query(func.coalesce(func.avg(OpportunityScore.total), 0)).scalar() or 0
    drafts = db.query(OutreachDraft).count()
    demos = db.query(Demo).count()
    due = db.query(FollowUp).filter(FollowUp.status == "pending").count()

    def conv(num, den):
        return round((num / den * 100), 1) if den else 0.0

    by_status = db.query(Prospect.status, func.count(Prospect.id)).group_by(Prospect.status).all()
    by_industry = db.query(Prospect.industry, func.count(Prospect.id)).group_by(Prospect.industry).all()
    by_country = db.query(Prospect.country, func.count(Prospect.id)).group_by(Prospect.country).all()
    by_source = db.query(Prospect.source, func.count(Prospect.id)).group_by(Prospect.source).all()
    score_dist = {"80-100": 0, "60-79": 0, "40-59": 0, "0-39": 0}
    for (t,) in db.query(OpportunityScore.total).all():
        if t >= 80: score_dist["80-100"] += 1
        elif t >= 60: score_dist["60-79"] += 1
        elif t >= 40: score_dist["40-59"] += 1
        else: score_dist["0-39"] += 1

    return {
        "total_prospects": total, "researched": researched, "qualified": qualified,
        "contacted": contacted, "replies": replies, "interested": interested,
        "proposals": proposals, "won": won, "lost": lost,
        "revenue_total": float(revenue), "avg_score": round(float(avg_score), 1),
        "outreach_drafts": drafts, "demos": demos, "followups_pending": due,
        "conversion": {
            "discovery_to_qualified_pct": conv(qualified, total),
            "qualified_to_contacted_pct": conv(contacted, qualified),
            "contacted_to_interested_pct": conv(interested, contacted),
            "interested_to_won_pct": conv(won, interested),
        },
        "by_status": [{"status": s, "count": c} for s, c in by_status],
        "by_industry": [{"industry": i or "(unknown)", "count": c} for i, c in by_industry],
        "by_country": [{"country": ctry or "(unknown)", "count": c} for ctry, c in by_country],
        "by_source": [{"source": s, "count": c} for s, c in by_source],
        "score_distribution": score_dist,
    }
