"""Deterministic Executive Assistant, local durable job queue and sandbox alerts.

`python -m app.worker --loop` is an opt-in local foreground process. The FastAPI
service does NOT promise background execution without that worker running.
"""
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.agent_permissions import require_tool
from app.models import (AgentHandoff, AgentJob, Appointment, AuditEvent, FollowUpTask,
                        Lead, MarketingDraft, OperationsAlert, WorkflowRun, TaskPriorityOverride)


def now_utc():
    # SQLite stores naive timestamps in these demo tables; use naive UTC in DB comparisons.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _time(value):
    return value.replace(tzinfo=None) if value is not None and value.tzinfo else value


def assistant_briefing(db: Session, at: datetime | None = None) -> dict:
    require_tool('Executive Assistant', 'briefing_read')
    require_tool('Executive Assistant', 'task_read')
    require_tool('Executive Assistant', 'calendar_read')
    current = _time(at) if at else now_utc()
    tasks = db.scalars(select(FollowUpTask).where(FollowUpTask.status == 'pending')
        .order_by(FollowUpTask.due_at, FollowUpTask.created_at).limit(150)).all()
    upcoming = db.scalars(select(Appointment).where(Appointment.status == 'confirmed',
        Appointment.start_at >= current, Appointment.start_at <= current + timedelta(days=7))
        .order_by(Appointment.start_at).limit(40)).all()
    pending = db.scalars(select(WorkflowRun).where(WorkflowRun.status == 'awaiting_approval')
        .order_by(WorkflowRun.created_at).limit(30)).all()
    pending_marketing = db.scalar(select(func.count()).select_from(MarketingDraft)
        .where(MarketingDraft.status == 'pending_approval')) or 0
    overrides = {row.task_id: row.priority for row in db.scalars(select(TaskPriorityOverride)).all()}
    items = []
    for task in tasks:
        overdue = bool(task.due_at and _time(task.due_at) < current)
        due_soon = bool(task.due_at and _time(task.due_at) <= current + timedelta(days=2))
        lead = db.get(Lead, task.lead_id)
        priority = overrides.get(task.id) or ('high' if overdue or (lead and lead.stage == 'qualified' and due_soon) else 'medium' if due_soon else 'low')
        items.append({'id': str(task.id), 'title': task.title, 'lead_id': str(task.lead_id),
                      'lead_name': lead.full_name if lead else 'Unknown', 'due_at': task.due_at.isoformat() if task.due_at else None,
                      'priority': priority, 'overdue': overdue, 'due_soon': due_soon})
    order = {'high': 0, 'medium': 1, 'low': 2}
    items.sort(key=lambda item: (order[item['priority']], item['due_at'] or '9999'))
    return {'as_of_utc': current.isoformat() + 'Z', 'pending_task_count': len(tasks),
            'overdue_task_count': sum(item['overdue'] for item in items),
            'priority_tasks': items[:25],
            'upcoming_viewings': [{'id': str(a.id), 'workflow_id': str(a.workflow_id),
                                   'start_at': a.start_at.isoformat() + 'Z'} for a in upcoming],
            'pending_booking_approvals': [{'workflow_id': str(w.id), 'lead_id': str(w.lead_id)} for w in pending],
            'pending_marketing_approvals': pending_marketing,
            'recommended_actions': [
                'Review overdue or high-priority lead follow-ups' if any(t['priority'] == 'high' for t in items) else
                'Review upcoming tasks',
                'Review pending bookings and marketing drafts before approving external actions',
                'Check appointments before proposing new viewing times',
            ],
            'source': 'live_local_database', 'external_alerts_sent': False}


def scan_deadlines(db: Session, at: datetime | None = None) -> dict:
    require_tool('Executive Assistant', 'alert_write')
    now = _time(at) if at else now_utc()
    window_end = now + timedelta(hours=24)
    made = []
    tasks = db.scalars(select(FollowUpTask).where(FollowUpTask.status == 'pending',
        FollowUpTask.due_at.is_not(None), FollowUpTask.due_at <= window_end)).all()
    for t in tasks:
        late = _time(t.due_at) < now
        category = 'overdue_task' if late else 'upcoming_task'
        # Repeated scans use a stable key per task, category, and task due instant.
        key = f'{category}:{t.id}:{t.due_at.isoformat()}'
        if db.scalar(select(OperationsAlert.id).where(OperationsAlert.alert_key == key)):
            continue
        obj = OperationsAlert(alert_key=key, category=category,
            message=f'{"Overdue" if late else "Due soon"}: {t.title}', severity='high' if late else 'normal')
        db.add(obj); made.append(obj)
    bookings = db.scalars(select(Appointment).where(Appointment.status == 'confirmed',
        Appointment.start_at >= now, Appointment.start_at <= window_end)).all()
    for a in bookings:
        key = f'viewing_due:{a.id}:{a.start_at.isoformat()}'
        if db.scalar(select(OperationsAlert.id).where(OperationsAlert.alert_key == key)):
            continue
        obj = OperationsAlert(alert_key=key, category='viewing_due',
            message=f'Upcoming confirmed viewing at {a.start_at.isoformat()} UTC', severity='normal')
        db.add(obj); made.append(obj)
    db.flush()
    if made:
        db.add(AuditEvent(actor='Executive Assistant', action='alerts.scanned',
                          entity_id='local-operations', details={'new_alerts': len(made), 'notifications_sent': False}))
    db.commit()
    return {'new_alerts': len(made), 'external_notifications_sent': False}


JOB_TYPES = frozenset({'deadline_scan', 'daily_briefing', 'seller_campaign', 'resume_workflow'})


def enqueue_job(db: Session, kind: str, payload: dict, idempotency_key: str, run_after=None) -> dict:
    require_tool('Supervisor', 'queue_dispatch')
    if kind not in JOB_TYPES:
        raise HTTPException(422, 'Unsupported job kind')
    if not 8 <= len(idempotency_key) <= 160:
        raise HTTPException(422, 'idempotency_key must have 8–160 characters')
    existing = db.scalar(select(AgentJob).where(AgentJob.idempotency_key == idempotency_key))
    if existing:
        if existing.kind != kind or existing.payload_json != payload:
            raise HTTPException(409, 'Idempotency key reused with different operation')
        return job_to_dict(existing)
    row = AgentJob(kind=kind, payload_json=payload, idempotency_key=idempotency_key,
                   run_after=_time(run_after) if run_after else now_utc())
    try:
        db.add(row); db.flush()
        db.add(AuditEvent(actor='Supervisor', action='job.enqueued', entity_id=str(row.id),
                          details={'kind': kind, 'idempotency_key': idempotency_key}))
        db.commit()
    except IntegrityError:
        db.rollback()
        return enqueue_job(db, kind, payload, idempotency_key, run_after)
    return job_to_dict(row)


def job_to_dict(j: AgentJob) -> dict:
    return {'id': str(j.id), 'kind': j.kind, 'status': j.status, 'attempts': j.attempts,
            'max_attempts': j.max_attempts, 'run_after': j.run_after.isoformat(),
            'lease_until': j.lease_until.isoformat() if j.lease_until else None,
            'last_error': j.last_error, 'result': j.result_json, 'idempotency_key': j.idempotency_key}


def _execute_job(db: Session, job: AgentJob) -> dict:
    if job.kind == 'deadline_scan':
        return scan_deadlines(db)
    if job.kind == 'daily_briefing':
        return assistant_briefing(db)
    if job.kind == 'resume_workflow':
        from app.services import run_enquiry_workflow
        return run_enquiry_workflow(db, uuid.UUID(job.payload_json['workflow_id']),
                                    strategy=job.payload_json.get('strategy', 'multi'))
    if job.kind == 'seller_campaign':
        # This is a real, typed Research -> Marketing handoff; no fabricated facts.
        from app.market_intelligence import build_report
        from app.marketing import create_draft
        from app.schemas import MarketingCreate
        listing_ref = job.payload_json['listing_ref']
        report = build_report(db, listing_ref, 'seller', persist=False)
        require_tool('Property Research', 'handoff')
        require_tool('Marketing Agent', 'draft_write')
        db.add(AgentHandoff(job_id=job.id, source_agent='Property Research',
                            target_agent='Marketing Agent', purpose='seller_campaign',
                            payload_json={'listing_ref': listing_ref,
                                'comparable_refs': [r['listing_ref'] for r in report['comparables']],
                                'synthetic': True}))
        draft = create_draft(db, MarketingCreate(listing_ref=listing_ref, channel='campaign'), commit=False)
        # One transaction commits draft, handoff, and job success together.
        return {'market_report': report, 'marketing_draft_id': draft['id'],
                'approval_required': True, 'external_publication': False}
    raise ValueError('Unknown job kind')


def run_due_jobs(db: Session, limit: int = 10, at: datetime | None = None) -> list[dict]:
    """Manual/foreground worker: claim, lease, retry bounded errors, persist results.

    A transaction atomically updates a row only if its current state is claimable.
    Leases permit retry after a worker crashes; no external side effects occur.
    """
    require_tool('Supervisor', 'queue_dispatch')
    current = _time(at) if at else now_utc()
    rows = db.scalars(select(AgentJob).where(or_(
        (AgentJob.status == 'queued') & (AgentJob.run_after <= current),
        (AgentJob.status == 'running') & (AgentJob.lease_until <= current),
    )).order_by(AgentJob.run_after, AgentJob.created_at).limit(min(limit, 30))).all()
    results = []
    for row in rows:
        claimed = db.execute(update(AgentJob).where(AgentJob.id == row.id,
            or_((AgentJob.status == 'queued') & (AgentJob.run_after <= current),
                (AgentJob.status == 'running') & (AgentJob.lease_until <= current)))
            .values(status='running', attempts=AgentJob.attempts + 1,
                    lease_until=current + timedelta(minutes=3)))
        db.commit()
        if claimed.rowcount != 1:
            continue
        job = db.get(AgentJob, row.id)
        try:
            outcome = _execute_job(db, job)
            job.status = 'completed'
            job.result_json = outcome
            job.lease_until = None
            job.last_error = None
            db.add(AuditEvent(actor='Supervisor', action='job.completed', entity_id=str(job.id),
                details={'kind': job.kind, 'attempts': job.attempts}))
            db.commit()
        except Exception as exc:
            db.rollback()
            job = db.get(AgentJob, row.id)
            job.last_error = f'{type(exc).__name__}: {str(exc)[:220]}'
            job.lease_until = None
            if job.attempts >= job.max_attempts:
                job.status = 'failed'
            else:
                job.status = 'queued'
                job.run_after = current + timedelta(seconds=2 ** job.attempts * 15)
            db.add(AuditEvent(actor='Supervisor', action='job.retry_or_failed', entity_id=str(job.id),
                details={'kind': job.kind, 'attempts': job.attempts, 'state': job.status,
                         'error_type': type(exc).__name__}))
            db.commit()
        results.append(job_to_dict(db.get(AgentJob, row.id)))
    return results


def schedule_local_operations(db: Session, at: datetime | None = None) -> list[dict]:
    """Idempotently create today's briefing + hourly deadline scans when ticked."""
    current = _time(at) if at else now_utc()
    hour_key = current.strftime('%Y%m%dT%H')
    day_key = current.strftime('%Y%m%d')
    return [
        enqueue_job(db, 'daily_briefing', {}, f'daily-briefing-{day_key}'),
        enqueue_job(db, 'deadline_scan', {}, f'deadline-scan-{hour_key}'),
    ]
