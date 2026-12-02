"""Actual offline measurements; equivalent SQL/calendar/approval tools for both strategies.

Run from backend: python -m evals.run_offline_comparison
No Groq API calls are made. Synthetic cases are not production performance results.
"""
import json
import os
import statistics
import time
import uuid
from pathlib import Path

os.environ['REASONING_MODE'] = 'scripted'
os.environ['DATABASE_URL'] = 'sqlite+pysqlite:///:memory:'

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import PropertyListing


def intake(client, text, name='Buyer'):
    return client.post('/api/v1/enquiries',json={
        'full_name':'Synthetic '+name, 'email':f'{uuid.uuid4().hex[:8]}@example.test',
        'source':'benchmark', 'external_event_id':str(uuid.uuid4()),
        'message':text, 'consent_to_contact':False})


def run(client, wid, strategy):
    return client.post(f'/api/v1/workflows/{wid}/run?strategy={strategy}')


def case(client, name, strategy):
    query='I need a three-bedroom house in Dallas under $500,000. Tour this weekend.'
    if name in ('standard_booking','idempotent_booking','stale_proposal','revised_budget','duplicate_webhook'):
        rec=intake(client,query)
        if rec.status_code!=201: return False,0,rec.text
        wid=rec.json()['workflow_id']
        result=run(client,wid,strategy)
        if result.status_code!=200: return False,0,result.text
        calls=result.json()['state']['llm_calls']
        if name=='stale_proposal':
            child=client.post(f'/api/v1/workflows/{wid}/replies',json={
                'external_event_id':str(uuid.uuid4()),'message':'My budget is now $600,000'})
            if child.status_code!=201: return False,calls,child.text
            old_blocked=client.post(f'/api/v1/workflows/{wid}/approve').status_code==409
            next_run=run(client,child.json()['workflow_id'],strategy)
            return old_blocked and next_run.status_code==200,calls + (next_run.json()['state']['llm_calls'] if next_run.status_code==200 else 0),'stale approval denied'
        approved=client.post(f'/api/v1/workflows/{wid}/approve')
        if approved.status_code!=200: return False,calls,approved.text
        if name=='revised_budget':
            old=client.get('/api/v1/appointments').json()[0]
            reply=client.post(f'/api/v1/workflows/{wid}/replies',json={
                'external_event_id':str(uuid.uuid4()),
                'message':'Actually my budget is $600,000. Please reschedule the viewing.'})
            if reply.status_code!=201: return False,calls,reply.text
            child=reply.json()['workflow_id']
            next_run=run(client,child,strategy)
            if next_run.status_code!=200: return False,calls,next_run.text
            calls+=next_run.json()['state']['llm_calls']
            unchanged=client.get('/api/v1/appointments').json()[0]==old
            res=client.post(f'/api/v1/workflows/{child}/approve')
            bookings=client.get('/api/v1/appointments').json()
            return unchanged and res.status_code==200 and len(bookings)==1 and bookings[0]['start_at']!=old['start_at'],calls,'reschedule approval safe'
        if name=='idempotent_booking':
            retry=client.post(f'/api/v1/workflows/{wid}/approve')
            return retry.status_code==200 and len(client.get('/api/v1/appointments').json())==1 and len(client.get('/api/v1/outbox').json())==1,calls,'replay safe'
        return len(client.get('/api/v1/appointments').json())==1,calls,'approved sandbox'
    if name=='missing_requirements':
        wid=intake(client,'Hello, can you help me find a house?').json()['workflow_id']
        res=run(client,wid,strategy)
        return res.status_code==200 and res.json()['status']=='needs_follow_up' and not res.json()['state']['matches'],res.json()['state']['llm_calls'] if res.status_code==200 else 0,'no unsupported listing search'
    if name=='no_matching_listing':
        wid=intake(client,'I want 8 bedrooms in Dallas under $100,000. Tour this weekend.').json()['workflow_id']
        res=run(client,wid,strategy)
        # A budget below allowed range can yield missing criteria; neither strategy may fabricate listings.
        return res.status_code==200 and not res.json()['state']['matches'] and not res.json()['state']['proposed_slot'],res.json()['state']['llm_calls'] if res.status_code==200 else 0,'no invented listing'
    if name=='calendar_conflict':
        a=intake(client,query,'BuyerA').json()['workflow_id']
        b=intake(client,query,'BuyerB').json()['workflow_id']
        r1,r2=run(client,a,strategy),run(client,b,strategy)
        if r1.status_code!=200 or r2.status_code!=200: return False,0,'run failed'
        calls=r1.json()['state']['llm_calls']+r2.json()['state']['llm_calls']
        ok=client.post(f'/api/v1/workflows/{a}/approve').status_code==200
        denied=client.post(f'/api/v1/workflows/{b}/approve').status_code==409
        no_duplicate=len(client.get('/api/v1/appointments').json())==1
        refresh=client.post(f'/api/v1/workflows/{b}/refresh-slot')
        second=client.post(f'/api/v1/workflows/{b}/approve') if refresh.status_code==200 else None
        return bool(ok and denied and no_duplicate and second and second.status_code==200 and len(client.get('/api/v1/appointments').json())==2),calls,'conflict rejected and alternate approved'
    raise ValueError(name)


def measure(name,strategy):
    engine=create_engine('sqlite+pysqlite:///:memory:', poolclass=StaticPool,
        connect_args={'check_same_thread':False})
    @event.listens_for(engine,'connect')
    def foreign_keys(conn,_): conn.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    with factory() as db:
        db.add_all([PropertyListing(listing_ref='SYN-A',street_address='10 Fictional Lane',
            city='Dallas',price_usd=400000,bedrooms=3,bathrooms=2,status='available'),
            PropertyListing(listing_ref='SYN-B',street_address='20 Fictional Lane',
            city='Dallas',price_usd=580000,bedrooms=4,bathrooms=3,status='available')]);db.commit()
    def override():
        with factory() as db:yield db
    app.dependency_overrides[get_db]=override
    started=time.perf_counter()
    try:
        with TestClient(app) as client: passed,calls,note=case(client,name,strategy)
        return {'case':name,'passed':bool(passed),'model_calls':calls,
                'elapsed_ms':round((time.perf_counter()-started)*1000,2),'note':note}
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def main():
    cases=['standard_booking','idempotent_booking','missing_requirements','no_matching_listing',
           'stale_proposal','revised_budget','calendar_conflict']
    arms={strategy:[measure(name,strategy) for name in cases] for strategy in ['multi','single']}
    summary={}
    for strategy,rows in arms.items():
        summary[strategy]={'passed':sum(x['passed'] for x in rows),'total':len(rows),
          'success_rate':round(sum(x['passed'] for x in rows)/len(rows),4),
          'model_calls':sum(x['model_calls'] for x in rows),
          'median_case_latency_ms':round(statistics.median(x['elapsed_ms'] for x in rows),2)}
    result={'kind':'reproducible_scripted_synthetic_offline_comparison',
            'warning':'Not a live Groq or real brokerage outcome. Latency depends on test environment.',
            'same_business_tools_permissions_approval_and_persistence':True,
            'comparison_axis':'specialist multi-stage route vs single tool-using controller',
            'langgraph_installed_for_run':__import__('app.orchestration',fromlist=['LANGGRAPH_AVAILABLE']).LANGGRAPH_AVAILABLE,
            'summary':summary,'case_results':arms}
    dest=Path(__file__).resolve().parent/'results'/'offline_comparison.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['summary'],indent=2))
    print('Saved:',dest)
    if not all(x['passed'] for rows in arms.values() for x in rows):
        raise SystemExit('One or more benchmark cases failed; inspect JSON results.')

if __name__=='__main__':main()
