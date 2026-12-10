"""Discovery: manual URL research (real fetch + evidence), CSV import lives in
prospects router. Search-engine scraping is intentionally NOT automated —
the owner supplies URLs/queries from permitted sources and the system
verifies each one. This is documented honestly in the UI."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.agents.analyst import AnalystAgent
from app.database import get_db
from app.models import Prospect
from app.research.website import analyse_website
from app.schemas import DiscoveryURLRequest

router = APIRouter(prefix="/api/discovery", tags=["discovery"])


@router.post("/research-url", status_code=201)
def research_url(payload: DiscoveryURLRequest, db: Session = Depends(get_db)):
    result = analyse_website(payload.url)
    name = payload.business_name or result["facts"].get("title") or payload.url
    p = Prospect(business_name=name, industry=payload.industry, country=payload.country,
                 city=payload.city, website=payload.url, source="url_research",
                 source_url=payload.url, discovery_method="url_research",
                 verification_status="partially_verified" if result["ok"] else "unverified",
                 opportunity_hypothesis="Created from URL research — verify before outreach.")
    db.add(p)
    db.commit()
    db.refresh(p)
    # Run analyst to persist evidence + report
    AnalystAgent().run(db, p)
    return {"prospect_id": p.id, "business_name": p.business_name,
            "research_ok": result["ok"], "error": result["error"],
            "evidence_count": len(result["evidence"])}
