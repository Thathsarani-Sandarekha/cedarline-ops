"""Extended local demo APIs. Not internet-facing; no end-user auth is supplied."""
import uuid
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agent_permissions import TOOL_ALLOWLIST, require_tool
from app.database import get_db
from app.market_intelligence import build_report, report_to_dict
from app.models import (AgentHandoff, AgentJob, AuditEvent, BusinessKnowledge,
                        FollowUpTask, TaskPriorityOverride, Lead, MarketReport, OperationsAlert)
from app.operations import assistant_briefing, enqueue_job, job_to_dict, run_due_jobs, scan_deadlines
from app.schemas import JobCreate, KnowledgeUpdate, ManualTaskCreate

router = APIRouter(prefix='/api/v1')

class MarketReportRequest(BaseModel):
    listing_ref: str = Field(min_length=3, max_length=30)
    audience: Literal['buyer', 'seller'] = 'buyer'


@router.get('/assistant/briefing')
def read_briefing(db: Session = Depends(get_db)):
    return assistant_briefing(db)


@router.post('/assistant/scan-deadlines')
def scan_now(db: Session = Depends(get_db)):
    return scan_deadlines(db)


@router.get('/assistant/alerts')
def alerts(db: Session = Depends(get_db)):
    records = db.scalars(select(OperationsAlert).order_by(OperationsAlert.created_at.desc()).limit(150)).all()
    return [{'id': str(a.id), 'category': a.category, 'message': a.message,
             'severity': a.severity, 'status': a.status} for a in records]


@router.post('/assistant/alerts/{alert_id}/ack')
def acknowledge_alert(alert_id: uuid.UUID, db: Session = Depends(get_db)):
    alert = db.get(OperationsAlert, alert_id)
    if not alert:
        raise HTTPException(404, 'Alert not found')
    if alert.status != 'acknowledged':
        alert.status = 'acknowledged'
        db.add(AuditEvent(actor='broker', action='alert.acknowledged', entity_id=str(alert.id), details={}))
        db.commit()
    return {'id': str(alert.id), 'status': alert.status}


@router.post('/tasks', status_code=201)
def add_followup_task(body: ManualTaskCreate, db: Session = Depends(get_db)):
    if db.get(Lead, body.lead_id) is None:
        raise HTTPException(404, 'Lead not found')
    require_tool('Sales', 'followup_request')
    row = FollowUpTask(lead_id=body.lead_id, title=body.title, due_at=body.due_at, assigned_to='broker')
    db.add(row); db.flush()
    db.add(AuditEvent(actor='Sales', action='followup.requested', entity_id=str(row.id),
                      details={'lead_id': str(body.lead_id), 'delivery': 'none'}))
    db.commit()
    return {'id': str(row.id), 'status': row.status, 'title': row.title}


class PriorityEdit(BaseModel):
    priority: Literal['high', 'medium', 'low']


@router.get('/task-priorities')
def task_priorities(db: Session = Depends(get_db)):
    """Overrides only; absent tasks keep automatic due-date based priority."""
    rows = db.scalars(select(TaskPriorityOverride)).all()
    return {str(row.task_id): row.priority for row in rows}


@router.put('/tasks/{task_id}/priority')
def change_task_priority(task_id: uuid.UUID, body: PriorityEdit,
                         db: Session = Depends(get_db)):
    task = db.get(FollowUpTask, task_id)
    if task is None:
        raise HTTPException(404, 'Task not found')
    record = db.get(TaskPriorityOverride, task_id)
    if record is None:
        record = TaskPriorityOverride(task_id=task_id, priority=body.priority)
        db.add(record)
    else:
        record.priority = body.priority
    db.add(AuditEvent(actor='broker', action='task.priority_changed',
                      entity_id=str(task_id), details={'priority': body.priority}))
    db.commit()
    return {'task_id': str(task_id), 'priority': body.priority}


@router.get('/research/reports')
def reports(db: Session = Depends(get_db)):
    records = db.scalars(select(MarketReport).order_by(MarketReport.created_at.desc(), MarketReport.id.desc()).limit(60)).all()
    return [report_to_dict(x) for x in records]


@router.post('/research/reports', status_code=201)
def create_report(request: MarketReportRequest, db: Session = Depends(get_db)):
    return build_report(db, request.listing_ref, request.audience)


@router.get('/knowledge')
def knowledge(db: Session = Depends(get_db)):
    require_tool('Marketing Agent', 'brand_read')
    items = db.scalars(select(BusinessKnowledge).order_by(BusinessKnowledge.category, BusinessKnowledge.slug)).all()
    return [{'slug': p.slug, 'title': p.title, 'category': p.category,
             'content': p.content, 'version': p.version} for p in items]


@router.put('/knowledge/{slug}')
def update_knowledge(slug: str, body: KnowledgeUpdate, db: Session = Depends(get_db)):
    # Local operator-only workflow; endpoint is NOT authenticated. Do not expose this server publicly.
    row = db.scalar(select(BusinessKnowledge).where(BusinessKnowledge.slug == slug))
    if not row:
        raise HTTPException(404, 'Knowledge entry not found')
    row.content = body.content
    row.version += 1
    db.add(AuditEvent(actor='local_operator', action='knowledge.updated', entity_id=slug,
                      details={'version': row.version, 'category': row.category}))
    db.commit()
    return {'slug': row.slug, 'version': row.version, 'title': row.title}


@router.get('/agents/permissions')
def permissions():
    return {name: sorted(tools) for name, tools in TOOL_ALLOWLIST.items()}


@router.get('/agents/handoffs')
def handoffs(limit: int = Query(80, ge=1, le=200), db: Session = Depends(get_db)):
    records = db.scalars(select(AgentHandoff).order_by(AgentHandoff.created_at.desc(), AgentHandoff.id.desc()).limit(limit)).all()
    return [{'id': str(h.id), 'workflow_id': str(h.workflow_id) if h.workflow_id else None,
             'job_id': str(h.job_id) if h.job_id else None, 'source_agent': h.source_agent,
             'target_agent': h.target_agent, 'purpose': h.purpose, 'payload': h.payload_json} for h in records]


@router.get('/agents/jobs')
def jobs(db: Session = Depends(get_db)):
    return [job_to_dict(j) for j in db.scalars(select(AgentJob).order_by(AgentJob.created_at.desc(), AgentJob.id.desc()).limit(70)).all()]


@router.post('/agents/jobs', status_code=201)
def create_job(body: JobCreate, db: Session = Depends(get_db)):
    if body.kind == 'seller_campaign' and not body.payload.get('listing_ref'):
        raise HTTPException(422, 'seller_campaign requires listing_ref')
    if body.kind == 'resume_workflow' and not body.payload.get('workflow_id'):
        raise HTTPException(422, 'resume_workflow requires workflow_id')
    return enqueue_job(db, body.kind, body.payload, body.idempotency_key)


@router.post('/agents/jobs/run-due')
def execute_queued_jobs(db: Session = Depends(get_db)):
    return {'executed': run_due_jobs(db), 'external_delivery': False}


@router.post('/assistant/tick')
def manual_operations_tick(db: Session = Depends(get_db)):
    from app.operations import schedule_local_operations
    enqueued = schedule_local_operations(db)
    completed = run_due_jobs(db)
    return {'scheduled': enqueued, 'executed': completed, 'external_delivery': False}


@router.get('/evaluations/offline')
def offline_evaluation_summary():
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / 'evals' / 'results' / 'offline_comparison.json'
    if not path.exists():
        raise HTTPException(404, 'Run the offline evaluator first to create its result artifact')
    return json.loads(path.read_text(encoding='utf-8'))


@router.post('/demo/appointment-conflict')
def demo_appointment_conflict(db: Session = Depends(get_db)):
    from app.conflict_demo import run_conflict_demo
    return run_conflict_demo(db)
