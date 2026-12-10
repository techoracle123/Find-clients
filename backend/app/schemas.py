from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ProspectCreate(BaseModel):
    business_name: str
    industry: str = ""
    country: str = ""
    city: str = ""
    website: str = ""
    source: str = "manual"
    source_url: str = ""
    discovery_method: str = "manual_entry"
    tags: str = ""
    notes: str = ""
    contact_name: str = ""
    contact_role: str = ""
    contact_email: str = ""
    contact_phone: str = ""
    opportunity_hypothesis: str = ""


class ProspectUpdate(BaseModel):
    business_name: Optional[str] = None
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    website: Optional[str] = None
    status: Optional[str] = None
    tags: Optional[str] = None
    notes: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    opportunity_hypothesis: Optional[str] = None
    opted_out: Optional[bool] = None
    feedback: Optional[str] = None
    verification_status: Optional[str] = None


class ProspectOut(BaseModel):
    id: str
    business_name: str
    industry: str
    country: str
    city: str
    website: str
    source: str
    source_url: str
    discovery_method: str
    verification_status: str
    status: str
    tags: str
    notes: str
    contact_name: str
    contact_role: str
    contact_email: str
    contact_phone: str
    opportunity_hypothesis: str
    opted_out: bool
    feedback: str
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    last_researched_at: Optional[datetime]
    latest_score: Optional[float] = None
    latest_priority: Optional[str] = None

    class Config:
        from_attributes = True


class ResearchRequest(BaseModel):
    website: Optional[str] = None


class OutreachRequest(BaseModel):
    channels: list[str] = Field(default_factory=lambda: ["email", "linkedin", "whatsapp"])
    styles: list[str] = Field(default_factory=lambda: ["professional"])


class DemoRequest(BaseModel):
    demo_type: str = "website"
    title: Optional[str] = None


class ProposalCreate(BaseModel):
    prospect_id: str
    title: str = ""
    currency: str = "NGN"
    amount: float = 0.0
    timeline: str = ""
    challenge: str = ""
    solution: str = ""
    scope: str = ""
    deliverables: str = ""
    stages: str = ""
    payment_milestones: str = ""
    maintenance: str = ""
    assumptions: str = ""
    exclusions: str = ""
    next_steps: str = ""


class ProposalUpdate(BaseModel):
    title: Optional[str] = None
    currency: Optional[str] = None
    amount: Optional[float] = None
    timeline: Optional[str] = None
    challenge: Optional[str] = None
    solution: Optional[str] = None
    scope: Optional[str] = None
    deliverables: Optional[str] = None
    stages: Optional[str] = None
    payment_milestones: Optional[str] = None
    maintenance: Optional[str] = None
    assumptions: Optional[str] = None
    exclusions: Optional[str] = None
    next_steps: Optional[str] = None
    status: Optional[str] = None


class FollowUpCreate(BaseModel):
    prospect_id: str
    title: str
    due_date: Optional[datetime] = None
    notes: str = ""


class FollowUpUpdate(BaseModel):
    title: Optional[str] = None
    due_date: Optional[datetime] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class PartnershipCreate(BaseModel):
    business_name: str
    partner_type: str = "agency"
    contact_name: str = ""
    contact_email: str = ""
    status: str = "identified"
    notes: str = ""


class PartnershipUpdate(BaseModel):
    business_name: Optional[str] = None
    partner_type: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class RevenueCreate(BaseModel):
    prospect_id: Optional[str] = None
    title: str
    amount: float
    currency: str = "NGN"


class NoteCreate(BaseModel):
    direction: str = "note"
    channel: str = "email"
    text: str


class AgentRunRequest(BaseModel):
    agent: str
    prospect_id: Optional[str] = None


class DiscoveryURLRequest(BaseModel):
    url: str
    business_name: Optional[str] = None
    industry: str = ""
    country: str = ""
    city: str = ""


class SettingsUpdate(BaseModel):
    values: dict[str, Any]


class OutreachUpdate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    status: Optional[str] = None
    style: Optional[str] = None
