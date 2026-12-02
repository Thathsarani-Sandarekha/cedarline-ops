"""Additional isolated regression test: a transient job failure is retried and succeeds.

Copy to backend/tests/test_transient_recovery.py, then run:
python -m pytest -v tests/test_transient_recovery.py
"""
import uuid
from datetime import datetime

from sqlalchemy import select

from app.database import get_db
from app.models import AgentJob, AuditEvent
from app import operations


def test_transient_job_failure_retries_and_completes(client, monkeypatch):
    created = client.post('/api/v1/agents/jobs', json={
        'kind': 'daily_briefing',
        'payload': {},
        'idempotency_key': 'test-transient-recovery-job-0001',
    })
    assert created.status_code == 201, created.text
    job_id = uuid.UUID(created.json()['id'])

    calls = []

    def fail_once_then_succeed(db, job):
        calls.append(str(job.id))
        if len(calls) == 1:
            raise TimeoutError('Simulated temporary provider outage')
        return {'result': 'recovered', 'source': 'offline_fault_injection'}

    monkeypatch.setattr(operations, '_execute_job', fail_once_then_succeed)
    db = next(client.app.dependency_overrides[get_db]())
    try:
        first = operations.run_due_jobs(db)
        assert len(first) == 1
        assert first[0]['status'] == 'queued'
        assert first[0]['attempts'] == 1
        assert 'TimeoutError' in first[0]['last_error']

        # Simulate passage of the retry backoff, without sleeping.
        row = db.get(AgentJob, job_id)
        row.run_after = datetime(2020, 1, 1)
        db.commit()

        second = operations.run_due_jobs(db)
        assert len(second) == 1
        assert second[0]['status'] == 'completed'
        assert second[0]['attempts'] == 2
        assert second[0]['last_error'] is None
        assert second[0]['result']['result'] == 'recovered'

        assert operations.run_due_jobs(db) == []
        assert calls == [str(job_id), str(job_id)]
        audit_actions = [x.action for x in db.scalars(
            select(AuditEvent).where(AuditEvent.entity_id == str(job_id))
        ).all()]
        assert 'job.retry_or_failed' in audit_actions
        assert 'job.completed' in audit_actions
    finally:
        db.close()
