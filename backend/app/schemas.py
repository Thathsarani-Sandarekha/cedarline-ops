import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class LeadInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    consent_to_contact: bool = False

    @field_validator('email')
    @classmethod
    def email_has_valid_shape(cls, value: str) -> str:
        # Lightweight input check; not proof of deliverability.
        value = value.strip().lower()
        if '@' not in value or '.' not in value.split('@')[-1] or ' ' in value:
            raise ValueError('Provide a valid email address')
        return value


class LeadCreate(LeadInput):
    source: str = Field(default='manual', min_length=2, max_length=50)


class LeadRead(LeadInput):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    stage: str
    source: str
    created_at: datetime
    updated_at: datetime


class BuyerProfileUpdate(LeadInput):
    """Editable CRM contact and optional broker-recorded buyer search criteria."""
    preferred_city: str | None = Field(default=None, max_length=80)
    max_price_usd: int | None = Field(default=None, ge=1, le=2_000_000_000)
    min_bedrooms: int | None = Field(default=None, ge=0, le=50)

    @field_validator('phone')
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None

    @field_validator('preferred_city')
    @classmethod
    def normalize_city(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None


class BuyerProfileRead(LeadRead):
    preferred_city: str | None = None
    max_price_usd: int | None = None
    min_bedrooms: int | None = None


class EnquiryCreate(LeadInput):
    source: str = Field(default='web_form', min_length=2, max_length=50)
    external_event_id: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=5, max_length=5000)


class EnquiryReceipt(BaseModel):
    event_id: uuid.UUID
    lead_id: uuid.UUID
    workflow_id: uuid.UUID
    workflow_status: str
    duplicate: bool


class PropertyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    listing_ref: str
    street_address: str
    city: str
    state_code: str
    property_type: str
    price_usd: int
    bedrooms: int
    bathrooms: int
    status: str
    notes: str | None


class WorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    lead_id: uuid.UUID
    status: str
    created_at: datetime


class DashboardSummary(BaseModel):
    leads: int
    new_leads: int
    available_listings: int
    pending_follow_ups: int
    awaiting_orchestration: int


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    lead_id: uuid.UUID
    title: str
    status: str
    assigned_to: str
    due_at: datetime | None


class WorkflowReplyCreate(BaseModel):
    """A customer reply, associated with an already-executed workflow."""
    external_event_id: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=5, max_length=5000)


class WorkflowReplyReceipt(BaseModel):
    event_id: uuid.UUID
    lead_id: uuid.UUID
    workflow_id: uuid.UUID
    parent_workflow_id: uuid.UUID
    workflow_status: str
    duplicate: bool


from typing import Literal

class MarketingCreate(BaseModel):
    listing_ref: str = Field(min_length=2, max_length=30)
    channel: Literal['listing', 'social', 'email', 'video_script', 'campaign'] = 'social'

class MarketingReview(BaseModel):
    action: Literal['approve', 'reject']


class JobCreate(BaseModel):
    kind: Literal['deadline_scan', 'daily_briefing', 'seller_campaign', 'resume_workflow']
    payload: dict = Field(default_factory=dict)
    idempotency_key: str = Field(min_length=8, max_length=160)

class ManualTaskCreate(BaseModel):
    lead_id: uuid.UUID
    title: str = Field(min_length=3, max_length=180)
    due_at: datetime | None = None

class KnowledgeUpdate(BaseModel):
    content: str = Field(min_length=20, max_length=4000)
