# Cedarline Ops — AWS Configuration

This directory contains AWS ECS Fargate task definitions and IAM policy templates for the application deployment design.

## Components

- `ecs-api-task.example.json` — FastAPI API service, injected database and Groq credentials, CloudWatch logs
- `ecs-worker-task.example.json` — worker entry point using the same backend image and the SQL job queue
- `ecs-execution-secrets-policy.example.json` — ECS execution-role permission to retrieve specified secrets
- `ecs-task-trust-policy.example.json` — ECS task principal trust relationship
- `ecs-task-application-policy.example.json` — application task-role policy starting from least privilege

## Render task definitions

From the repository root:

```cmd
python scripts\render_ecs_tasks.py --account-id 123456789012 --region us-east-1 --image-tag v1.0.0 --frontend-url https://app.example.com --database-secret-arn arn:aws:secretsmanager:us-east-1:123456789012:secret:cedarline-db-example --groq-secret-arn arn:aws:secretsmanager:us-east-1:123456789012:secret:cedarline-groq-example
```

This creates `infra/aws/rendered/ecs-api-task.json` and `ecs-worker-task.json` with account-specific image, secrets, roles, region and CORS configuration.

With the ECS roles, secrets, ECR repository, logging group and cluster resources in place, the task-definition payload can be registered using AWS CLI:

```cmd
aws ecs register-task-definition --cli-input-json file://infra/aws/rendered/ecs-api-task.json
aws ecs register-task-definition --cli-input-json file://infra/aws/rendered/ecs-worker-task.json
```

The service-level resources (ALB, VPC, security groups, HTTPS certificates, RDS and service scaling) are configured separately. For a horizontally scaled supervisor, use a shared checkpoint store. See [architecture](../../docs/architecture-aws-reference.md).
