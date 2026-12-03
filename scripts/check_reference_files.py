"""Validate Cedarline infrastructure configuration, diagrams, and task rendering.

Run from the repository root: python scripts/check_reference_files.py
"""
from __future__ import annotations

import json
from pathlib import Path

from render_ecs_tasks import render_task_definitions

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    'backend/Dockerfile', 'frontend/Dockerfile', 'docker-compose.yml',
    '.github/workflows/check.yml', 'frontend/next.config.ts',
    'docs/diagrams/system-architecture.png',
    'docs/badges/docker.svg', 'docs/badges/aws.svg',
    'infra/aws/ecs-api-task.example.json', 'infra/aws/ecs-worker-task.example.json',
    'infra/aws/ecs-execution-secrets-policy.example.json',
    'infra/aws/ecs-task-trust-policy.example.json',
    'infra/aws/ecs-task-application-policy.example.json',
]
for name in REQUIRED:
    assert (ROOT / name).is_file(), f'Missing infrastructure artifact: {name}'

# Cedarline Ops uses one approved system diagram in the README. Validate
# its real PNG header rather than requiring retired Graphviz diagram exports.
diagram = ROOT / 'docs/diagrams/system-architecture.png'
with diagram.open('rb') as handle:
    assert handle.read(8) == b'\x89PNG\r\n\x1a\n', 'System architecture diagram is not a valid PNG'

for path in sorted((ROOT / 'infra/aws').glob('*.json')):
    data = json.loads(path.read_text(encoding='utf-8'))
    if 'task.example' in path.name:
        assert data['networkMode'] == 'awsvpc'
        assert 'FARGATE' in data['requiresCompatibilities']
        for container in data['containerDefinitions']:
            assert container['logConfiguration']['logDriver'] == 'awslogs'
            assert all('PASSWORD=' not in str(x) for x in container.get('environment', []))
    print('Valid AWS JSON:', path.relative_to(ROOT))

account = '123456789012'
region = 'us-east-1'
tasks = render_task_definitions(
    account_id=account, region=region, image_tag='v1.0.0',
    frontend_url='https://app.example.com',
    database_secret_arn=f'arn:aws:secretsmanager:{region}:{account}:secret:cedarline-db-example',
    groq_secret_arn=f'arn:aws:secretsmanager:{region}:{account}:secret:cedarline-groq-example',
)
assert sorted(tasks) == ['api', 'worker']
for name, task in tasks.items():
    assert task['family'] == f'cedarline-{name}'
    assert task['executionRoleArn'].endswith(':role/cedarline-ecs-execution')
    assert task['containerDefinitions'][0]['image'].endswith('/cedarline-api:v1.0.0')
    assert task['containerDefinitions'][0]['logConfiguration']['options']['awslogs-region'] == region
    assert 'ACCOUNT_ID' not in json.dumps(task) and 'REGION' not in json.dumps(task)
assert 'standalone' in (ROOT/'frontend/next.config.ts').read_text(encoding='utf-8')
assert 'python -m pytest -q' in (ROOT/'.github/workflows/check.yml').read_text(encoding='utf-8')
print('Infrastructure file checks and ECS task rendering passed.')
