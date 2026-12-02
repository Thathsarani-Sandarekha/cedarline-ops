"""Resumption, human approval, state merge, and replay-safe reply events."""
import uuid

from app.database import get_db
from app.models import AuditEvent, EnquiryEvent, PropertyListing, WorkflowRun, Lead
from sqlalchemy import select, func


def _property(client, ref, price):
    session = next(client.app.dependency_overrides[get_db]())
    try:
        session.add(PropertyListing(listing_ref=ref, street_address=f'{ref} Fictional Way',
            city='Dallas', price_usd=price, bedrooms=3, bathrooms=2,
            status='available', state_code='TX', property_type='house'))
        session.commit()
    finally:
        session.close()


def _new_enquiry(client):
    response = client.post('/api/v1/enquiries', json={
        'full_name': 'Demo Jordan', 'email': 'jordan@example.test',
        'source': 'demo', 'external_event_id': str(uuid.uuid4()),
        'message': 'I want a three-bedroom house in Dallas under $500,000. Tour this weekend.',
        'consent_to_contact': False})
    assert response.status_code == 201, response.text
    return response.json()


def _reply(client, parent_id, event_id, message):
    return client.post(f'/api/v1/workflows/{parent_id}/replies', json={
        'external_event_id': event_id, 'message': message})


def test_approved_booking_stays_unchanged_until_reply_revision_is_approved(client):
    _property(client, 'SYN-01', 400000)
    _property(client, 'SYN-02', 570000)
    receipt = _new_enquiry(client)
    original = receipt['workflow_id']
    assert client.post(f'/api/v1/workflows/{original}/run').status_code == 200
    first_approval = client.post(f'/api/v1/workflows/{original}/approve')
    assert first_approval.status_code == 200, first_approval.text
    first_booking = client.get('/api/v1/appointments').json()[0]
    assert len(client.get('/api/v1/outbox').json()) == 1
    assert 'confirmed for' in client.get('/api/v1/outbox').json()[0]['body']

    message = 'Actually, my budget is now $600,000. Find better properties and reschedule the viewing.'
    new_event = str(uuid.uuid4())
    reply = _reply(client, original, new_event, message)
    assert reply.status_code == 201, reply.text
    body = reply.json()
    assert body['lead_id'] == receipt['lead_id']
    assert body['workflow_id'] != original
    assert body['parent_workflow_id'] == original
    assert body['duplicate'] is False
    revision = body['workflow_id']
    assert client.get('/api/v1/appointments').json()[0] == first_booking
    assert len(client.get('/api/v1/outbox').json()) == 1

    replay = _reply(client, original, new_event, message)
    assert replay.status_code == 201
    assert replay.json()['duplicate'] is True
    assert replay.json()['workflow_id'] == revision
    assert _reply(client, original, new_event, 'Actually, budget $800,000').status_code == 409
    assert _reply(client, original, str(uuid.uuid4()), message).status_code == 409

    updated = client.post(f'/api/v1/workflows/{revision}/run')
    assert updated.status_code == 200, updated.text
    state = updated.json()['state']
    assert state['requirements']['city'] == 'Dallas'
    assert state['requirements']['max_price_usd'] == 600000
    assert state['requirements']['min_bedrooms'] == 3
    assert state['requirements']['viewing_requested'] is True
    assert [x['listing_ref'] for x in state['matches']] == ['SYN-01', 'SYN-02']
    assert state['prior_requirements']['max_price_usd'] == 500000
    assert state['parent_workflow_id'] == original
    assert state['proposed_slot'] != first_booking['start_at']
    assert client.get('/api/v1/appointments').json()[0] == first_booking
    assert len(client.get('/api/v1/outbox').json()) == 1

    approved = client.post(f'/api/v1/workflows/{revision}/approve')
    assert approved.status_code == 200, approved.text
    assert approved.json()['status'] == 'approved_sandbox'
    bookings = client.get('/api/v1/appointments').json()
    assert len(bookings) == 1
    assert bookings[0]['id'] == first_booking['id']
    assert bookings[0]['workflow_id'] == revision
    assert bookings[0]['start_at'] != first_booking['start_at']
    outbox = client.get('/api/v1/outbox').json()
    assert len(outbox) == 2  # old and new approved sandbox messages remain auditable
    assert all('confirmed for' in item['body'] for item in outbox)
    assert sorted(item['status'] for item in outbox) == ['approved_sandbox', 'superseded_sandbox']
    assert client.get(f'/api/v1/workflows/{original}').json()['status'] == 'superseded_by_revision'
    assert client.post(f'/api/v1/workflows/{revision}/approve').status_code == 200
    assert len(client.get('/api/v1/outbox').json()) == 2
    session = next(client.app.dependency_overrides[get_db]())
    try:
        assert session.scalar(select(func.count()).select_from(Lead)) == 1
        assert session.scalar(select(func.count()).select_from(EnquiryEvent)) == 2
        assert session.scalar(select(func.count()).select_from(WorkflowRun)) == 2
        assert session.scalar(select(func.count()).select_from(AuditEvent).where(
            AuditEvent.action == 'appointment.rescheduled')) == 1
    finally:
        session.close()


def test_reply_supersedes_unapproved_proposal_and_preserves_old_requirements(client):
    _property(client, 'SYN-01', 400000)
    parent = _new_enquiry(client)['workflow_id']
    assert client.post(f'/api/v1/workflows/{parent}/run').json()['status'] == 'awaiting_approval'
    res = _reply(client, parent, str(uuid.uuid4()), 'My budget is now $600,000')
    assert res.status_code == 201
    assert client.get(f'/api/v1/workflows/{parent}').json()['status'] == 'superseded_by_reply'
    assert client.post(f'/api/v1/workflows/{parent}/approve').status_code == 409
    child = res.json()['workflow_id']
    state = client.post(f'/api/v1/workflows/{child}/run').json()['state']
    assert state['requirements']['max_price_usd'] == 600000
    assert state['requirements']['city'] == 'Dallas'
    assert state['requirements']['viewing_requested'] is True
    assert client.get('/api/v1/appointments').json() == []
    assert client.post(f'/api/v1/workflows/{child}/approve').status_code == 200
    assert len(client.get('/api/v1/appointments').json()) == 1


def test_reply_from_unexecuted_or_stale_revision_is_rejected(client):
    parent = _new_enquiry(client)['workflow_id']
    assert _reply(client, parent, str(uuid.uuid4()), 'Increase to $600,000').status_code == 409
    _property(client, 'SYN-01', 400000)
    client.post(f'/api/v1/workflows/{parent}/run')
    child = _reply(client, parent, str(uuid.uuid4()), 'Increase to $600,000').json()['workflow_id']
    assert _reply(client, parent, str(uuid.uuid4()), 'Increase to $700,000').status_code == 409
    assert _reply(client, child, str(uuid.uuid4()), 'Increase to $700,000').status_code == 409
    assert client.post(f'/api/v1/workflows/{child}/run').status_code == 200
    # A next reply may be sent to the most recently executed revision.
    assert _reply(client, child, str(uuid.uuid4()), 'Increase to $700,000').status_code == 201


def test_groq_reply_uses_delta_without_requalifying_as_new_customer(client, monkeypatch):
    from app.config import Settings
    import app.orchestration as orch
    import app.reasoning as reasoning
    monkeypatch.setattr(orch, 'get_settings', lambda: Settings(reasoning_mode='groq', groq_api_key='mock-only'))
    monkeypatch.setattr(reasoning, 'get_settings', lambda: Settings(reasoning_mode='groq', groq_api_key='mock-only'))
    responses = iter([
        {'city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3, 'viewing_requested': True},
        {'listing_ref': 'SYN-01', 'reason_code': 'lowest_price'},
        {'slot_index': 0, 'reply_tone': 'concise'},
        {'city': None, 'max_price_usd': 600000, 'min_bedrooms': None, 'viewing_requested': False},
        {'listing_ref': 'SYN-02', 'reason_code': 'suitable_match'},
        {'slot_index': 0, 'reply_tone': 'friendly'},
    ])
    def fake_groq(instructions, data, output_type):
        return output_type.model_validate(next(responses))
    monkeypatch.setattr(reasoning, '_groq_json', fake_groq)
    _property(client, 'SYN-01', 400000)
    _property(client, 'SYN-02', 570000)
    root = _new_enquiry(client)['workflow_id']
    root_run = client.post(f'/api/v1/workflows/{root}/run')
    assert root_run.status_code == 200
    client.post(f'/api/v1/workflows/{root}/approve')
    child = _reply(client, root, str(uuid.uuid4()), 'Increase my budget to $600,000 and reschedule').json()['workflow_id']
    result = client.post(f'/api/v1/workflows/{child}/run')
    assert result.status_code == 200, result.text
    state = result.json()['state']
    assert state['requirements']['city'] == 'Dallas'
    assert state['requirements']['min_bedrooms'] == 3
    assert state['requirements']['max_price_usd'] == 600000
    assert state['requirements']['viewing_requested'] is True
    assert state['executor'] in ('langgraph_groq', 'sequential_groq_fallback')
    assert state['llm_calls'] == 3
    assert state['selected_listing_ref'] == 'SYN-02'
