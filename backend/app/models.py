import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


def uid():
    return str(uuid.uuid4())


def now():
    return datetime.now(timezone.utc)


PROSPECT_STATUSES = [
    "new", "researching", "qualified", "outreach_prepared", "contacted_by_owner",
    "reply_received", "interested", "not_interested", "proposal_requested",
    "proposal_prepared", "negotiating", "won", "lost", "opted_out",
]

CONFIDENCE_LEVELS = ["verified", "inferred", "unknown"]


class Prospect(Base):
    __tablename__ = "prospects"
    id = Column(String, primary_key=True, default=uid)
    business_name = Column(String, nullable=False, index=True)
    industry = Column(String, default="", index=True)
    country = Column(String, default="", index=True)
    city = Column(String, default="")
    website = Column(String, default="")
    source = Column(String, default="manual")
    source_url = Column(String, default="")
    discovery_method = Column(String, default="manual_entry")
    verification_status = Column(String, default="unverified")  # unverified|partially_verified|verified
    status = Column(String, default="new", index=True)
    tags = Column(String, default="")
    notes = Column(String, default="")
    contact_name = Column(String, default="")
    contact_role = Column(String, default="")
    contact_email = Column(String, default="")
    contact_phone = Column(String, default="")
    opportunity_hypothesis = Column(String, default="")
    opted_out = Column(Boolean, default=False)
    feedback = Column(String, default="")  # useful|not_useful|incorrect|already_contacted|won|lost
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    last_researched_at = Column(DateTime, nullable=True)

    evidence = relationship("Evidence", back_populates="prospect", cascade="all, delete-orphan")
    reports = relationship("ResearchReport", back_populates="prospect", cascade="all, delete-orphan")
    scores = relationship("OpportunityScore", back_populates="prospect", cascade="all, delete-orphan")
    outreach = relationship("OutreachDraft", back_populates="prospect", cascade="all, delete-orphan")
    demos = relationship("Demo", back_populates="prospect", cascade="all, delete-orphan")
    proposals = relationship("Proposal", back_populates="prospect", cascade="all, delete-orphan")
    followups = relationship("FollowUp", back_populates="prospect", cascade="all, delete-orphan")
    notes_log = relationship("ConversationNote", back_populates="prospect", cascade="all, delete-orphan")


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    category = Column(String, default="general")
    finding = Column(Text, default="")
    evidence_text = Column(Text, default="")
    source_url = Column(String, default="")
    confidence = Column(String, default="unknown")  # verified|inferred|unknown
    impact = Column(Text, default="")
    recommendation = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="evidence")


class ResearchReport(Base):
    __tablename__ = "research_reports"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    summary = Column(Text, default="")
    business_description = Column(Text, default="")
    target_customers = Column(Text, default="")
    digital_infrastructure = Column(Text, default="")
    weaknesses = Column(JSON, default=list)
    recommended_service = Column(String, default="")
    decision_maker_role = Column(String, default="")
    approach_strategy = Column(Text, default="")
    raw = Column(JSON, default=dict)
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="reports")


class OpportunityScore(Base):
    __tablename__ = "opportunity_scores"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    total = Column(Float, default=0.0)
    breakdown = Column(JSON, default=dict)
    explanation = Column(Text, default="")
    priority = Column(String, default="low")  # high|medium|low|deprioritise
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="scores")


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    channel = Column(String, default="email")  # email|linkedin|whatsapp|instagram|followup|video_script|audit
    style = Column(String, default="professional")
    subject = Column(String, default="")
    body = Column(Text, default="")
    status = Column(String, default="draft")  # draft|approved|sent_by_owner
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="outreach")


class Demo(Base):
    __tablename__ = "demos"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String, default="")
    demo_type = Column(String, default="website")
    status = Column(String, default="draft")  # draft|approved|deployed
    path = Column(String, default="")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="demos")


class Proposal(Base):
    __tablename__ = "proposals"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String, default="")
    currency = Column(String, default="NGN")
    amount = Column(Float, default=0.0)
    timeline = Column(String, default="")
    challenge = Column(Text, default="")
    solution = Column(Text, default="")
    scope = Column(Text, default="")
    deliverables = Column(Text, default="")
    stages = Column(Text, default="")
    payment_milestones = Column(Text, default="")
    maintenance = Column(Text, default="")
    assumptions = Column(Text, default="")
    exclusions = Column(Text, default="")
    next_steps = Column(Text, default="")
    status = Column(String, default="draft")  # draft|sent|accepted|rejected
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="proposals")


class FollowUp(Base):
    __tablename__ = "follow_ups"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String, default="")
    due_date = Column(DateTime, nullable=True, index=True)
    status = Column(String, default="pending")  # pending|done|cancelled
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="followups")


class Partnership(Base):
    __tablename__ = "partnerships"
    id = Column(String, primary_key=True, default=uid)
    business_name = Column(String, nullable=False)
    partner_type = Column(String, default="agency")
    contact_name = Column(String, default="")
    contact_email = Column(String, default="")
    status = Column(String, default="identified")  # identified|contacted|interested|active|declined
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=now)


class RevenueEntry(Base):
    __tablename__ = "revenue_entries"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=True)
    title = Column(String, default="")
    amount = Column(Float, default=0.0)
    currency = Column(String, default="NGN")
    created_at = Column(DateTime, default=now)


class ConversationNote(Base):
    __tablename__ = "conversation_notes"
    id = Column(String, primary_key=True, default=uid)
    prospect_id = Column(String, ForeignKey("prospects.id"), nullable=False, index=True)
    direction = Column(String, default="note")  # note|inbound|outbound
    channel = Column(String, default="email")
    text = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    prospect = relationship("Prospect", back_populates="notes_log")


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id = Column(String, primary_key=True, default=uid)
    agent_name = Column(String, nullable=False, index=True)
    prospect_id = Column(String, nullable=True, index=True)
    status = Column(String, default="completed")  # completed|failed|uncertain
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    error = Column(Text, default="")
    duration_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=now)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key = Column(String, primary_key=True)
    value = Column(Text, default="")
