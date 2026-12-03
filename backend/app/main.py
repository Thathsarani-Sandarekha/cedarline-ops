import logging
from datetime import timezone
import uuid
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (Appointment, AuditEvent, FollowUpTask, Lead, PropertyListing,
                        SandboxOutbox, WorkflowRun, MarketingDraft)
from app.schemas import (DashboardSummary, EnquiryCreate, EnquiryReceipt, LeadCreate,
                         LeadRead, PropertyRead, TaskRead, WorkflowRead, WorkflowReplyCreate, WorkflowReplyReceipt, MarketingCreate, MarketingReview)
from app.services import (approve_workflow, dashboard_counts, intake_enquiry,
                          refresh_appointment_proposal, run_enquiry_workflow, workflow_detail, intake_workflow_reply)
from app.orchestration import LANGGRAPH_AVAILABLE
from app.marketing import create_draft, review_draft, as_dict as marketing_dict

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
logger = logging.getLogger('cedarline.api')

from app.advanced_api import router as advanced_router

app = FastAPI(title='Cedarline Ops', version='1.0.0',
              description='Local portfolio demo API with conditional LangGraph specialists, optional Groq decisions and sandbox-only approvals.')
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins,
                   allow_credentials=False, allow_methods=['GET', 'POST', 'PUT'],
                   allow_headers=['Content-Type'])
app.include_router(advanced_router)

from app.buyer_profile_api import router as buyer_profile_router
app.include_router(buyer_profile_router)

from app.hierarchical_api import router as hierarchical_router
app.include_router(hierarchical_router)


@app.get('/health')
def health():
    return {'status': 'ok', 'phase': 'local_mvp', 'agent_orchestration_enabled': LANGGRAPH_AVAILABLE, 'reasoning_mode': get_settings().reasoning_mode, 'groq_key_configured': bool(get_settings().groq_api_key)}


@app.get('/ready')
def ready(db: Session = Depends(get_db)):
    db.execute(text('SELECT 1'))
    return {'status': 'ready', 'database': 'connected'}


@app.get('/api/v1/dashboard', response_model=DashboardSummary)
def dashboard(db: Session = Depends(get_db)):
    return dashboard_counts(db)


@app.get('/api/v1/leads', response_model=list[LeadRead])
def list_leads(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return db.scalars(select(Lead).order_by(Lead.created_at.desc(), Lead.id).limit(limit)).all()


@app.post('/api/v1/leads', response_model=LeadRead, status_code=201)
def create_lead(request: LeadCreate, db: Session = Depends(get_db)):
    lead = Lead(**request.model_dump())
    db.add(lead)
    db.flush()
    db.add(AuditEvent(actor='operator', action='lead.created', entity_id=str(lead.id),
                      details={'source': request.source}))
    db.commit()
    db.refresh(lead)
    return lead


@app.get('/api/v1/leads/{lead_id}', response_model=LeadRead)
def get_lead(lead_id: uuid.UUID, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail='Lead not found')
    return lead


@app.get('/api/v1/leads/{lead_id}/tasks', response_model=list[TaskRead])
def list_lead_tasks(
    lead_id: uuid.UUID,
    limit: int = Query(200, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Return follow-up tasks belonging to an existing client."""
    if db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail='Lead not found')

    return db.scalars(
        select(FollowUpTask)
        .where(FollowUpTask.lead_id == lead_id)
        .order_by(FollowUpTask.created_at.desc(), FollowUpTask.id)
        .limit(limit)
    ).all()


@app.post('/api/v1/enquiries', response_model=EnquiryReceipt, status_code=201)
def create_enquiry(request: EnquiryCreate, db: Session = Depends(get_db)):
    return intake_enquiry(db, request)


@app.get('/api/v1/listings', response_model=list[PropertyRead])
def list_properties(city: str | None = None, max_price_usd: int | None = Query(None, ge=1),
                    min_bedrooms: int | None = Query(None, ge=0),
                    limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    query = select(PropertyListing).where(PropertyListing.status == 'available')
    if city:
        query = query.where(PropertyListing.city.ilike(city.strip()))
    if max_price_usd is not None:
        query = query.where(PropertyListing.price_usd <= max_price_usd)
    if min_bedrooms is not None:
        query = query.where(PropertyListing.bedrooms >= min_bedrooms)
    return db.scalars(query.order_by(PropertyListing.price_usd, PropertyListing.listing_ref).limit(limit)).all()


@app.get('/api/v1/workflows', response_model=list[WorkflowRead])
def list_workflows(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return db.scalars(select(WorkflowRun).order_by(WorkflowRun.created_at.desc(), WorkflowRun.id).limit(limit)).all()


@app.get('/api/v1/tasks', response_model=list[TaskRead])
def list_tasks(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return db.scalars(select(FollowUpTask).order_by(FollowUpTask.created_at.desc()).limit(limit)).all()


@app.post('/api/v1/workflows/{workflow_id}/replies', response_model=WorkflowReplyReceipt, status_code=201)
def receive_workflow_reply(workflow_id: uuid.UUID, request: WorkflowReplyCreate, db: Session = Depends(get_db)):
    return intake_workflow_reply(db, workflow_id, request)


@app.post('/api/v1/workflows/{workflow_id}/run')
def run_workflow(workflow_id: uuid.UUID, strategy: str = Query('multi', pattern='^(multi|single)$'),
                 db: Session = Depends(get_db)):
    return run_enquiry_workflow(db, workflow_id, strategy=strategy)


@app.get('/api/v1/workflows/{workflow_id}')
def get_workflow_detail(workflow_id: uuid.UUID, db: Session = Depends(get_db)):
    return workflow_detail(db, workflow_id)


@app.post('/api/v1/workflows/{workflow_id}/approve')
def approve_workflow_endpoint(workflow_id: uuid.UUID, db: Session = Depends(get_db)):
    return approve_workflow(db, workflow_id)


@app.post('/api/v1/workflows/{workflow_id}/refresh-slot')
def refresh_workflow_slot(workflow_id: uuid.UUID, db: Session = Depends(get_db)):
    return refresh_appointment_proposal(db, workflow_id)


@app.get('/api/v1/appointments')
def appointments(db: Session = Depends(get_db)):
    bookings = db.scalars(select(Appointment).order_by(Appointment.start_at)).all()
    return [{'id': str(b.id), 'workflow_id': str(b.workflow_id),
             'property_listing_id': str(b.property_listing_id),
             'start_at': b.start_at.replace(tzinfo=timezone.utc).isoformat() if b.start_at.tzinfo is None else b.start_at.isoformat(), 'status': b.status} for b in bookings]


@app.get('/api/v1/outbox')
def sandbox_outbox(db: Session = Depends(get_db)):
    records = db.scalars(select(SandboxOutbox).order_by(SandboxOutbox.created_at.desc())).all()
    return [{'id': str(b.id), 'workflow_id': str(b.workflow_id), 'recipient': b.recipient,
             'body': b.body, 'status': b.status} for b in records]


@app.get('/api/v1/marketing')
def list_marketing_drafts(db: Session = Depends(get_db)):
    records = db.scalars(select(MarketingDraft).order_by(MarketingDraft.created_at.desc(), MarketingDraft.id.desc())).all()
    return [marketing_dict(d) for d in records]


@app.post('/api/v1/marketing', status_code=201)
def new_marketing_draft(request: MarketingCreate, db: Session = Depends(get_db)):
    return create_draft(db, request)


@app.post('/api/v1/marketing/{draft_id}/review')
def marketing_review(draft_id: uuid.UUID, request: MarketingReview, db: Session = Depends(get_db)):
    return review_draft(db, draft_id, request.action)


@app.get('/api/v1/audit')
def audit_events(limit: int = Query(80, ge=1, le=250), db: Session = Depends(get_db)):
    events = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit)).all()
    return [{'id': str(e.id), 'actor': e.actor, 'action': e.action,
             'entity_id': e.entity_id, 'details': e.details,
             'created_at': e.created_at.isoformat()} for e in events]


@app.post('/api/v1/tasks/{task_id}/complete')
def complete_task(task_id: uuid.UUID, db: Session = Depends(get_db)):
    task = db.get(FollowUpTask, task_id)
    if task is None:
        raise HTTPException(404, 'Task not found')
    if task.status == 'completed':
        return {'id': str(task.id), 'status': task.status}
    if task.status != 'pending':
        raise HTTPException(409, 'Task cannot be completed from current state')
    task.status = 'completed'
    db.add(AuditEvent(actor='broker', action='task.completed', entity_id=str(task.id),
                      details={'lead_id': str(task.lead_id)}))
    db.commit()
    return {'id': str(task.id), 'status': task.status}
