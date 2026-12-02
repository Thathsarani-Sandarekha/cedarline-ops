import uuid


def test_health_exposes_actual_execution_mode(client):
    r = client.get('/health')
    assert r.status_code == 200
    assert isinstance(r.json()['agent_orchestration_enabled'], bool)
    assert r.json()['reasoning_mode'] in ('scripted', 'groq')


def test_readiness_checks_database(client):
    response = client.get('/ready')
    assert response.status_code == 200
    assert response.json()['database'] == 'connected'


def test_initial_dashboard_is_empty(client):
    r = client.get('/api/v1/dashboard')
    assert r.status_code == 200
    assert r.json() == {'leads': 0, 'new_leads': 0, 'available_listings': 0,
                        'pending_follow_ups': 0, 'awaiting_orchestration': 0}


def test_create_and_read_lead(client):
    r = client.post('/api/v1/leads', json={'full_name': 'Synthetic Buyer', 'email': 'Buyer@Example.Test'})
    assert r.status_code == 201, r.text
    lead = r.json()
    assert lead['email'] == 'buyer@example.test'
    assert lead['consent_to_contact'] is False
    assert client.get(f"/api/v1/leads/{lead['id']}").status_code == 200
    assert client.get('/api/v1/dashboard').json()['leads'] == 1


def test_invalid_lead_data_rejected(client):
    r = client.post('/api/v1/leads', json={'full_name': 'X', 'email': 'not_an_email'})
    assert r.status_code == 422


def test_missing_lead_returns_404(client):
    assert client.get('/api/v1/leads/' + str(uuid.uuid4())).status_code == 404


def sample_enquiry(event='evt-01'):
    return {'full_name': 'Ava Demo', 'email': 'ava@example.test',
            'source': 'web_form', 'external_event_id': event,
            'message': 'Looking for three bedrooms in Dallas under $500,000.',
            'consent_to_contact': False}


def test_enquiry_creates_exactly_one_lead_and_parked_workflow(client):
    response = client.post('/api/v1/enquiries', json=sample_enquiry())
    assert response.status_code == 201, response.text
    receipt = response.json()
    assert receipt['duplicate'] is False
    assert receipt['workflow_status'] == 'awaiting_orchestration'
    dashboard = client.get('/api/v1/dashboard').json()
    assert dashboard['leads'] == 1
    assert dashboard['awaiting_orchestration'] == 1
    workflow = client.get('/api/v1/workflows').json()[0]
    assert workflow['id'] == receipt['workflow_id']


def test_idempotent_retry_returns_original_ids(client):
    payload = sample_enquiry()
    first = client.post('/api/v1/enquiries', json=payload)
    second = client.post('/api/v1/enquiries', json=payload)
    assert second.status_code == 201
    assert second.json()['duplicate'] is True
    for field in ('lead_id', 'event_id', 'workflow_id'):
        assert first.json()[field] == second.json()[field]
    assert client.get('/api/v1/dashboard').json()['leads'] == 1


def test_event_id_payload_mismatch_fails_closed(client):
    first = sample_enquiry()
    assert client.post('/api/v1/enquiries', json=first).status_code == 201
    second = {**first, 'message': 'Another request with the same event id'}
    assert client.post('/api/v1/enquiries', json=second).status_code == 409
    assert client.get('/api/v1/dashboard').json()['leads'] == 1


def test_two_distinct_events_create_separate_records(client):
    client.post('/api/v1/enquiries', json=sample_enquiry('one'))
    client.post('/api/v1/enquiries', json=sample_enquiry('two'))
    assert client.get('/api/v1/dashboard').json()['leads'] == 2
    assert len(client.get('/api/v1/workflows').json()) == 2


def test_listings_empty_without_seed(client):
    assert client.get('/api/v1/listings?city=Dallas&min_bedrooms=3&max_price_usd=500000').json() == []


def test_enquiry_does_not_send_email_or_create_appointment(client):
    receipt = client.post('/api/v1/enquiries', json=sample_enquiry()).json()
    assert receipt['workflow_status'] == 'awaiting_orchestration'
    assert client.get('/api/v1/tasks').json() == []


def test_followups_share_client_directory_lead_ids(client):
    one = client.post('/api/v1/leads', json={
        'full_name': 'Sofia Demo', 'email': 'sofia-demo@example.test'}).json()
    two = client.post('/api/v1/leads', json={
        'full_name': 'Noah Demo', 'email': 'noah-demo@example.test'}).json()
    first = client.post('/api/v1/tasks', json={
        'lead_id': one['id'], 'title': 'Call Sofia after viewing'}).json()
    second = client.post('/api/v1/tasks', json={
        'lead_id': one['id'], 'title': 'Confirm Sofia appointment'}).json()
    client.post('/api/v1/tasks', json={
        'lead_id': two['id'], 'title': 'Call Noah about his budget'})

    listed = client.get('/api/v1/tasks').json()
    assert {x['lead_id'] for x in listed} == {one['id'], two['id']}
    result = client.get(f"/api/v1/leads/{one['id']}/tasks")
    assert result.status_code == 200
    assert {x['id'] for x in result.json()} == {first['id'], second['id']}
    assert all(x['lead_id'] == one['id'] for x in result.json())
    assert client.get(f"/api/v1/leads/{two['id']}/tasks").status_code == 200
    assert len(client.get(f"/api/v1/leads/{two['id']}/tasks").json()) == 1
    assert client.get('/api/v1/leads/' + str(uuid.uuid4()) + '/tasks').status_code == 404
