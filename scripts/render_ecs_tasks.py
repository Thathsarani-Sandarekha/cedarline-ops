"""Render account-specific ECS task definitions from the Cedarline templates.

The output is ordinary ECS task-definition JSON suitable for review and use with
`aws ecs register-task-definition --cli-input-json file://...` after AWS resources
(such as roles, Secrets Manager secrets and CloudWatch log groups) are created.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'infra' / 'aws'


def _environment(container: dict, name: str, value: str) -> None:
    existing = container.setdefault('environment', [])
    for field in existing:
        if field['name'] == name:
            field['value'] = value
            return
    existing.append({'name': name, 'value': value})


def _secret(container: dict, name: str, arn: str) -> None:
    existing = container.setdefault('secrets', [])
    for field in existing:
        if field['name'] == name:
            field['valueFrom'] = arn
            return
    existing.append({'name': name, 'valueFrom': arn})


def _validate_inputs(account_id: str, region: str, image_tag: str, frontend_url: str) -> None:
    if not re.fullmatch(r'\d{12}', account_id):
        raise ValueError('AWS account ID must contain exactly 12 digits')
    if not re.fullmatch(r'[a-z]{2}(?:-gov)?-[a-z]+-\d', region):
        raise ValueError('Invalid AWS region')
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}', image_tag):
        raise ValueError('Invalid container image tag')
    url = urlsplit(frontend_url)
    if url.scheme != 'https' or not url.netloc or url.username or url.password or url.query or url.fragment:
        raise ValueError('Frontend URL must be an HTTPS origin, without credentials or a query')
    if frontend_url.rstrip('/') != f'https://{url.netloc}':
        raise ValueError('Frontend URL must be an origin, e.g. https://app.example.com')


def render_task_definitions(
    *, account_id: str, region: str, image_tag: str, frontend_url: str,
    database_secret_arn: str, groq_secret_arn: str,
    execution_role_arn: str | None = None, task_role_arn: str | None = None,
    reasoning_mode: str = 'scripted',
) -> dict[str, dict]:
    """Return normalized API/worker ECS task JSON without writing files or calling AWS."""
    _validate_inputs(account_id, region, image_tag, frontend_url)
    if reasoning_mode not in ('scripted', 'groq'):
        raise ValueError('Reasoning mode must be scripted or groq')
    expected_arn = f'arn:aws:secretsmanager:{region}:{account_id}:secret:'
    if not database_secret_arn.startswith(expected_arn) or not groq_secret_arn.startswith(expected_arn):
        raise ValueError('Secret ARNs must match the selected account and region')

    execution_role = execution_role_arn or f'arn:aws:iam::{account_id}:role/cedarline-ecs-execution'
    task_role = task_role_arn or f'arn:aws:iam::{account_id}:role/cedarline-ecs-task'
    if not all(x.startswith(f'arn:aws:iam::{account_id}:role/') for x in (execution_role, task_role)):
        raise ValueError('IAM role ARNs must match the selected AWS account')

    rendered: dict[str, dict] = {}
    for name in ('api', 'worker'):
        template = TEMPLATES / f'ecs-{name}-task.example.json'
        task = json.loads(template.read_text(encoding='utf-8'))
        task['family'] = f'cedarline-{name}'
        task['executionRoleArn'] = execution_role
        task['taskRoleArn'] = task_role
        for container in task['containerDefinitions']:
            container['image'] = f'{account_id}.dkr.ecr.{region}.amazonaws.com/cedarline-api:{image_tag}'
            container['logConfiguration']['options']['awslogs-region'] = region
            _environment(container, 'ENVIRONMENT', 'aws')
            _environment(container, 'REASONING_MODE', reasoning_mode)
            _secret(container, 'DATABASE_URL', database_secret_arn)
            if name == 'api':
                _environment(container, 'CORS_ORIGINS', json.dumps([frontend_url]))
                _secret(container, 'GROQ_API_KEY', groq_secret_arn)
        rendered[name] = task
    return rendered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--account-id', required=True)
    parser.add_argument('--region', required=True)
    parser.add_argument('--image-tag', required=True)
    parser.add_argument('--frontend-url', required=True)
    parser.add_argument('--database-secret-arn', required=True)
    parser.add_argument('--groq-secret-arn', required=True)
    parser.add_argument('--execution-role-arn')
    parser.add_argument('--task-role-arn')
    parser.add_argument('--reasoning-mode', default='scripted', choices=('scripted', 'groq'))
    parser.add_argument('--out-dir', type=Path, default=TEMPLATES / 'rendered')
    args = parser.parse_args()
    data = render_task_definitions(
        account_id=args.account_id, region=args.region, image_tag=args.image_tag,
        frontend_url=args.frontend_url, database_secret_arn=args.database_secret_arn,
        groq_secret_arn=args.groq_secret_arn,
        execution_role_arn=args.execution_role_arn, task_role_arn=args.task_role_arn,
        reasoning_mode=args.reasoning_mode,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, task in data.items():
        path = args.out_dir / f'ecs-{name}-task.json'
        path.write_text(json.dumps(task, indent=2) + '\n', encoding='utf-8')
        print(f'Rendered {path}')


if __name__ == '__main__':
    main()
