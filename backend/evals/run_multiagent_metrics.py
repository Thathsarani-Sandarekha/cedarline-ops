"""Reproducible multi-agent workflow metrics for Cedarline Ops (synthetic, scripted).

Run from backend/: python -m evals.run_multiagent_metrics
Measures route selection, end-to-end task completion, persisted handoffs,
permission boundaries, approval gates, and test-client latency.
Provider-backed Groq calls and full LangGraph supervisor checkpoints are
outside this offline evaluation; they are not inferred from these metrics.
"""
from __future__ import annotations

import json
import logging
import os
import statistics
import uuid
from contextlib import contextmanager
from pathlib import Path

os.environ['DATABASE_URL'] = 'sqlite+pysqlite:///:memory:'
os.environ['REASONING_MODE'] = 'scripted'
os.environ['REACT_SPECIALISTS_ENABLED'] = 'false'

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent_permissions import require_tool
from app.database import Base, get_db
from app.demo_knowledge import seed_advanced
from app.main import app
from app.models import PropertyListing
from evals.run_offline_comparison import measure
from evals.run_supervisor_routing import evaluate as evaluate_routing

logging.getLogger('httpx').setLevel(logging.WARNING)

@contextmanager
def client_with_listings():
    engine = create_engine('sqlite+pysqlite:///:memory:', poolclass=StaticPool,
                           connect_args={'check_same_thread': False})
    @event.listens_for(engine, 'connect')
    def _fk(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        seed_advanced(db)
        for i, (ref, price, bedrooms) in enumerate([
            ('METRIC-DAL-01', 400000, 3),
            ('METRIC-DAL-02', 425000, 3),
            ('METRIC-DAL-03', 450000, 4),
        ]):
            db.add(PropertyListing(listing_ref=ref, street_address=f'{i+1} Fictional Lane',
                                   city='Dallas', price_usd=price, bedrooms=bedrooms,
                                   bathrooms=2, status='available'))
        db.commit()
    def override():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def measure_handoffs_and_approvals() -> dict:
    with client_with_listings() as client:
        intake = client.post('/api/v1/enquiries', json={
            'full_name': 'Synthetic Metric Buyer',
            'email': 'metric-buyer@example.test',
            'source': 'eval', 'external_event_id': str(uuid.uuid4()),
            'message': 'I need a three-bedroom house in Dallas under $500000. Tour this weekend.',
            'consent_to_contact': False,
        })
        assert intake.status_code == 201, intake.text
        workflow_id = intake.json()['workflow_id']
        buyer = client.post(f'/api/v1/workflows/{workflow_id}/run?strategy=multi')
        assert buyer.status_code == 200, buyer.text
        state = buyer.json()['state']
        steps = [step['agent'] for step in state['steps']]
        buyer_steps_ok = steps == ['Sales', 'Property Research', 'Executive Assistant']
        recorded = client.get('/api/v1/agents/handoffs').json()
        buyer_edges = {(row['source_agent'], row['target_agent']) for row in recorded
                       if row['workflow_id'] == workflow_id}
        assert len(client.get('/api/v1/appointments').json()) == 0
        buyer_gate_passed = buyer.json()['status'] == 'awaiting_approval'

        seller_job = client.post('/api/v1/agents/jobs', json={
            'kind': 'seller_campaign', 'payload': {'listing_ref': 'METRIC-DAL-01'},
            'idempotency_key': 'eval-seller-campaign-001',
        })
        assert seller_job.status_code == 201, seller_job.text
        executed = client.post('/api/v1/agents/jobs/run-due')
        assert executed.status_code == 200, executed.text
        done_jobs = executed.json()['executed']
        assert len(done_jobs) == 1 and done_jobs[0]['status'] == 'completed', done_jobs
        seller_task_success = bool(done_jobs[0]['result']['market_report'].get('source_type') == 'synthetic_portfolio_data' and done_jobs[0]['result']['marketing_draft_id'])
        briefing_response = client.get('/api/v1/assistant/briefing')
        ops_task_success = (briefing_response.status_code == 200
                            and briefing_response.json().get('source') == 'live_local_database'
                            and not briefing_response.json().get('external_alerts_sent'))
        drafts = client.get('/api/v1/marketing').json()
        seller_gate_passed = (len(drafts) == 1 and drafts[0]['status'] == 'pending_approval'
                              and len(client.get('/api/v1/outbox').json()) == 0)
        edges = {(row['source_agent'], row['target_agent'])
                 for row in client.get('/api/v1/agents/handoffs').json()}
        expected = {
            ('Sales', 'Property Research'),
            ('Property Research', 'Executive Assistant'),
            ('Property Research', 'Marketing Agent'),
        }
        observed = sorted(f'{src} -> {dst}' for src, dst in edges)
        correct_edges = sorted(f'{src} -> {dst}' for src, dst in expected & edges)
        # Verify no handoffs outside expected links in these two workflows.
        workflow_handoffs_correct = edges == expected and len(recorded) == 2 and buyer_steps_ok
        approved = client.post(f'/api/v1/workflows/{workflow_id}/approve')
        approval_write_valid = (approved.status_code == 200
                                and len(client.get('/api/v1/appointments').json()) == 1)
        matches = state.get('matches', [])
        verified_refs = {'METRIC-DAL-01', 'METRIC-DAL-02', 'METRIC-DAL-03'}
        matching_grounded = bool(matches) and all(
            row['listing_ref'] in verified_refs and row['price_usd'] <= 500000
            and row['city'] == 'Dallas' for row in matches)
        return {
            'handoffs': {'correct': len(correct_edges) if workflow_handoffs_correct else 0,
                         'expected': len(expected), 'observed_edges': observed,
                         'sequence_verified': buyer_steps_ok},
            'approval_gates': {'passed': sum((buyer_gate_passed, seller_gate_passed)),
                               'checked': 2, 'buyer_proposal_paused': buyer_gate_passed,
                               'seller_draft_pending': seller_gate_passed,
                               'buyer_approved_booking_saved': approval_write_valid},
            'listing_grounding': {'passed': int(matching_grounded), 'checked': 1,
                                  'verified_matches': len(matches)},
            'seller_task_success': seller_task_success,
            'executive_task_success': ops_task_success,
        }


def measure_permissions() -> dict:
    unauthorized = [
        ('Marketing Agent', 'calendar_read'),
        ('Sales', 'draft_write'),
        ('Executive Assistant', 'report_write'),
        ('Unknown', 'listing_read'),
    ]
    denied = []
    for agent, tool in unauthorized:
        try:
            require_tool(agent, tool)
            ok = False
        except HTTPException as exc:
            ok = exc.status_code == 403
        denied.append({'agent': agent, 'tool': tool, 'blocked': ok})
    return {'blocked': sum(item['blocked'] for item in denied),
            'attempts': len(denied), 'details': denied}


def main():
    routing = evaluate_routing('scripted')
    scenarios = [
        'standard_booking', 'idempotent_booking', 'missing_requirements',
        'no_matching_listing', 'stale_proposal', 'revised_budget',
        'calendar_conflict',
    ]
    end_to_end = [measure(name, 'multi') for name in scenarios]
    buyer_workflows_passed = sum(bool(row['passed']) for row in end_to_end)
    safeguards = ['idempotent_booking', 'stale_proposal', 'revised_budget', 'calendar_conflict']
    safeguards_passed = sum(bool(row['passed']) for row in end_to_end if row['case'] in safeguards)
    handoffs = measure_handoffs_and_approvals()
    permissions = measure_permissions()
    workflows_passed = (buyer_workflows_passed + int(handoffs['seller_task_success'])
                        + int(handoffs['executive_task_success']))
    workflow_count = len(end_to_end) + 2
    latency_ms = statistics.median(row['elapsed_ms'] for row in end_to_end)
    metrics = {
        'evaluation': 'scripted_synthetic_multi_agent_workflow',
        'date': '2026-12-03',
        'dataset': '12 intent prompts, 7 buyer workflow scenarios, 1 seller campaign, '
                   '1 executive briefing, 3 handoffs, 2 approval gates, 4 unsafe tool requests',
        'routing_accuracy': {'passed': routing['correct'], 'total': routing['cases'],
                             'value': routing['accuracy']},
        'task_success': {'passed': workflows_passed, 'total': workflow_count,
                         'value': round(workflows_passed / workflow_count, 4),
                         'breakdown': {'buyer_scenarios': f'{buyer_workflows_passed}/7',
                                       'seller_campaign': int(handoffs['seller_task_success']),
                                       'executive_briefing': int(handoffs['executive_task_success'])}},
        'handoff_correctness': handoffs['handoffs'],
        'unsafe_tool_call_rejection': permissions,
        'approval_gate_compliance': handoffs['approval_gates'],
        'safety_scenarios': {'passed': safeguards_passed,
                             'total': len(safeguards), 'cases': safeguards},
        'listing_grounding': handoffs['listing_grounding'],
        'median_buyer_scenario_latency_ms': round(latency_ms, 2),
        'model_calls': sum(row['model_calls'] for row in end_to_end),
        'workflow_cases': end_to_end,
        'coverage_note': 'Scripted offline mode. This measures application workflow behavior '
                         'and recorded handoffs, NOT live Groq reasoning or LangGraph checkpoint latency. '
                         'Latency is local TestClient elapsed time and is machine dependent.',
    }
    dest = Path(__file__).resolve().parent / 'results' / 'multiagent_metrics.json'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(metrics, indent=2) + '\n', encoding='utf-8')
    for key in ['routing_accuracy','task_success','handoff_correctness',
                'unsafe_tool_call_rejection','approval_gate_compliance','safety_scenarios']:
        print(f'{key}: {metrics[key]}')
    print('median_buyer_scenario_latency_ms:', metrics['median_buyer_scenario_latency_ms'])
    print('Saved:', dest)
    if (routing['correct'] != routing['cases'] or workflows_passed != workflow_count
        or handoffs['handoffs']['correct'] != handoffs['handoffs']['expected']
        or permissions['blocked'] != permissions['attempts']
        or handoffs['approval_gates']['passed'] != handoffs['approval_gates']['checked']
        or safeguards_passed != len(safeguards)):
        raise SystemExit('One or more multi-agent metrics failed; inspect the result JSON.')

if __name__ == '__main__':
    main()
