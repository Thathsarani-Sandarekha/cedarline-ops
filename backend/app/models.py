"""Persistent business records. No LLM output is authoritative for these tables."""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.database import Base


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Lead(Base):
    __tablename__ = 'leads'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40))
    stage: Mapped[str] = mapped_column(String(30), nullable=False, default='new', server_default='new')
    source: Mapped[str] = mapped_column(String(50), nullable=False, default='manual')
    consent_to_contact: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default='false')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    enquiries: Mapped[list['EnquiryEvent']] = relationship(back_populates='lead')


class BuyerProfilePreferences(Base):
    """Broker-editable search criteria, stored separately to preserve existing lead rows."""
    __tablename__ = 'buyer_profile_preferences'
    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey('leads.id', ondelete='CASCADE'), primary_key=True)
    preferred_city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    max_price_usd: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now())


class EnquiryEvent(Base):
    __tablename__ = 'enquiry_events'
    __table_args__ = (UniqueConstraint('source', 'external_event_id', name='uq_enquiry_source_external_id'),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('leads.id', ondelete='RESTRICT'), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    external_event_id: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    lead: Mapped[Lead] = relationship(back_populates='enquiries')


class PropertyListing(Base):
    __tablename__ = 'property_listings'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    listing_ref: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    street_address: Mapped[str] = mapped_column(String(180), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state_code: Mapped[str] = mapped_column(String(2), nullable=False, default='TX')
    property_type: Mapped[str] = mapped_column(String(40), nullable=False, default='house')
    price_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    bedrooms: Mapped[int] = mapped_column(Integer, nullable=False)
    bathrooms: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default='available')
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index('ix_listings_city_price', 'city', 'price_usd'),)


class FollowUpTask(Base):
    __tablename__ = 'follow_up_tasks'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('leads.id', ondelete='RESTRICT'), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default='pending')
    assigned_to: Mapped[str] = mapped_column(String(80), nullable=False, default='broker')
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class TaskPriorityOverride(Base):
    """Explicit broker priority for a follow-up. Separate table keeps older demo DBs intact."""
    __tablename__ = 'task_priority_overrides'
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('follow_up_tasks.id', ondelete='CASCADE'), primary_key=True)
    priority: Mapped[str] = mapped_column(String(12), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                   server_default=func.now(), onupdate=func.now())


class WorkflowRun(Base):
    __tablename__ = 'workflow_runs'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('leads.id', ondelete='RESTRICT'), nullable=False, index=True)
    enquiry_event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('enquiry_events.id', ondelete='RESTRICT'), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default='awaiting_orchestration')
    state_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class AuditEvent(Base):
    __tablename__ = 'audit_events'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    actor: Mapped[str] = mapped_column(String(60), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Appointment(Base):
    __tablename__ = 'appointments'
    __table_args__ = (UniqueConstraint('property_listing_id', 'start_at', name='uq_property_appointment_slot'),
                      Index('uq_confirmed_broker_slot', 'start_at', unique=True,
                            sqlite_where=text("status = 'confirmed'"),
                            postgresql_where=text("status = 'confirmed'")),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('workflow_runs.id'), nullable=False, unique=True)
    property_listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('property_listings.id'), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default='confirmed')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SandboxOutbox(Base):
    __tablename__ = 'sandbox_outbox'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('workflow_runs.id'), nullable=False, unique=True)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default='approved_sandbox')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class MarketingDraft(Base):
    """Evidence-bound marketing copy; approval never publishes outside the sandbox."""
    __tablename__ = 'marketing_drafts'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('property_listings.id'), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    angle: Mapped[str] = mapped_column(String(30), nullable=False)
    headline: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default='pending_approval')
    decision_mode: Mapped[str] = mapped_column(String(20), nullable=False, default='scripted')
    model_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evidence_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BusinessKnowledge(Base):
    """Brokerage-maintained synthetic operating instructions, not public market evidence."""
    __tablename__ = 'business_knowledge'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(90), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(35), nullable=False)
    title: Mapped[str] = mapped_column(String(130), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class SyntheticMarketPoint(Base):
    __tablename__ = 'synthetic_market_points'
    __table_args__ = (UniqueConstraint('city', 'month', name='uq_market_city_month'),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    month: Mapped[str] = mapped_column(String(7), nullable=False)
    simulated_median_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    simulated_transactions: Mapped[int] = mapped_column(Integer, nullable=False)


class MarketReport(Base):
    __tablename__ = 'market_reports'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('property_listings.id'), nullable=False)
    audience: Mapped[str] = mapped_column(String(20), nullable=False)
    report_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AgentHandoff(Base):
    __tablename__ = 'agent_handoffs'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('workflow_runs.id'), nullable=True, index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    source_agent: Mapped[str] = mapped_column(String(60), nullable=False)
    target_agent: Mapped[str] = mapped_column(String(60), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AgentJob(Base):
    """Local database queue with crash lease recovery and unique deduplication keys."""
    __tablename__ = 'agent_jobs'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(String(45), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default='queued')
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(300))
    result_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class OperationsAlert(Base):
    __tablename__ = 'operations_alerts'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=new_uuid)
    alert_key: Mapped[str] = mapped_column(String(170), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default='normal')
    status: Mapped[str] = mapped_column(String(20), nullable=False, default='open')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
