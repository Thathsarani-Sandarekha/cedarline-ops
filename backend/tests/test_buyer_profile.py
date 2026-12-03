from uuid import uuid4


def create_buyer(client):
    response = client.post('/api/v1/leads', json={
        'full_name': 'Olivia Chen', 'email': 'olivia@example.test',
        'phone': None, 'source': 'manual', 'consent_to_contact': False})
    assert response.status_code == 201, response.text
    return response.json()['id']


def test_buyer_profile_updates_existing_record_and_criteria(client):
    lead_id = create_buyer(client)
    url = f'/api/v1/leads/{lead_id}/profile'
    first = client.get(url)
    assert first.status_code == 200
    assert first.json()['phone'] is None
    assert first.json()['preferred_city'] is None

    response = client.put(url, json={
        'full_name': 'Olivia Chen', 'email': 'Olivia.CHEN@example.test',
        'phone': '+1 214 555 0101', 'consent_to_contact': True,
        'preferred_city': 'Dallas', 'max_price_usd': 500000, 'min_bedrooms': 3,
    })
    assert response.status_code == 200, response.text
    assert response.json()['phone'] == '+1 214 555 0101'
    assert response.json()['email'] == 'olivia.chen@example.test'
    assert response.json()['max_price_usd'] == 500000
    assert response.json()['preferred_city'] == 'Dallas'
    assert response.json()['min_bedrooms'] == 3
    assert client.get(url).json()['phone'] == '+1 214 555 0101'
    assert client.get(f'/api/v1/leads/{lead_id}').json()['full_name'] == 'Olivia Chen'
    assert len([x for x in client.get('/api/v1/leads').json() if x['id'] == lead_id]) == 1

    audit = client.get('/api/v1/audit').json()
    edits = [x for x in audit if x['action'] == 'buyer.profile_updated']
    assert len(edits) == 1
    assert 'phone' in edits[0]['details']['changed_fields']
    assert '+1 214' not in str(edits[0]['details'])


def test_buyer_profile_clears_phone_and_preferences(client):
    lead_id = create_buyer(client)
    url = f'/api/v1/leads/{lead_id}/profile'
    body = {'full_name': 'Olivia Chen', 'email': 'olivia@example.test',
            'phone': '+1 214 555 0101', 'consent_to_contact': False,
            'preferred_city': 'Frisco', 'max_price_usd': 600000, 'min_bedrooms': 4}
    assert client.put(url, json=body).status_code == 200
    body.update(phone=None, preferred_city=None, max_price_usd=None, min_bedrooms=None)
    result = client.put(url, json=body)
    assert result.status_code == 200
    assert result.json()['phone'] is None
    assert result.json()['preferred_city'] is None


def test_buyer_profile_rejects_invalid_values_and_unknown_id(client):
    lead_id = create_buyer(client)
    url = f'/api/v1/leads/{lead_id}/profile'
    payload = {'full_name': 'Olivia Chen', 'email': 'olivia@example.test',
               'phone': '+1 214 555 0101', 'preferred_city': 'Dallas',
               'max_price_usd': -1, 'min_bedrooms': 3}
    assert client.put(url, json=payload).status_code == 422
    assert client.get(url).json()['phone'] is None
    payload['max_price_usd'] = 500000
    payload['email'] = 'invalid-email'
    assert client.put(url, json=payload).status_code == 422
    assert client.get(f'/api/v1/leads/{uuid4()}/profile').status_code == 404
    assert client.put(f'/api/v1/leads/{uuid4()}/profile',json={**payload,'email':'valid@example.test'}).status_code == 404


def test_new_enquiry_saves_optional_phone_number(client):
    response=client.post('/api/v1/enquiries',json={
        'full_name':'New Buyer', 'email':'new.buyer@example.test',
        'phone':'+1 469 555 0100', 'message':'I need a Dallas 3 bedroom home under 500k.',
        'source':'broker_entry', 'external_event_id':'phone-'+str(uuid4()),
        'consent_to_contact':False,
    })
    assert response.status_code == 201, response.text
    lead=client.get(f"/api/v1/leads/{response.json()['lead_id']}")
    assert lead.status_code == 200
    assert lead.json()['phone']=='+1 469 555 0100'
