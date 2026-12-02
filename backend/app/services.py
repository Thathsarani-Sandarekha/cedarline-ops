"""Deterministic business writes and approvals for the conditional agent workflow."""
import hashlib
import json
import uuid
from datetime import datetime, timedelta
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import (AgentHandoff, Appointment, AuditEvent, EnquiryEvent, FollowUpTask, Lead,
                        PropertyListing, SandboxOutbox, WorkflowRun)
from app.orchestration import execute_buyer_workflow, execute_single_agent_baseline, available_slot
from app.reasoning import ReasoningError
from app.agent_permissions import require_tool
from app.schemas import EnquiryCreate, EnquiryReceipt, WorkflowReplyCreate, WorkflowReplyReceipt


def _payload_hash(request: EnquiryCreate) -> str:
    raw = json.dumps(request.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def intake_enquiry(db: Session, request: EnquiryCreate) -> EnquiryReceipt:
    """At-least-once delivery safe via unique source/event key and transactional writes."""
    digest = _payload_hash(request)
    existing = db.scalar(select(EnquiryEvent).where(
        EnquiryEvent.source == request.source,
        EnquiryEvent.external_event_id == request.external_event_id,
    ))
    if existing:
        return _duplicate_receipt(db, existing, digest)

    lead = Lead(full_name=request.full_name, email=request.email,
                phone=request.phone, consent_to_contact=request.consent_to_contact,
                source=request.source)
    event = EnquiryEvent(lead=lead, source=request.source,
                         external_event_id=request.external_event_id,
                         message=request.message, payload_hash=digest)
    try:
        db.add_all([lead, event])
        db.flush()
        workflow = WorkflowRun(lead_id=lead.id, enquiry_event_id=event.id,
                               status='awaiting_orchestration')
        db.add_all([workflow, AuditEvent(actor='webhook', action='enquiry.received',
                         entity_id=str(event.id), details={'source': request.source, 'lead_id': str(lead.id)})])
        db.commit()
        return EnquiryReceipt(event_id=event.id, lead_id=lead.id, workflow_id=workflow.id,
                              workflow_status=workflow.status, duplicate=False)
    except IntegrityError:
        db.rollback()
        # Concurrent retry: another transaction may have committed the same event.
        existing = db.scalar(select(EnquiryEvent).where(
            EnquiryEvent.source == request.source,
            EnquiryEvent.external_event_id == request.external_event_id,
        ))
        if existing is None:
            raise HTTPException(status_code=409, detail='Conflicting write; retry request')
        return _duplicate_receipt(db, existing, digest)


def _duplicate_receipt(db: Session, existing: EnquiryEvent, digest: str) -> EnquiryReceipt:
    if existing.payload_hash != digest:
        raise HTTPException(status_code=409, detail='Event ID reused with different payload')
    workflow = db.scalar(select(WorkflowRun).where(WorkflowRun.enquiry_event_id == existing.id))
    if workflow is None:
        raise HTTPException(status_code=500, detail='Event exists without workflow record')
    return EnquiryReceipt(event_id=existing.id, lead_id=existing.lead_id,
                          workflow_id=workflow.id, workflow_status=workflow.status, duplicate=True)


def intake_workflow_reply(db: Session, parent_workflow_id: uuid.UUID, request: WorkflowReplyCreate) -> WorkflowReplyReceipt:
    """Persist one reply event and its child run; reuse the original lead.

    The existing EnquiryEvent uniqueness constraint makes webhook retries idempotent.
    No booking is changed or external message sent during intake.
    """
    digest = hashlib.sha256(json.dumps(
        {'parent_workflow_id': str(parent_workflow_id), 'message': request.message},
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    existing = db.scalar(select(EnquiryEvent).where(
        EnquiryEvent.source == 'workflow_reply',
        EnquiryEvent.external_event_id == request.external_event_id))
    if existing:
        if existing.payload_hash != digest:
            raise HTTPException(409, 'Reply event ID reused with different content or workflow')
        child = db.scalar(select(WorkflowRun).where(WorkflowRun.enquiry_event_id == existing.id))
        if child is None or (child.state_json or {}).get('parent_workflow_id') != str(parent_workflow_id):
            raise HTTPException(409, 'Reply does not match this workflow')
        return WorkflowReplyReceipt(event_id=existing.id, lead_id=existing.lead_id,
             workflow_id=child.id, parent_workflow_id=parent_workflow_id,
             workflow_status=child.status, duplicate=True)

    parent = db.get(WorkflowRun, parent_workflow_id)
    if parent is None:
        raise HTTPException(404, 'Parent workflow not found')
    if parent.status not in ('awaiting_approval', 'needs_follow_up', 'approved_sandbox') or not (parent.state_json or {}).get('requirements'):
        raise HTTPException(409, 'Run the current workflow first or use its latest revision')
    for candidate in db.scalars(select(WorkflowRun).where(WorkflowRun.lead_id == parent.lead_id)).all():
        if (candidate.state_json or {}).get('parent_workflow_id') == str(parent_workflow_id):
            raise HTTPException(409, 'This workflow already has a reply revision; open that revision')

    event = EnquiryEvent(lead_id=parent.lead_id, source='workflow_reply',
                         external_event_id=request.external_event_id, message=request.message,
                         payload_hash=digest)
    try:
        db.add(event)
        db.flush()
        child = WorkflowRun(lead_id=parent.lead_id, enquiry_event_id=event.id,
                            status='awaiting_orchestration',
                            state_json={'parent_workflow_id': str(parent_workflow_id),
                                        'prior_requirements': parent.state_json['requirements'],
                                        'reply_message': request.message})
        db.add(child)
        db.flush()
        # A pending (not yet approved) proposal must never be approved once its
        # customer supersedes it. Existing confirmed bookings remain unchanged.
        if parent.status == 'awaiting_approval':
            parent.status = 'superseded_by_reply'
        db.add(AuditEvent(actor='customer_sandbox', action='workflow.reply_received',
            entity_id=str(child.id), details={'parent_workflow_id': str(parent.id),
            'lead_id': str(parent.lead_id), 'event_id': str(event.id)}))
        db.commit()
        return WorkflowReplyReceipt(event_id=event.id, lead_id=parent.lead_id,
            workflow_id=child.id, parent_workflow_id=parent.id,
            workflow_status=child.status, duplicate=False)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(EnquiryEvent).where(
            EnquiryEvent.source == 'workflow_reply',
            EnquiryEvent.external_event_id == request.external_event_id))
        if existing and existing.payload_hash == digest:
            child = db.scalar(select(WorkflowRun).where(WorkflowRun.enquiry_event_id == existing.id))
            if child is not None:
                return WorkflowReplyReceipt(event_id=existing.id, lead_id=existing.lead_id,
                    workflow_id=child.id, parent_workflow_id=parent_workflow_id,
                    workflow_status=child.status, duplicate=True)
        raise HTTPException(409, 'Conflicting reply write; retry or use a new event ID')


def dashboard_counts(db: Session) -> dict[str, int]:
    def count(table, *filters):
        return db.scalar(select(func.count()).select_from(table).where(*filters)) or 0
    return {
        'leads': count(Lead),
        'new_leads': count(Lead, Lead.stage == 'new'),
        'available_listings': count(PropertyListing, PropertyListing.status == 'available'),
        'pending_follow_ups': count(FollowUpTask, FollowUpTask.status == 'pending'),
        'awaiting_orchestration': count(WorkflowRun, WorkflowRun.status == 'awaiting_orchestration'),
    }



def workflow_detail(db: Session, workflow_id: uuid.UUID) -> dict:
    workflow = db.get(WorkflowRun, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail='Workflow not found')
    lead = db.get(Lead, workflow.lead_id)
    return {'id': workflow.id, 'status': workflow.status, 'lead_id': lead.id,
            'lead_name': lead.full_name, 'lead_email': lead.email,
            'parent_workflow_id': (workflow.state_json or {}).get('parent_workflow_id'),
            'state': workflow.state_json,
            'appointment_confirmed': db.scalar(select(Appointment.id).where(
                Appointment.workflow_id == workflow.id)) is not None,
            'sandbox_message_approved': db.scalar(select(SandboxOutbox.id).where(
                SandboxOutbox.workflow_id == workflow.id)) is not None}


def run_enquiry_workflow(db: Session, workflow_id: uuid.UUID, strategy: str = 'multi', mode_override: str | None = None) -> dict:
    if strategy not in ('multi', 'single'):
        raise HTTPException(status_code=422, detail='Unknown orchestration strategy')
    w = db.get(WorkflowRun, workflow_id)
    if w is None:
        raise HTTPException(status_code=404, detail='Workflow not found')
    if w.status != 'awaiting_orchestration':
        return workflow_detail(db, workflow_id)  # repeated run cannot duplicate actions
    event = db.get(EnquiryEvent, w.enquiry_event_id)
    try:
        prior = (w.state_json or {}).get('prior_requirements')
        runner = execute_buyer_workflow if strategy == 'multi' else execute_single_agent_baseline
        state = (runner(db, event.message, prior_requirements=prior, mode_override=mode_override)
                 if strategy == 'multi' else runner(db, event.message, prior_requirements=prior))
    except ReasoningError as exc:
        db.add(AuditEvent(actor='orchestrator', action='workflow.model_error',
                          entity_id=str(w.id), details={'error_type': type(exc).__name__,
                          'retryable': True, 'external_delivery': False}))
        db.commit()  # retain awaiting_orchestration so a manual retry is safe
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if prior:
        state['parent_workflow_id'] = w.state_json['parent_workflow_id']
        state['prior_requirements'] = prior
        state['reply_message'] = event.message
    w.state_json = state
    w.status = 'awaiting_approval' if state.get('proposed_slot') else 'needs_follow_up'
    lead = db.get(Lead, w.lead_id)
    if state.get('matches'):
        lead.stage = 'qualified'
    if w.status == 'needs_follow_up':
        db.add(FollowUpTask(lead_id=lead.id, title='Review enquiry and follow up with buyer',
                            status='pending', assigned_to='broker'))
    # Persist cross-agent delegation with only approved task metadata.
    for before, after in zip(state.get('steps', []), state.get('steps', [])[1:]):
        if before['agent'] != after['agent']:
            require_tool(before['agent'], 'handoff') if strategy == 'multi' else None
            require_tool(after['agent'], 'listing_read' if after['agent'] == 'Property Research' else 'calendar_read') if strategy == 'multi' else None
            db.add(AgentHandoff(workflow_id=w.id, source_agent=before['agent'],
                target_agent=after['agent'], purpose=after['action'],
                payload_json={'workflow_id': str(w.id), 'lead_id': str(w.lead_id),
                              'approval_required': True, 'status': 'completed'}))
    for step in state.get('steps', []):
        db.add(AuditEvent(actor=step['agent'], action=step['action'], entity_id=str(w.id),
                          details=step['result']))
    db.add(AuditEvent(actor='orchestrator', action='workflow.executed', entity_id=str(w.id),
                      details={'executor': state['executor'], 'status': w.status}))
    db.commit()
    return workflow_detail(db, workflow_id)


def _approved_booking_message(listing: PropertyListing, slot: str) -> str:
    """Approved copy is factual, and must not describe a confirmed booking as proposed."""
    from zoneinfo import ZoneInfo
    local = datetime.fromisoformat(slot).astimezone(ZoneInfo('America/Chicago'))
    when = local.strftime('%A, %B %d at %I:%M %p') + ' Central Time'
    return (f'Your viewing of {listing.listing_ref} in {listing.city} '
            f'(${listing.price_usd:,}, {listing.bedrooms} bedrooms) is confirmed for {when}. '
            'This is a sandbox confirmation; no message has been sent.')


def approve_workflow(db: Session, workflow_id: uuid.UUID) -> dict:
    w = db.get(WorkflowRun, workflow_id)
    if w is None:
        raise HTTPException(status_code=404, detail='Workflow not found')
    if w.status == 'approved_sandbox':
        return workflow_detail(db, workflow_id)
    if w.status != 'awaiting_approval' or not w.state_json:
        raise HTTPException(status_code=409, detail='This workflow has no pending appointment proposal')
    state = w.state_json
    slot = state.get('proposed_slot')
    listing_ref = state.get('proposed_listing_ref')
    listing = db.scalar(select(PropertyListing).where(PropertyListing.listing_ref == listing_ref))
    if not slot or not listing or listing.status != 'available':
        raise HTTPException(status_code=409, detail='Listing or slot no longer available')
    start = datetime.fromisoformat(slot)
    # A local demo uses one broker calendar; no two buyers share the same hour.
    confirmed = db.scalars(select(Appointment).where(
        Appointment.status == 'confirmed', Appointment.start_at == start)).all()
    existing_booking = db.scalar(select(Appointment).join(WorkflowRun, Appointment.workflow_id == WorkflowRun.id)
        .where(WorkflowRun.lead_id == w.lead_id, Appointment.status == 'confirmed'))
    if any(other.id != (existing_booking.id if existing_booking else None) for other in confirmed):
        raise HTTPException(409, 'Viewing slot already taken. Refresh the proposed slot.')
    if existing_booking and not state.get('parent_workflow_id'):
        raise HTTPException(409, 'An existing booking requires a reply revision to reschedule')
    if existing_booking and existing_booking.start_at == start and existing_booking.property_listing_id == listing.id:
        raise HTTPException(409, 'New proposal does not change the existing appointment')
    if existing_booking:
        previous_w = db.get(WorkflowRun, existing_booking.workflow_id)
        # The existing booking remains untouched until this approval transaction.
        existing_booking.workflow_id = w.id
        existing_booking.property_listing_id = listing.id
        existing_booking.start_at = start
        previous_w.status = 'superseded_by_revision'
        old_message = db.scalar(select(SandboxOutbox).where(SandboxOutbox.workflow_id == previous_w.id))
        if old_message:
            old_message.status = 'superseded_sandbox'
    else:
        db.add(Appointment(workflow_id=w.id, property_listing_id=listing.id, start_at=start))
    lead = db.get(Lead, w.lead_id)
    db.add(SandboxOutbox(workflow_id=w.id, recipient=lead.email,
        body=_approved_booking_message(listing, slot), status='approved_sandbox'))
    w.status = 'approved_sandbox'
    lead.stage = 'viewing'
    # One pending broker follow-up per lead; a revision updates the date instead of
    # leaving behind a duplicate task for the canceled appointment.
    followup_title = f'Post-viewing follow-up for {lead.full_name}'
    viewing_followup = db.scalar(select(FollowUpTask).where(
        FollowUpTask.lead_id == lead.id, FollowUpTask.title == followup_title,
        FollowUpTask.status == 'pending'))
    if viewing_followup:
        viewing_followup.due_at = start + timedelta(days=1)
    else:
        db.add(FollowUpTask(lead_id=lead.id, title=followup_title, status='pending',
                            assigned_to='broker', due_at=start + timedelta(days=1)))
    db.add(AuditEvent(actor='broker', action=('appointment.rescheduled' if existing_booking else 'appointment.approved'),
        entity_id=str(w.id), details={'listing_ref': listing_ref, 'slot': slot,
        'previous_workflow_id': str(previous_w.id) if existing_booking else None,
        'notification': 'sandbox_only_no_delivery'}))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail='Appointment conflict; no booking or message was saved')
    return workflow_detail(db, workflow_id)


def refresh_appointment_proposal(db: Session, workflow_id: uuid.UUID) -> dict:
    w = db.get(WorkflowRun, workflow_id)
    if w is None:
        raise HTTPException(status_code=404, detail='Workflow not found')
    if w.status != 'awaiting_approval' or not w.state_json:
        raise HTTPException(status_code=409, detail='Only pending proposals may be refreshed')
    state = dict(w.state_json)
    listing = db.scalar(select(PropertyListing).where(
        PropertyListing.listing_ref == state.get('proposed_listing_ref')))
    if not listing:
        raise HTTPException(status_code=409, detail='Listing unavailable')
    new_slot = available_slot(db, listing.id)
    if not new_slot:
        raise HTTPException(status_code=409, detail='No available viewing slots')
    old_slot = state.get('proposed_slot')
    state['proposed_slot'] = new_slot
    # Keep the draft consistent with the new proposed appointment time.
    from zoneinfo import ZoneInfo
    local = datetime.fromisoformat(new_slot).astimezone(ZoneInfo('America/Chicago'))
    time_text = local.strftime('%A, %B %d at %I:%M %p') + ' Central Time'
    state['draft_message'] = (f'We found a possible match: {listing.listing_ref} in {listing.city} '
                              f'(${listing.price_usd:,}, {listing.bedrooms} bedrooms). '
                              f'Would you like to view it on {time_text}? This is a proposed appointment only.')
    state['steps'] = state.get('steps', []) + [{
        'agent': 'Executive Assistant', 'action': 'refresh_conflicting_slot',
        'result': {'old_slot': old_slot, 'new_slot': new_slot}}]
    w.state_json = state
    db.add(AuditEvent(actor='Executive Assistant', action='appointment.reproposed',
                      entity_id=str(w.id), details={'slot': new_slot}))
    db.commit()
    return workflow_detail(db, workflow_id)
