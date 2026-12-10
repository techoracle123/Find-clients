"""Pydantic schemas for API I/O."""
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ProspectCreate(BaseModel):
    business_name: str = Field(min_length=1)
    industry: str = ""
    country: str = ""
    city: str = ""
    website: str = ""
    email: str = ""
    phone: str = ""
    description: str = ""
    source: str = "manual"
    source_url: str = ""
    discovery_method: str = "manual"
    opportunity_hypothesis: str = ""
    decision_maker_role: str = ""
    tags: list[str] = []


class ProspectUpdate(BaseModel):
    business_name: Optional[str] = None
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[list[str]] = None
    feedback: Optional[str] = None
    decision_maker_role: Optional[str] = None
    verification_status: Optional[str] = None


class ProspectOut(BaseModel):
    id: int
    business_name: str
    industry: str
    country: str
    city: str
    website: str
    email: str
    phone: str
    description: str
    source: str
    source_url: str
    discovery_method: str
    verification_status: str
    status: str
    tags: list[str]
    notes: str
    opportunity_hypothesis: str
    decision_maker_role: str
    feedback: str
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    last_researched_at: Optional[datetime]
    latest_score: Optional[int] = None

    model_config = {"from_attributes": True}


class DiscoveryRequest(BaseModel):
    query: str = ""
    country: str = ""
    city: str = ""
    industry: str = ""
    urls: list[str] = []
    method: str = "manual_url"
    radius_m: int = Field(default=5000, ge=1000, le=15000)
    limit: int = Field(default=40, ge=1, le=80)


class OutreachRequest(BaseModel):
    channel: str = "email"
    style: str = "professional"


class ProposalRequest(BaseModel):
    title: str = ""
    currency: str = "NGN"
    estimate_low: float = 0
    estimate_high: float = 0
    requirements: str = ""


class FollowUpCreate(BaseModel):
    title: str = "Follow up"
    due_date: Optional[datetime] = None
    notes: str = ""


class ConversationCreate(BaseModel):
    channel: str = "email"
    direction: str = "inbound"
    message: str = ""


class PartnershipCreate(BaseModel):
    business_name: str
    partner_type: str = ""
    contact: str = ""
    notes: str = ""


class RevenueCreate(BaseModel):
    prospect_id: Optional[int] = None
    amount: float = 0
    currency: str = "NGN"
    description: str = ""


class SettingUpdate(BaseModel):
    key: str
    value: str


class AgentRunRequest(BaseModel):
    prospect_id: Optional[int] = None
    workflow: str = "full"  # full|hunter|analyst|scorer|outreach|demo|proposal|followup
