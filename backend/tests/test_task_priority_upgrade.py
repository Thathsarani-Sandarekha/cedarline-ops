"""Regression coverage for explicit, auditable broker follow-up priorities."""
import uuid
from datetime import datetime, timedelta, timezone


def test_priority_overrides_persist_and_change_assistant_briefing(client):
    lead=client.post('/api/v1/leads',json={
        'full_name':'Jane Demo','email':'jane.demo@example.test',
        'source':'manual','consent_to_contact':False})
    assert lead.status_code==201,lead.text
    due=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat()
    task=client.post('/api/v1/tasks',json={'lead_id':lead.json()['id'],
        'title':'Call Jane about viewing','due_at':due})
    assert task.status_code==201,task.text
    task_id=task.json()['id']
    initial=client.get('/api/v1/task-priorities')
    assert initial.status_code==200
    assert task_id not in initial.json()
    update=client.put(f'/api/v1/tasks/{task_id}/priority',json={'priority':'high'})
    assert update.status_code==200,update.text
    assert update.json()['priority']=='high'
    assert client.get('/api/v1/task-priorities').json()[task_id]=='high'
    briefing=client.get('/api/v1/assistant/briefing')
    assert briefing.status_code==200
    result=next(t for t in briefing.json()['priority_tasks'] if t['id']==task_id)
    assert result['priority']=='high'
    low=client.put(f'/api/v1/tasks/{task_id}/priority',json={'priority':'low'})
    assert low.status_code==200
    result=next(t for t in client.get('/api/v1/assistant/briefing').json()['priority_tasks'] if t['id']==task_id)
    assert result['priority']=='low'
    assert client.put(f'/api/v1/tasks/{task_id}/priority',json={'priority':'urgent'}).status_code==422
    assert client.put(f'/api/v1/tasks/{uuid.uuid4()}/priority',json={'priority':'high'}).status_code==404
    assert any(e['action']=='task.priority_changed' for e in client.get('/api/v1/audit').json())


def test_buyer_detail_can_get_single_record_without_list_limit(client):
    lead=client.post('/api/v1/leads',json={'full_name':'Buyer Sample','email':'buyer.sample@example.test','source':'manual','consent_to_contact':False})
    assert lead.status_code==201
    record=client.get(f"/api/v1/leads/{lead.json()['id']}")
    assert record.status_code==200
    assert record.json()['id']==lead.json()['id']
    # Previously the frontend used ?limit=1000, but the endpoint caps requests at 200.
    assert client.get('/api/v1/leads?limit=1000').status_code==422
