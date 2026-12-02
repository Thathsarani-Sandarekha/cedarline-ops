"""Explicit operator-run demo: two actual buyers compete for a real free local slot.

Uses scripted agent decisions to ensure a repeatable conflict, while SQL constraints
and booking APIs remain identical to the optional live Groq path. No external sends.
"""
import uuid
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.schemas import EnquiryCreate
from app.services import (intake_enquiry, run_enquiry_workflow, approve_workflow,
                          refresh_appointment_proposal)


def run_conflict_demo(db: Session) -> dict:
    enquiries=[]
    for i in (1,2):
        req=EnquiryCreate(full_name=f'Synthetic Conflict Buyer {i}',
            email=f'conflict-{uuid.uuid4().hex[:8]}@example.test', source='conflict_demo',
            external_event_id=str(uuid.uuid4()), consent_to_contact=False,
            message='I need a three-bedroom house in Dallas under $500,000. Tour this weekend.')
        enquiries.append(intake_enquiry(db,req))
    ids=[x.workflow_id for x in enquiries]
    plans=[run_enquiry_workflow(db, wid, mode_override='scripted') for wid in ids]
    slots=[plan['state']['proposed_slot'] for plan in plans]
    if not all(slots) or slots[0] != slots[1]:
        raise HTTPException(409,'No identical available proposals; check demo listing and calendar capacity')
    approved_first=approve_workflow(db,ids[0])
    collision_blocked=False
    error=''
    try:
        approve_workflow(db,ids[1])
    except HTTPException as ex:
        collision_blocked=(ex.status_code==409)
        error=ex.detail
    if not collision_blocked:
        raise HTTPException(500,'Safety assertion failed: second booking was not blocked')
    refreshed=refresh_appointment_proposal(db,ids[1])
    confirmed_second=approve_workflow(db,ids[1])
    assert refreshed['state']['proposed_slot'] != slots[0]
    return {'kind':'synthetic_scripted_slot_conflict', 'first_workflow_id':str(ids[0]),
            'second_workflow_id':str(ids[1]),'shared_initial_slot':slots[0],
            'first_status':approved_first['status'], 'second_original_approval_blocked':True,
            'conflict_reason':error,'alternative_slot':refreshed['state']['proposed_slot'],
            'second_status':confirmed_second['status'], 'external_messages_sent':False,
            'note':'Two different CRM leads, real database bookings and human approval service; scripted agent choices for repeatability'}
