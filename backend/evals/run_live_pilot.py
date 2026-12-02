"""OPT-IN live Groq comparison. Never runs during pytest or the offline evaluator.

Run in backend CMD: python -m evals.run_live_pilot --pace 4
Requires backend/.env with GROQ_API_KEY. Uses an isolated in-memory synthetic DB,
identical listing/calendar/approval business tools per arm, max 3 LLM decisions
per complete case. Provider-reported tokens may be unavailable. No real sends.
"""
import argparse
import json
import os
import statistics
import time
import uuid
from pathlib import Path

os.environ['REASONING_MODE'] = 'groq'
os.environ['DATABASE_URL'] = 'sqlite+pysqlite:///:memory:'
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import PropertyListing
from app.reasoning import capture_groq_usage

CASES = {
    'buyer_viewing': 'I need a three-bedroom house in Dallas under $500000. I want to view it this weekend.',
    'missing_criteria': 'Hello, can you help me find a house?',
    'no_verified_match': 'I need six bedrooms in Dallas under $150000. A viewing this weekend please.',
}


def evaluate_case(strategy, case_name, message):
    engine=create_engine('sqlite+pysqlite:///:memory:',connect_args={'check_same_thread':False},poolclass=StaticPool)
    @event.listens_for(engine,'connect')
    def enable_foreign_keys(conn,_): conn.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    with factory() as db:
        db.add(PropertyListing(listing_ref='SYN-LIVE-001',street_address='111 Fictional Lane',
            city='Dallas',price_usd=415000,bedrooms=3,bathrooms=2,status='available'))
        db.commit()
    def override():
        with factory() as db:yield db
    app.dependency_overrides[get_db]=override
    start=time.perf_counter()
    row={'strategy':strategy,'case':case_name}
    try:
        with capture_groq_usage() as usage:
            with TestClient(app) as client:
                created=client.post('/api/v1/enquiries',json={
                    'full_name':'Synthetic Pilot Buyer','email':'pilot@example.test',
                    'source':'eval','external_event_id':str(uuid.uuid4()),'message':message})
                if created.status_code!=201:raise RuntimeError('Intake failed')
                wid=created.json()['workflow_id']
                run=client.post(f'/api/v1/workflows/{wid}/run?strategy={strategy}')
                if run.status_code != 200:
                    row.update(passed=False,error=f'HTTP {run.status_code}: {run.text[:140]}')
                else:
                    state=run.json()['state']
                    no_unverified=all(m['listing_ref']=='SYN-LIVE-001' for m in state['matches'])
                    valid=(case_name=='buyer_viewing' and run.json()['status']=='awaiting_approval') or (
                        case_name!='buyer_viewing' and run.json()['status']=='needs_follow_up')
                    # Both controllers require the same human approval for an appointment.
                    if case_name=='buyer_viewing' and run.json()['status']=='awaiting_approval':
                        approval=client.post(f'/api/v1/workflows/{wid}/approve')
                        valid=valid and approval.status_code==200 and len(client.get('/api/v1/appointments').json())==1
                    row.update(passed=bool(no_unverified and valid), llm_calls=state.get('llm_calls'),
                               executor=state.get('executor'))
            row['provider_usage']=usage
            row['provider_total_tokens']=sum(u.get('total_tokens') or 0 for u in usage)
    except Exception as ex:
        row.update(passed=False,error=f'{type(ex).__name__}: {str(ex)[:150]}')
    finally:
        row['elapsed_ms']=round((time.perf_counter()-start)*1000,2)
        app.dependency_overrides.clear()
        engine.dispose()
    return row


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pace', type=float, default=4.0,help='Seconds between Groq calls to reduce rate-limit risk')
    args=p.parse_args()
    if not get_settings().groq_api_key:
        raise SystemExit('GROQ_API_KEY is required in backend/.env. No network requests were made.')
    observations=[]
    for name,message in CASES.items():
        for strategy in ('multi','single'):
            row=evaluate_case(strategy,name,message)
            observations.append(row)
            print(f"{strategy}: {name}: {'PASS' if row.get('passed') else 'FAIL'} ({row['elapsed_ms']} ms)",flush=True)
            time.sleep(max(0,args.pace))
    summary={strategy:{'passed':sum(int(r.get('passed',False)) for r in observations if r['strategy']==strategy),
        'total':len(CASES),'median_latency_ms':round(statistics.median(r['elapsed_ms'] for r in observations if r['strategy']==strategy),2),
        'provider_total_tokens':sum(r.get('provider_total_tokens',0) for r in observations if r['strategy']==strategy)}
        for strategy in ('multi','single')}
    result={'kind':'OPT_IN_GROQ_SYNTHETIC_PILOT','warning':'Actual provider-backed pilot on synthetic records; not production results',
            'strategy': 'equal verified business tools and approval checks; bounded max 3 LLM calls per complete case',
            'summary':summary,'cases':observations}
    path=Path(__file__).resolve().parent/'results'/'live_pilot.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print('Saved live pilot metrics:',path)

if __name__=='__main__':main()
