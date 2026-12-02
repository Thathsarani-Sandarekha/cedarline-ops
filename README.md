<div align="center">

# Cedarline Ops

### AI-Powered Multi-Agent Real Estate Operations Platform

**Supervisor-led LangGraph workflows · Verified business tools · Human-approved actions · AWS architecture**

A full-stack real estate operations workspace connecting buyer enquiries, property research, viewing appointments, seller marketing, and day-to-day follow-ups.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-6250A4)
![Groq](https://img.shields.io/badge/Groq-LLM-F24D37)
![Next.js](https://img.shields.io/badge/Next.js-15-111111?logo=nextdotjs&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-Architecture-FF9900?logo=amazonaws&logoColor=white)

[**Product**](#product-experience) · [**Capabilities**](#what-it-does) · [**Architecture**](#system-architecture) · [**Run locally**](#how-to-run-the-code) · [**Videos**](#demo-videos) · [**Evaluation**](#evaluation--verification)

</div>

## The problem

A buyer enquiry can turn into multiple disconnected tasks: understand requirements, find suitable listings, check viewing availability, obtain approval, and update the CRM. Meanwhile, agents also need seller research, marketing drafts, and clear daily priorities.

**Cedarline Ops coordinates these workflows through specialized AI agents and deterministic business services—without handing sensitive decisions to the language model.**

## Product experience

The broker workspace brings **Overview, Leads, Properties, Appointments, Reports, Marketing, Follow-ups, and AI Assistant** together in a single Next.js application.

**Operations Overview — live application screenshot**

![Cedarline Ops real Operations Overview showing leads, approvals, viewings, follow-ups and pipeline](docs/screenshots/01-operations-overview.png)

<details>
<summary><strong>More application screenshots — Appointments and Follow-up Priorities</strong></summary>

**Appointments & Approvals** — confirmed viewings, proposals awaiting review, and saved client communications.

![Cedarline Ops real Appointments and Approvals page](docs/screenshots/02-appointments-and-approvals.png)

**Follow-up Priorities** — open tasks with due dates, editable priority levels, and client record links.

![Cedarline Ops real Follow-up Priorities page](docs/screenshots/03-followup-priorities.png)

</details>

These are screenshots from the running application using synthetic demonstration records. Additional **Buyer Lead Detail, AI Assistant, Seller Research, and Marketing** captures can be added using the [screenshot checklist](docs/screenshots/README.md).

## What it does

| Capability | Product behavior |
| --- | --- |
| **Buyer operations** | Qualify leads, search matching properties, propose viewing times, and open a buyer's detail record from Leads or Follow-ups |
| **Appointments & approvals** | Review viewing proposals, prevent booking conflicts, save approved communications, and browse a selected day's schedule |
| **Seller research & marketing** | Build comparable-property evidence and generate fact-grounded campaign drafts for review |
| **Executive operations** | Produce read-only daily briefings based on stored appointments, tasks, and follow-ups |
| **Follow-up management** | Set High / Medium / Low priority separately from task status; view linked client records and due dates |
| **Engineering controls** | Structured agent handoffs, tool permissions, checkpointing, persistent jobs, retry limits, and audit records |

## System architecture

### How the agents communicate

![Cedarline Ops LangGraph agent communication diagram](docs/diagrams/agent-communication.svg)

The system has **eight agent roles**: one Main Supervisor, three domain workflow supervisors, and four reusable specialists. The domain supervisors are LangGraph subgraphs, not eight unrelated chatbots.

- **Buyer workflow:** Sales Agent → Property Research Agent → Executive Assistant Agent → human review of viewing proposal.
- **Seller workflow:** Property Research Agent → Marketing Agent → human review of draft.
- **Executive workflow:** Executive Assistant Agent → read-only operational briefing.

The Main Supervisor selects **one appropriate domain workflow**. Specialists exchange results through **structured LangGraph state and recorded handoffs**, not unrestricted direct conversations. Research and Executive Assistant can use bounded ReAct-style read-only tools. Deterministic services enforce booking, permissions, and approval rules.

### AWS architecture

![Cedarline Ops AWS architecture for Next.js, FastAPI and LangGraph services](docs/diagrams/aws-architecture.svg)

The AWS topology uses **Amplify Hosting** for the Next.js frontend (with CloudFront managed by Amplify), an **Application Load Balancer** and **AWS WAF** for public API traffic, and **ECS Fargate** for Dockerized FastAPI and worker services. **Route 53** is optional for custom-domain DNS. **RDS PostgreSQL** stores operational records; **S3** supports report and asset storage. **ECR**, **IAM**, **Secrets Manager**, and **CloudWatch** cover image delivery, permissions, credentials, and monitoring. The application calls the external **Groq API** for routing and specialist reasoning.

The repository includes Docker, Compose, CI checks, and AWS infrastructure configuration under [`infra/aws/`](infra/aws/).

## How to run the code

**Backend — Python 3.11+**, Windows CMD:

```bat
cd backend
copy .env.example .env
python -m pip install -r requirements-dev.txt
python -m app.init_demo
python -m uvicorn app.main:app --reload
```

For Groq-backed reasoning, set `REASONING_MODE=groq`, `GROQ_API_KEY`, and `REACT_SPECIALISTS_ENABLED=true` in the private `backend/.env`. For reproducible offline runs, use `REASONING_MODE=scripted`.

**Frontend — separate terminal:**

```bat
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` (API docs: `http://localhost:8000/docs`). Optional background worker, from `backend/`: `python -m app.worker --loop`.

**Docker Compose — repository root:**

```bash
docker compose up --build
```

## End-to-end demonstration

1. **Buyer enquiry:** Main Supervisor → Buyer Operations → Sales requirements → Research matches → Executive Assistant suggests an available viewing.
2. **Client detail:** Open the resulting lead record from **Leads** or its **Follow-ups** entry; see buyer information and associated tasks.
3. **Approval:** Broker reviews the proposed appointment; the booking service saves an approved viewing and a sandbox communication record.
4. **Conflict safety:** A second approval targeting the same booking slot is rejected; an alternative can be proposed.
5. **Seller campaign:** Research returns comparable evidence and Marketing prepares a listing-grounded draft for human review.
6. **Daily operations:** Follow-ups show priority and due status; the date picker lets the broker inspect daily appointments and tasks; Executive Operations returns a read-only briefing.

## Demo videos

Five portfolio demonstrations, each designed to run **under four minutes**. The full presenter scripts and screen directions are in [`docs/videos/`](docs/videos/README.md).

| Video | Focus | Watch |
| --- | --- | --- |
| **01 — Buyer enquiry → approved viewing** | Live product flow, matching properties, approval and saved booking | Coming soon |
| **02 — How eight agent roles communicate** | Supervisors, shared specialists, structured state, tool traces | Coming soon |
| **03 — Conflict safety & recovery** | Double-booking prevention, human control, bounded retries | Coming soon |
| **04 — Seller strategy & daily priorities** | Market evidence, campaigns, linked follow-ups and calendar | Coming soon |
| **05 — Architecture & evaluation** | FastAPI, LangGraph, Groq, AWS, Docker and measured tests | Coming soon |

<!-- Replace "Coming soon" with a real [Watch](https://www.youtube.com/watch?v=VIDEO_ID) link after uploading each recording. -->

## Evaluation & verification

The latest checked backend snapshot completed **65 passed, 4 skipped** tests (December 2, 2026). Earlier recorded evaluations include **12/12 scripted supervisor-routing cases** and a **3/3 live Groq buyer-pipeline pilot**. The tests cover routing, appointment conflict prevention, approval boundaries, permissions, ReAct tool validation, job retries, and recovery.

```bat
cd backend
set "REASONING_MODE=scripted"
python -m pytest -q tests
python -m evals.run_supervisor_routing
```

The demo uses synthetic brokerage and market data, and outbound client communications remain in a sandbox. Reported evaluation results describe the tested scenarios rather than measured results from a live brokerage.

## Repository structure

```text
cedarline-ops/
├── backend/              FastAPI, LangGraph, SQL business services, tests and evals
├── frontend/             Next.js broker workspace
├── docs/
│   ├── diagrams/         Agent communication and AWS topology
│   ├── screenshots/      Actual UI screenshots and capture guide
│   └── videos/           Five complete presenter scripts
├── infra/aws/            ECS and IAM configuration examples
├── scripts/              Local and infrastructure utilities
├── .github/workflows/    Automated checks and container builds
├── docker-compose.yml
└── README.md
```

**Engineering notes:** [Supervisor design](docs/HIERARCHICAL_SUPERVISOR.md) · [ReAct tools](docs/REACT_SPECIALISTS.md) · [AWS configuration](docs/architecture-aws-reference.md) · [Evaluation plan](docs/evaluation-plan.md)
