"""SQLAlchemy models — all persistent CRM records."""
from datetime import datetime
from sqlalchemy import (
    Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text,
)
from sqlalchemy.orm import relationship
from app.database import Base, utcnow

PIPELINE_STATUSES = [
    "new", "researching", "qualified", "outreach_prepared", "contacted",
    "reply_received", "interested", "not_interested", "proposal_requested",
    "proposal_prepared", "negotiating", "won", "lost", "opted_out",
]


class Prospect(Base):
    __tablename__ = "prospects"
    id = Column(Integer, primary_key=True)
    business_name = Column(String(300), nullable=False, index=True)
    industry = Column(String(200), default="")
    country = Column(String(120), default="")
    city = Column(String(120), default="")
    website = Column(String(500), default="")
    email = Column(String(300), default="")
    phone = Column(String(120), default="")
    social_links = Column(JSON, default=dict)
    description = Column(Text, default="")
    source = Column(String(200), default="manual")
    source_url = Column(String(800), default="")
    discovery_method = Column(String(200), default="manual")
    verification_status = Column(String(50), default="unverified")  # unverified|partially_verified|verified
    status = Column(String(50), default="new", index=True)
    tags = Column(JSON, default=list)
    notes = Column(Text, default="")
    opportunity_hypothesis = Column(Text, default="")
    decision_maker_role = Column(String(200), default="")
    feedback = Column(String(50), default="")  # useful|not_useful|incorrect|contacted|won|lost
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
    last_researched_at = Column(DateTime, nullable=True)
    last_seen_at = Column(DateTime, nullable=True)  # last time a discovery source re-found it

    reports = relationship("ResearchReport", back_populates="prospect", cascade="all, delete-orphan")
    scores = relationship("OpportunityScore", back_populates="prospect", cascade="all, delete-orphan")
    drafts = relationship("OutreachDraft", back_populates="prospect", cascade="all, delete-orphan")
    demos = relationship("Demo", back_populates="prospect", cascade="all, delete-orphan")
    proposals = relationship("Proposal", back_populates="prospect", cascade="all, delete-orphan")
    followups = relationship("FollowUp", back_populates="prospect", cascade="all, delete-orphan")
    evidence = relationship("Evidence", back_populates="prospect", cascade="all, delete-orphan")


class ResearchReport(Base):
    __tablename__ = "research_reports"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    summary = Column(Text, default="")
    findings = Column(JSON, default=list)
    website_analysis = Column(JSON, default=dict)
    recommended_service = Column(String(300), default="")
    confidence = Column(String(50), default="low")
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="reports")


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    finding = Column(Text, default="")
    evidence_text = Column(Text, default="")
    source_url = Column(String(800), default="")
    confidence = Column(String(20), default="unknown")  # verified|inferred|unknown
    impact = Column(Text, default="")
    recommendation = Column(Text, default="")
    category = Column(String(100), default="general")
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="evidence")


class OpportunityScore(Base):
    __tablename__ = "opportunity_scores"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    total = Column(Integer, default=0)
    breakdown = Column(JSON, default=dict)
    explanation = Column(Text, default="")
    priority = Column(String(30), default="low")
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="scores")


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    channel = Column(String(50), default="email")  # email|linkedin|whatsapp|instagram|video_script|audit
    style = Column(String(50), default="professional")
    subject = Column(String(500), default="")
    body = Column(Text, default="")
    status = Column(String(30), default="draft")  # draft|approved|sent|recorded|blocked
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="drafts")


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    channel = Column(String(50), default="email")
    direction = Column(String(20), default="inbound")  # inbound|outbound
    message = Column(Text, default="")
    classification = Column(String(50), default="unclear")
    created_at = Column(DateTime, default=utcnow)


class Demo(Base):
    __tablename__ = "demos"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String(300), default="")
    demo_type = Column(String(100), default="website")
    path = Column(String(800), default="")
    status = Column(String(30), default="draft")  # draft|approved|deployed
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="demos")


class Proposal(Base):
    __tablename__ = "proposals"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String(300), default="")
    content = Column(JSON, default=dict)
    currency = Column(String(10), default="NGN")
    estimate_low = Column(Float, default=0)
    estimate_high = Column(Float, default=0)
    status = Column(String(30), default="draft")
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="proposals")


class FollowUp(Base):
    __tablename__ = "follow_ups"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    title = Column(String(300), default="")
    due_date = Column(DateTime, nullable=True)
    status = Column(String(30), default="pending")  # pending|done|cancelled
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    prospect = relationship("Prospect", back_populates="followups")


class Partnership(Base):
    __tablename__ = "partnerships"
    id = Column(Integer, primary_key=True)
    business_name = Column(String(300), nullable=False)
    partner_type = Column(String(200), default="")
    contact = Column(String(300), default="")
    status = Column(String(30), default="new")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class Revenue(Base):
    __tablename__ = "revenue"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True)
    amount = Column(Float, default=0)
    currency = Column(String(10), default="NGN")
    description = Column(Text, default="")
    date = Column(DateTime, default=utcnow)
    created_at = Column(DateTime, default=utcnow)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id = Column(Integer, primary_key=True)
    agent_name = Column(String(100), index=True)
    prospect_id = Column(Integer, nullable=True)
    status = Column(String(30), default="success")  # success|failed|uncertain
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    error = Column(Text, default="")
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String(100), primary_key=True)
    value = Column(Text, default="")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    action = Column(String(200), index=True)
    details = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class Suppression(Base):
    __tablename__ = "suppressions"
    id = Column(Integer, primary_key=True)
    contact = Column(String(300), index=True)
    reason = Column(String(200), default="opt_out")
    created_at = Column(DateTime, default=utcnow)


class CommunicationLog(Base):
    __tablename__ = "communication_logs"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, nullable=True)
    channel = Column(String(50), default="email")
    status = Column(String(30), default="queued")  # queued|sent|blocked|failed
    details = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class BuyingSignal(Base):
    __tablename__ = "buying_signals"
    id = Column(Integer, primary_key=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True)
    signal_type = Column(String(100), default="")
    description = Column(Text, default="")
    source_url = Column(String(800), default="")
    created_at = Column(DateTime, default=utcnow)


class GmailProcessedMessage(Base):
    """Idempotency ledger for messages observed through Gmail inbox sync."""
    __tablename__ = "gmail_processed_messages"
    id = Column(Integer, primary_key=True)
    message_id = Column(String(300), nullable=False, unique=True, index=True)
    thread_id = Column(String(300), default="")
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True)
    classification = Column(String(50), default="")
    processed_at = Column(DateTime, default=utcnow)


class DiscoveryJob(Base):
    """One queued (market x industry x source) discovery task.

    Persisted so that discovery survives restarts: a job interrupted mid-run is
    recovered to "queued" instead of being lost, and completed jobs form the
    rotation history that stops the engine re-querying the same area forever.
    """
    __tablename__ = "discovery_jobs"
    id = Column(Integer, primary_key=True)
    source = Column(String(50), default="openstreetmap", index=True)
    city = Column(String(150), default="")
    country = Column(String(150), default="")
    region = Column(String(150), default="")  # state/province when configured
    industry = Column(String(150), default="")
    status = Column(String(20), default="queued", index=True)  # queued|running|done|failed|paused
    priority = Column(Integer, default=100)
    attempts = Column(Integer, default=0)
    candidates_found = Column(Integer, default=0)
    prospects_created = Column(Integer, default=0)
    duplicates_skipped = Column(Integer, default=0)
    last_error = Column(Text, default="")
    next_attempt_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)


class DiscoveryRun(Base):
    """A completed discovery cycle, for the live dashboard and daily reports."""
    __tablename__ = "discovery_runs"
    id = Column(Integer, primary_key=True)
    started_at = Column(DateTime, default=utcnow, index=True)
    finished_at = Column(DateTime, nullable=True)
    jobs_run = Column(Integer, default=0)
    candidates_found = Column(Integer, default=0)
    prospects_created = Column(Integer, default=0)
    duplicates_skipped = Column(Integer, default=0)
    errors = Column(Integer, default=0)
    note = Column(Text, default="")


class SourceState(Base):
    """Health of each external discovery source, shown honestly in the UI."""
    __tablename__ = "source_states"
    id = Column(Integer, primary_key=True)
    source = Column(String(50), nullable=False, unique=True, index=True)
    status = Column(String(20), default="unknown")  # ok|degraded|down|unknown
    consecutive_failures = Column(Integer, default=0)
    last_success_at = Column(DateTime, nullable=True)
    last_error_at = Column(DateTime, nullable=True)
    last_error = Column(Text, default="")
    last_results = Column(Integer, default=0)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class EngineState(Base):
    """Single-row coordination record: heartbeat lock + engine progress markers."""
    __tablename__ = "engine_state"
    id = Column(Integer, primary_key=True)
    owner = Column(String(120), default="")
    heartbeat_at = Column(DateTime, nullable=True)
    last_cycle_at = Column(DateTime, nullable=True)
    next_cycle_at = Column(DateTime, nullable=True)
    note = Column(Text, default="")
