"""Safety checks for Marketing, task activity, broker slot conflicts and fair baseline."""
import uuid
from app.database import get_db
from app.models import PropertyListing, FollowUpTask, Lead
from sqlalchemy import select


def fixture_listing(client, ref='FAKE-100', price=430000):
    session=next(client.app.dependency_overrides[get_db]())
    try:
        item=PropertyListing(listing_ref=ref, street_address='123 Synthetic Cedar Way', city='Dallas',
            state_code='TX', property_type='house', bedrooms=3, bathrooms=2,
            price_usd=price, status='available')
        session.add(item);session.commit()
        return str(item.id)
    finally: session.close()


def new_workflow(client, suffix):
    r=client.post('/api/v1/enquiries', json={'full_name':'Synthetic Person '+suffix,
        'email':f'person{suffix}@example.test', 'external_event_id':str(uuid.uuid4()),
        'source':'demo', 'message':'I want three bedrooms in Dallas under $500,000. Tour this weekend.',
        'consent_to_contact':False})
    assert r.status_code==201, r.text
    return r.json()['workflow_id']


def test_marketing_draft_requires_verified_listing_and_approval(client):
    missing=client.post('/api/v1/marketing', json={'listing_ref':'NOT-REAL','channel':'social'})
    assert missing.status_code==409
    fixture_listing(client)
    r=client.post('/api/v1/marketing', json={'listing_ref':'FAKE-100','channel':'social'})
    assert r.status_code==201, r.text
    draft=r.json()
    assert draft['status']=='pending_approval'
    assert draft['decision_mode']=='scripted'
    assert draft['model_calls']==0
    assert '430,000' in draft['body'] and '3 bedrooms' in draft['body']
    assert 'SYNTHETIC' in draft['body']
    assert len(client.get('/api/v1/marketing').json())==1
    assert client.get('/api/v1/outbox').json()==[]
    app=client.post(f"/api/v1/marketing/{draft['id']}/review",json={'action':'approve'})
    assert app.status_code==200
    assert app.json()['status']=='approved_sandbox'
    assert client.post(f"/api/v1/marketing/{draft['id']}/review",json={'action':'approve'}).status_code==200
    assert client.post(f"/api/v1/marketing/{draft['id']}/review",json={'action':'reject'}).status_code==409
    assert client.get('/api/v1/outbox').json()==[]
    events=client.get('/api/v1/audit').json()
    assert any(e['action']=='marketing.approved_sandbox' for e in events)


def test_marketing_reject_and_listing_unavailable(client):
    fixture_listing(client, 'FAKE-200')
    r=client.post('/api/v1/marketing', json={'listing_ref':'FAKE-200','channel':'email'})
    assert r.status_code==201
    assert client.post(f"/api/v1/marketing/{r.json()['id']}/review", json={'action':'reject'}).json()['status']=='rejected'
    assert client.post(f"/api/v1/marketing/{r.json()['id']}/review", json={'action':'approve'}).status_code==409
    session=next(client.app.dependency_overrides[get_db]())
    try:
        item=session.scalar(select(PropertyListing).where(PropertyListing.listing_ref=='FAKE-200'))
        item.status='unavailable';session.commit()
    finally: session.close()
    assert client.post('/api/v1/marketing', json={'listing_ref':'FAKE-200'}).status_code==409


def test_two_buyers_same_time_conflict_and_safe_refresh(client):
    fixture_listing(client)
    first,second=new_workflow(client,'A'),new_workflow(client,'B')
    result1=client.post(f'/api/v1/workflows/{first}/run')
    result2=client.post(f'/api/v1/workflows/{second}/run')
    assert result1.status_code==result2.status_code==200
    assert result1.json()['state']['proposed_slot']==result2.json()['state']['proposed_slot']
    assert client.post(f'/api/v1/workflows/{first}/approve').status_code==200
    denied=client.post(f'/api/v1/workflows/{second}/approve')
    assert denied.status_code==409
    assert len(client.get('/api/v1/appointments').json())==1
    assert len(client.get('/api/v1/outbox').json())==1
    refreshed=client.post(f'/api/v1/workflows/{second}/refresh-slot')
    assert refreshed.status_code==200, refreshed.text
    assert refreshed.json()['state']['proposed_slot']!=result1.json()['state']['proposed_slot']
    assert client.post(f'/api/v1/workflows/{second}/approve').status_code==200
    appointments=client.get('/api/v1/appointments').json()
    assert len(appointments)==2
    assert appointments[0]['start_at'] != appointments[1]['start_at']
    assert len(client.get('/api/v1/outbox').json())==2


def test_single_agent_same_business_tools_and_human_approval(client):
    fixture_listing(client)
    w=new_workflow(client,'C')
    run=client.post(f'/api/v1/workflows/{w}/run?strategy=single')
    assert run.status_code==200, run.text
    state=run.json()['state']
    assert state['executor']=='single_agent_scripted'
    assert state['llm_calls']==0
    assert state['matches'][0]['listing_ref']=='FAKE-100'
    assert run.json()['status']=='awaiting_approval'
    assert client.get('/api/v1/appointments').json()==[]
    assert client.post(f'/api/v1/workflows/{w}/approve').status_code==200
    assert len(client.get('/api/v1/appointments').json())==1


def test_task_completion_and_audit_record(client):
    session=next(client.app.dependency_overrides[get_db]())
    try:
        lead=Lead(full_name='Demo Task',email='task@example.test',stage='new',source='demo')
        session.add(lead);session.flush()
        task=FollowUpTask(lead_id=lead.id,title='Review missing budget',status='pending')
        session.add(task);session.commit();tid=str(task.id)
    finally: session.close()
    assert client.post(f'/api/v1/tasks/{tid}/complete').json()['status']=='completed'
    assert client.post(f'/api/v1/tasks/{tid}/complete').json()['status']=='completed'
    assert any(e['action']=='task.completed' for e in client.get('/api/v1/audit').json())
    assert client.post(f'/api/v1/tasks/{uuid.uuid4()}/complete').status_code==404
