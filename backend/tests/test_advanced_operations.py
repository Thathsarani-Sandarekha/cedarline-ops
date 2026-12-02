"""Tests of local business capability, scoped tools, queue recovery, and evidence."""
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app.agent_permissions import require_tool
from app.database import get_db
from app.demo_knowledge import seed_advanced
from app.market_intelligence import build_report
from app.models import (AgentHandoff, AgentJob, BusinessKnowledge, FollowUpTask,
                        Lead, MarketingDraft, OperationsAlert, PropertyListing)
from app.operations import enqueue_job, run_due_jobs, schedule_local_operations


def session_of(client):
    return next(client.app.dependency_overrides[get_db]())


def data(client):
    session = session_of(client)
    try:
        seed_advanced(session)
        rows = [('TEST-DAL-01', 'Dallas', 399000, 3),
                ('TEST-DAL-02', 'Dallas', 429000, 3),
                ('TEST-DAL-03', 'Dallas', 459000, 4),
                ('TEST-PLANO', 'Plano', 469000, 3)]
        for ref, city, price, beds in rows:
            session.add(PropertyListing(listing_ref=ref, street_address='1 Fictional Street',
                city=city, price_usd=price, bedrooms=beds, bathrooms=2, status='available'))
        lead=Lead(full_name='Demo Example', email='example@example.test', stage='qualified')
        session.add(lead); session.commit()
        return str(lead.id)
    finally:
        session.close()


def test_agent_specific_permissions_fail_closed():
    require_tool('Property Research', 'market_read')
    require_tool('Marketing Agent', 'brand_read')
    for agent, tool in [('Marketing Agent','calendar_read'),('Sales','draft_write'),
                        ('Executive Assistant','report_write'),('Unknown','listing_read')]:
        with pytest.raises(HTTPException) as ex:
            require_tool(agent,tool)
        assert ex.value.status_code==403


def test_seed_idempotent_and_knowledge_versioning(client):
    data(client)
    with session_of(client) as db:
        seed_advanced(db); seed_advanced(db)
        assert len(db.scalars(select(BusinessKnowledge)).all()) == 5
    rows = client.get('/api/v1/knowledge').json()
    assert any(x['slug']=='brand-voice' for x in rows)
    updated=client.put('/api/v1/knowledge/brand-voice',json={'content':'Synthetic company voice: clear, brief, accurate and friendly.'})
    assert updated.status_code==200, updated.text
    assert updated.json()['version']==2
    assert client.put('/api/v1/knowledge/missing',json={'content':'Longer than twenty characters of text.'}).status_code==404
    assert any(e['action']=='knowledge.updated' for e in client.get('/api/v1/audit').json())


def test_buyer_and_seller_reports_grounded_and_persisted(client):
    data(client)
    buyer=client.post('/api/v1/research/reports',json={'listing_ref':'TEST-DAL-01','audience':'buyer'})
    assert buyer.status_code==201,buyer.text
    report=buyer.json()
    assert report['comparable_count']==2
    assert report['comparable_median_asking_usd']==444000
    assert {c['listing_ref'] for c in report['comparables']}=={'TEST-DAL-02','TEST-DAL-03'}
    assert all('2026-' in x['month'] for x in report['synthetic_monthly_market_series'])
    assert report['source_type']=='synthetic_portfolio_data'
    assert 'Not an appraisal' in report['limitations'][2]
    seller=client.post('/api/v1/research/reports',json={'listing_ref':'TEST-DAL-01','audience':'seller'})
    assert seller.status_code==201
    assert 'Seller:' in seller.json()['recommendation']
    assert len(client.get('/api/v1/research/reports').json())==2
    assert client.post('/api/v1/research/reports',json={'listing_ref':'UNKNOWN'}).status_code==404


def test_daily_briefing_prioritization_and_alert_idempotency(client):
    lead_id = data(client)
    due=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
    r=client.post('/api/v1/tasks',json={'lead_id':lead_id,'title':'Call prospective buyer','due_at':due})
    assert r.status_code==201,r.text
    task_id=r.json()['id']
    brief=client.get('/api/v1/assistant/briefing').json()
    assert brief['overdue_task_count']==1
    assert brief['priority_tasks'][0]['priority']=='high'
    assert brief['priority_tasks'][0]['lead_name']=='Demo Example'
    assert brief['external_alerts_sent']==False
    assert client.post('/api/v1/assistant/scan-deadlines').json()['new_alerts']==1
    assert client.post('/api/v1/assistant/scan-deadlines').json()['new_alerts']==0
    alerts=client.get('/api/v1/assistant/alerts').json()
    assert len(alerts)==1 and alerts[0]['severity']=='high'
    assert client.post(f"/api/v1/assistant/alerts/{alerts[0]['id']}/ack").json()['status']=='acknowledged'
    assert client.post(f"/api/v1/tasks/{task_id}/complete").status_code==200
    assert client.get('/api/v1/assistant/briefing').json()['overdue_task_count']==0
    assert client.post('/api/v1/assistant/scan-deadlines').json()['new_alerts']==0


def test_job_deduplication_and_complete_daily_briefing(client):
    data(client)
    payload={'kind':'daily_briefing','payload':{},'idempotency_key':'daily-demo-2026-12-02'}
    one=client.post('/api/v1/agents/jobs',json=payload)
    assert one.status_code==201,one.text
    second=client.post('/api/v1/agents/jobs',json=payload)
    assert second.json()['id']==one.json()['id']
    changed=client.post('/api/v1/agents/jobs',json={**payload,'payload':{'different':'data'}})
    assert changed.status_code==409
    result=client.post('/api/v1/agents/jobs/run-due').json()
    assert result['executed'][0]['status']=='completed'
    assert result['executed'][0]['result']['source']=='live_local_database'
    assert client.post('/api/v1/agents/jobs/run-due').json()['executed']==[]


def test_seller_campaign_handoff_and_sandbox_marketing_approval(client):
    data(client)
    req={'kind':'seller_campaign','payload':{'listing_ref':'TEST-DAL-01'},
         'idempotency_key':'seller-campaign-TEST-DAL-01-0001'}
    enq=client.post('/api/v1/agents/jobs',json=req)
    assert enq.status_code==201,enq.text
    items=client.post('/api/v1/agents/jobs/run-due').json()['executed']
    assert items[0]['status']=='completed',items
    assert items[0]['result']['market_report']['audience']=='seller'
    draft_id=items[0]['result']['marketing_draft_id']
    pending=client.get('/api/v1/marketing').json()
    assert len(pending)==1 and pending[0]['id']==draft_id
    assert pending[0]['channel']=='campaign' and 'Day 7' in pending[0]['body']
    handoffs=client.get('/api/v1/agents/handoffs').json()
    assert handoffs[0]['source_agent']=='Property Research'
    assert handoffs[0]['target_agent']=='Marketing Agent'
    assert len(client.get('/api/v1/outbox').json())==0
    assert client.post(f'/api/v1/marketing/{draft_id}/review',json={'action':'approve'}).status_code==200
    assert client.get('/api/v1/outbox').json()==[]
    # Running the same job a second time never generates another draft.
    assert client.post('/api/v1/agents/jobs',json=req).json()['status']=='completed'
    assert len(client.get('/api/v1/marketing').json())==1


def test_marketing_channels_grounded_and_approved_only(client):
    data(client)
    for channel in ('social','email','video_script','campaign','listing'):
        r=client.post('/api/v1/marketing',json={'listing_ref':'TEST-DAL-01','channel':channel})
        assert r.status_code==201,r.text
        assert 'TEST-DAL-01' in r.json()['body']
        assert '399,000' in r.json()['body']
        assert 'SYNTHETIC' in r.json()['body']
        assert r.json()['status']=='pending_approval'
    assert len(client.get('/api/v1/outbox').json())==0


def test_job_failure_retries_are_bounded(client):
    job=client.post('/api/v1/agents/jobs',json={
        'kind':'seller_campaign','payload':{'listing_ref':'NOT-THERE'},
        'idempotency_key':'seller-ghost-test-run-99'})
    assert job.status_code==201
    with session_of(client) as db:
        for attempt in range(1,4):
            rows=run_due_jobs(db)
            assert len(rows)==1
            assert rows[0]['attempts']==attempt
            assert rows[0]['status']==('failed' if attempt==3 else 'queued')
            if attempt<3:
                stored=db.get(AgentJob,uuid.UUID(rows[0]['id']))
                stored.run_after=datetime(2020,1,1)
                db.commit()
    assert client.post('/api/v1/agents/jobs/run-due').json()['executed']==[]
    assert len(client.get('/api/v1/marketing').json())==0


def test_expired_job_lease_is_recovered_without_duplicate(client):
    data(client)
    created=client.post('/api/v1/agents/jobs',json={
        'kind':'daily_briefing','payload':{},'idempotency_key':'test-crash-recovery-0001'}).json()
    with session_of(client) as db:
        row=db.get(AgentJob, uuid.UUID(created['id']))
        row.status='running'
        row.lease_until=datetime(2020,1,1)
        db.commit()
        results=run_due_jobs(db)
        assert results[0]['status']=='completed'
        assert results[0]['attempts']==1
        assert run_due_jobs(db)==[]


def test_scheduler_avoids_duplicate_jobs_per_period(client):
    with session_of(client) as db:
        now=datetime(2026,12,2,10,0)
        first=schedule_local_operations(db,at=now)
        second=schedule_local_operations(db,at=now)
        assert [x['id'] for x in first]==[x['id'] for x in second]
        assert len(db.scalars(select(AgentJob)).all())==2
        third=schedule_local_operations(db,at=now + timedelta(hours=1))
        assert third[0]['id']==first[0]['id']
        assert third[1]['id']!=first[1]['id']
        assert len(db.scalars(select(AgentJob)).all())==3


def test_manual_task_rejects_invalid_lead(client):
    r=client.post('/api/v1/tasks',json={'lead_id':str(uuid.uuid4()),'title':'Follow up after viewing'})
    assert r.status_code==404


def test_workflow_handoffs_persist_without_autosend(client):
    data(client)
    r=client.post('/api/v1/enquiries',json={
        'full_name':'Demo Buyer','email':'buyer@test.example','source':'demo',
        'external_event_id':'handoff-event-001',
        'message':'Three bedroom house in Dallas under $500000. Tour this weekend.'})
    assert r.status_code==201,r.text
    wid=r.json()['workflow_id']
    done=client.post(f'/api/v1/workflows/{wid}/run')
    assert done.status_code==200,done.text
    handoffs=[x for x in client.get('/api/v1/agents/handoffs').json() if x['workflow_id']==wid]
    assert {(h['source_agent'],h['target_agent']) for h in handoffs}=={
        ('Sales','Property Research'),('Property Research','Executive Assistant')}
    assert client.get('/api/v1/outbox').json()==[]


def test_one_click_conflict_demo_uses_actual_approval_constraints(client):
    data(client)
    demo=client.post('/api/v1/demo/appointment-conflict')
    assert demo.status_code==200,demo.text
    result=demo.json()
    assert result['second_original_approval_blocked'] is True
    assert result['shared_initial_slot']!=result['alternative_slot']
    assert result['first_status']==result['second_status']=='approved_sandbox'
    assert len(client.get('/api/v1/appointments').json())==2
    assert len(client.get('/api/v1/outbox').json())==2
    assert result['external_messages_sent']==False


def test_approved_viewing_creates_one_reusable_followup(client):
    data(client)
    req={'full_name':'Customer for follow-up','email':'followupbuyer@example.test',
         'source':'test', 'external_event_id':'follow-up-intake-001',
         'message':'Three bedrooms in Dallas under $500000. I want a tour this weekend.'}
    created=client.post('/api/v1/enquiries',json=req).json()
    workflow_id=created['workflow_id']
    assert client.post(f'/api/v1/workflows/{workflow_id}/run').status_code==200
    assert client.post(f'/api/v1/workflows/{workflow_id}/approve').status_code==200
    followups=[x for x in client.get('/api/v1/tasks').json() if x['lead_id']==created['lead_id']]
    assert len(followups)==1 and followups[0]['status']=='pending'
    old_due=followups[0]['due_at']
    reply=client.post(f'/api/v1/workflows/{workflow_id}/replies',json={
        'external_event_id':'follow-up-reply-001','message':'I can spend $600,000, reschedule my viewing please.'})
    assert reply.status_code==201,reply.text
    child=reply.json()['workflow_id']
    assert client.post(f'/api/v1/workflows/{child}/run').status_code==200
    assert client.post(f'/api/v1/workflows/{child}/approve').status_code==200
    after=[x for x in client.get('/api/v1/tasks').json() if x['lead_id']==created['lead_id']]
    assert len(after)==1
    assert after[0]['id']==followups[0]['id']
    assert after[0]['due_at']!=old_due
