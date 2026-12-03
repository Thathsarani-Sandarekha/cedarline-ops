import uuid
from app.database import get_db
from app.models import PropertyListing
from app.orchestration import extract_requirements
from app.reasoning import BuyerRequirements, ReasoningError, groq_extract_requirements
from app.config import Settings


def add_property(client, ref='DEMO-DAL-01', city='Dallas', price=450000, beds=3):
    session = next(client.app.dependency_overrides[get_db]())
    try:
        session.add(PropertyListing(listing_ref=ref, street_address='101 Fictional Oaks Way',
                                    city=city, price_usd=price, bedrooms=beds,
                                    bathrooms=2, status='available', state_code='TX', property_type='house'))
        session.commit()
    finally:
        session.close()


def enquiry(client, event='buyer-1', email='buyer1@example.test'):
    r = client.post('/api/v1/enquiries', json={
        'full_name': 'Test Buyer', 'email': email, 'external_event_id': event,
        'source': 'demo', 'consent_to_contact': False,
        'message': 'I want a three-bedroom house in Dallas under $500,000. I would like to view it this weekend.'})
    assert r.status_code == 201, r.text
    return r.json()['workflow_id']


def test_rule_extraction_is_labeled_and_bounded():
    r = extract_requirements('Three-bedroom house in Dallas, budget under $500,000; tour this weekend')
    assert r == {'city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3,
                 'viewing_requested': True, 'interpretation_mode': 'scripted_rules'}
    assert extract_requirements('call me') == {'city': None, 'max_price_usd': None,
        'min_bedrooms': None, 'viewing_requested': False, 'interpretation_mode': 'scripted_rules'}


def test_real_property_matching_and_workflow_trace(client):
    add_property(client)
    add_property(client, ref='OTHER-CITY', city='Plano', price=300000)
    add_property(client, ref='OVER-BUDGET', price=900000)
    add_property(client, ref='TOO-SMALL', beds=2)
    wid = enquiry(client)
    result = client.post(f'/api/v1/workflows/{wid}/run')
    assert result.status_code == 200, result.text
    body = result.json()
    assert body['status'] == 'awaiting_approval'
    state = body['state']
    assert [x['listing_ref'] for x in state['matches']] == ['DEMO-DAL-01']
    assert [x['agent'] for x in state['steps']] == ['Sales', 'Property Research', 'Executive Assistant']
    assert state['proposed_slot']
    assert state['executor'] in ('sequential_scripted_fallback', 'langgraph_scripted')
    assert client.post(f'/api/v1/workflows/{wid}/run').json()['state'] == state


def test_operator_approval_books_and_uses_sandbox_only(client):
    add_property(client)
    wid = enquiry(client)
    assert client.post(f'/api/v1/workflows/{wid}/run').status_code == 200
    approval = client.post(f'/api/v1/workflows/{wid}/approve')
    assert approval.status_code == 200, approval.text
    assert approval.json()['status'] == 'approved_sandbox'
    assert approval.json()['appointment_confirmed']
    assert client.post(f'/api/v1/workflows/{wid}/approve').status_code == 200
    bookings = client.get('/api/v1/appointments').json()
    outbox = client.get('/api/v1/outbox').json()
    assert len(bookings) == len(outbox) == 1
    assert outbox[0]['status'] == 'approved_sandbox'
    assert outbox[0]['recipient'] == 'buyer1@example.test'
    assert 'DEMO-DAL-01' in outbox[0]['body']


def test_conflict_blocks_second_booking_then_reschedule(client):
    add_property(client)
    first = enquiry(client, 'first', 'first@example.test')
    second = enquiry(client, 'second', 'second@example.test')
    for wid in (first, second):
        assert client.post(f'/api/v1/workflows/{wid}/run').status_code == 200
    first_slot = client.get(f'/api/v1/workflows/{first}').json()['state']['proposed_slot']
    assert client.post(f'/api/v1/workflows/{first}/approve').status_code == 200
    collision = client.post(f'/api/v1/workflows/{second}/approve')
    assert collision.status_code == 409
    assert len(client.get('/api/v1/outbox').json()) == 1
    refreshed = client.post(f'/api/v1/workflows/{second}/refresh-slot')
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()['state']['proposed_slot'] != first_slot
    assert client.post(f'/api/v1/workflows/{second}/approve').status_code == 200
    assert len(client.get('/api/v1/appointments').json()) == 2
    assert len(client.get('/api/v1/outbox').json()) == 2


def test_no_match_does_not_approve_or_book(client):
    wid = enquiry(client)
    run = client.post(f'/api/v1/workflows/{wid}/run').json()
    assert run['status'] == 'needs_follow_up'
    assert run['state']['matches'] == []
    assert client.post(f'/api/v1/workflows/{wid}/approve').status_code == 409
    assert client.get('/api/v1/outbox').json() == []


def test_unknown_workflow_returns_404(client):
    assert client.post(f'/api/v1/workflows/{uuid.uuid4()}/run').status_code == 404


def test_groq_schema_fails_closed_on_fabricated_fields():
    from pydantic import ValidationError
    import pytest
    with pytest.raises(ValidationError):
        BuyerRequirements.model_validate({'city': 'Dallas', 'max_price_usd': 500000,
                                          'min_bedrooms': 3, 'viewing_requested': True,
                                          'approve_booking': True})


def test_groq_configuration_requires_an_explicit_key(monkeypatch):
    import pytest
    monkeypatch.setattr('app.reasoning.get_settings', lambda: Settings(groq_api_key='', reasoning_mode='groq'))
    with pytest.raises(ReasoningError, match='GROQ_API_KEY'):
        groq_extract_requirements('Find me a home in Dallas')


def _fake_groq(monkeypatch, payloads):
    """Mock only the external API; still exercise real API/SQL/business services."""
    from app.config import Settings
    import app.reasoning as reasoning
    import app.orchestration as orchestration
    settings = Settings(reasoning_mode='groq', groq_api_key='test-only-not-real', groq_model='openai/gpt-oss-20b')
    monkeypatch.setattr(reasoning, 'get_settings', lambda: settings)
    monkeypatch.setattr(orchestration, 'get_settings', lambda: settings)
    calls = []

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload
        def raise_for_status(self):
            return None
        def json(self):
            import json
            return {'choices': [{'message': {'content': json.dumps(self.payload)}}]}

    def fake_post(url, **kwargs):
        assert url == 'https://api.groq.com/openai/v1/chat/completions'
        # Buyer extraction uses strict structured outputs for GPT-OSS.
        # The subsequent Property Research / Executive Assistant calls still
        # use ordinary JSON object mode. Verify each request independently.
        body = kwargs['json']
        if len(calls) == 0:
            format_spec = body['response_format']
            assert format_spec['type'] == 'json_schema'
            assert format_spec['json_schema']['name'] == 'buyer_requirements'
            assert format_spec['json_schema']['strict'] is True
            schema = format_spec['json_schema']['schema']
            assert schema['additionalProperties'] is False
            assert set(schema['required']) == set(schema['properties'])
            assert body['max_completion_tokens'] >= 700
        else:
            assert body['response_format'] == {'type': 'json_object'}
        calls.append(body)
        return FakeResponse(payloads[len(calls) - 1])

    monkeypatch.setattr(reasoning.httpx, 'post', fake_post)
    return calls


def test_three_specialist_model_decisions_are_verified_and_approved_only_by_human(client, monkeypatch):
    add_property(client, ref='DEMO-DAL-A', price=449000)
    add_property(client, ref='DEMO-DAL-B', price=475000, beds=4)
    calls = _fake_groq(monkeypatch, [
        {'city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3, 'viewing_requested': True},
        {'listing_ref': 'DEMO-DAL-B', 'reason_code': 'more_bedrooms'},
        {'slot_index': 1, 'reply_tone': 'friendly'},
    ])
    wid = enquiry(client, 'groq-three-specialists')
    response = client.post(f'/api/v1/workflows/{wid}/run')
    assert response.status_code == 200, response.text
    state = response.json()['state']
    assert state['executor'] in ('langgraph_groq', 'sequential_groq_fallback')
    assert state['llm_calls'] == len(calls) == 3
    assert state['selected_listing_ref'] == 'DEMO-DAL-B'
    assert state['proposed_listing_ref'] == 'DEMO-DAL-B'
    assert state['steps'][1]['result']['selection_reason_code'] == 'more_bedrooms'
    assert 'DEMO-DAL-B' in state['draft_message']
    assert 'Thank you for reaching out!' in state['draft_message']
    assert client.get('/api/v1/appointments').json() == []
    assert client.get('/api/v1/outbox').json() == []
    assert client.post(f'/api/v1/workflows/{wid}/approve').status_code == 200
    assert len(client.get('/api/v1/appointments').json()) == 1
    assert len(client.get('/api/v1/outbox').json()) == 1


def test_missing_information_routes_directly_to_human_followup(client, monkeypatch):
    calls = _fake_groq(monkeypatch, [
        {'city': 'Dallas', 'max_price_usd': None, 'min_bedrooms': None, 'viewing_requested': True},
    ])
    wid = enquiry(client, 'groq-missing')
    response = client.post(f'/api/v1/workflows/{wid}/run')
    assert response.status_code == 200, response.text
    assert response.json()['status'] == 'needs_follow_up'
    state = response.json()['state']
    assert len(calls) == 1
    assert state['llm_calls'] == 1
    assert [s['agent'] for s in state['steps']] == ['Sales', 'Executive Assistant']
    assert 'maximum budget' in state['draft_message']
    assert not state['proposed_slot']
    assert client.get('/api/v1/tasks').json()[0]['title'] == 'Review enquiry and follow up with buyer'
    assert client.post(f'/api/v1/workflows/{wid}/approve').status_code == 409


def test_hallucinated_property_ref_fails_closed_and_preserves_workflow(client, monkeypatch):
    add_property(client)
    _fake_groq(monkeypatch, [
        {'city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3, 'viewing_requested': True},
        {'listing_ref': 'FAKE-UNVERIFIED', 'reason_code': 'suitable_match'},
    ])
    wid = enquiry(client, 'groq-invalid-listing')
    response = client.post(f'/api/v1/workflows/{wid}/run')
    assert response.status_code == 502, response.text
    assert 'not returned by the verified database' in response.json()['detail']
    current = client.get(f'/api/v1/workflows/{wid}').json()
    assert current['status'] == 'awaiting_orchestration'
    assert current['state'] is None
    assert client.get('/api/v1/appointments').json() == []
    assert client.get('/api/v1/outbox').json() == []


def test_out_of_range_model_slot_fails_closed(client, monkeypatch):
    add_property(client)
    _fake_groq(monkeypatch, [
        {'city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3, 'viewing_requested': True},
        {'listing_ref': 'DEMO-DAL-01', 'reason_code': 'lowest_price'},
        {'slot_index': 5, 'reply_tone': 'concise'},
    ])
    # One slot remains, so deliberately remove all but first with monkeypatch to check bounds.
    import app.orchestration as orchestration
    real = orchestration.available_slots
    monkeypatch.setattr(orchestration, 'available_slots', lambda db, listing_id: real(db, listing_id)[:1])
    wid = enquiry(client, 'groq-invalid-slot')
    response = client.post(f'/api/v1/workflows/{wid}/run')
    assert response.status_code == 502
    assert 'outside the verified calendar options' in response.json()['detail']
    assert client.get('/api/v1/outbox').json() == []


def test_scripted_missing_requirements_never_invents_property_search(client):
    from app.orchestration import execute_buyer_workflow
    session = next(client.app.dependency_overrides[get_db]())
    try:
        result = execute_buyer_workflow(session, 'Hello, can you help me find a house?')
        assert result['llm_calls'] == 0
        assert result['matches'] == []
        assert result['proposed_slot'] is None
        assert len(result['steps']) == 2
    finally:
        session.close()
