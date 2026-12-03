<div align="center">

# Cedarline Ops

### AI-Powered Multi-Agent Real Estate Operations Platform

**Hierarchical LangGraph · Groq reasoning and tool calling · Human-approved actions · AWS architecture**

A connected workspace for buyer enquiries, property research, viewing appointments, seller marketing, and daily brokerage operations.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-6250A4)
![Groq](https://img.shields.io/badge/Groq-LLM-F24D37)
![Next.js](https://img.shields.io/badge/Next.js-15-111111?logo=nextdotjs&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-232F3E?logo=amazonaws&logoColor=white)

[**Experience**](#product-experience) · [**Architecture**](#system-architecture) · [**Run**](#run-the-project) · [**Videos**](#demo-videos) · [**Evaluation**](#evaluation--verification)

</div>

## The problem

A single buyer enquiry can involve lead qualification, property matching, calendar checks, viewing proposals, and follow-up. Seller research, marketing, and daily task management add more disconnected steps. **Cedarline Ops connects these workflows through specialist AI agents, shared business data, and controlled approvals.**

## Product experience

**Operations Overview** — leads, urgent follow-ups, viewings, and market insights in one broker workspace.

![Cedarline Ops Operations Overview](docs/screenshots/01-operations-overview.png)

<details>
<summary><strong>Explore more product screens</strong></summary>

**Buyer Lead Board** — manage buyer enquiries and open client records.

![Buyer Lead Board](docs/screenshots/04-buyer-lead-board.png)

**Appointments & Approvals** — review proposed actions and confirmed property viewings.

![Appointments and Approvals](docs/screenshots/02-appointments-and-approvals.png)

**Follow-up Priorities** — track client-linked actions, due dates, and editable priorities.

![Follow-up Priorities](docs/screenshots/03-followup-priorities.png)

</details>

## What it does

| Workflow | Capabilities |
| --- | --- |
| **Buyer operations** | Lead qualification, verified property matching, viewing proposals |
| **Seller strategy** | Comparable-property research, market summaries, marketing drafts |
| **Appointments** | Availability checks, booking conflict prevention, human approvals |
| **Executive operations** | Daily briefings, reminders, client follow-ups, scheduled jobs |
| **Reliability** | Agent-specific tool permissions, persistent checkpoints, job retries, audit records |

## System architecture

![Cedarline Ops System Architecture](docs/diagrams/system-architecture.png)

**Eight agent roles: one Main Supervisor, three domain supervisors, and four reusable specialists.** The Main Supervisor selects a workflow; the domain subgraphs pass structured LangGraph state between specialists:

- **Buyer:** Sales → Property Research → Executive Assistant → human approval.
- **Seller:** Property Research → Marketing → human approval.
- **Executive:** Executive Assistant → read-only operations briefing.

The **Next.js** broker application connects to a **FastAPI** backend, **LangGraph**, Groq-backed decisions and tool loops, and database-backed business services. The AWS architecture includes **Amplify, API Gateway, Application Load Balancer, ECS Fargate, RDS PostgreSQL, S3, ECR, IAM, Secrets Manager, and CloudWatch**. Docker packages application services; GitHub Actions runs repository checks. Deterministic services enforce booking and approval rules independently of model output.

## Run the project

**Backend — Python 3.11+:**

```bat
cd backend
copy .env.example .env
python -m pip install -r requirements-dev.txt
python -m app.init_demo
python -m uvicorn app.main:app --reload
```

For live agent workflows, set `GROQ_API_KEY`, `REASONING_MODE=groq`, and `REACT_SPECIALISTS_ENABLED=true` in `backend/.env`.

**Frontend — new terminal:**

```bat
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. To run the container stack, use `docker compose up --build` from the repository root.

## End-to-end demonstration

A broker submits a buyer enquiry. The Sales Agent extracts requirements; Property Research retrieves matching records; the Executive Assistant proposes an available viewing; the broker approves; and the business service saves the appointment. Seller workflows follow a research → marketing draft → review path. Executive workflows compile daily priorities and follow-ups.

## Demo videos

| Video | Demonstration | Link |
| --- | --- | --- |
| 01 | Buyer enquiry to approved viewing | [▶ Watch Demo](VIDEO_URL) |
| 02 | How the eight agent roles communicate | [▶ Watch Demo](VIDEO_URL) |
| 03 | Booking conflicts, approval controls, and recovery | [▶ Watch Demo](VIDEO_URL) |
| 04 | Seller research, marketing, and daily priorities | [▶ Watch Demo](VIDEO_URL) |
| 05 | Architecture, AWS, and evaluation | [▶ Watch Demo](VIDEO_URL) |

## Evaluation & verification

**Scripted workflow evaluation**

| Metric | Result |
| --- | ---: |
| Supervisor routing | **12/12 (100%)** |
| End-to-end task success | **9/9 (100%)** |
| Agent handoff correctness | **3/3 (100%)** |
| Approval-gate compliance | **2/2 (100%)** |
| Unauthorized tool calls blocked | **4/4 (100%)** |
| Booking and revision safety | **4/4 (100%)** |

<!-- LIVE_GROQ_QUALITY_START -->
**Live Groq decisions** · `openai/gpt-oss-20b` · 2026-12-03 · 37 cases

| Decision metric | Measured result |
| --- | ---: |
| Supervisor intent routing | **18/18 (100.0%)** |
| Buyer requirement extraction (exact fields) | **9/9 (100.0%)** |
| Verified property selection | **3/3 (100.0%)** |
| Available viewing-slot selection | **2/2 (100.0%)** |
| Marketing schema compliance | **2/2 (100.0%)** |
| ReAct tool-sequence success | **3/3 (100.0%)** |
| **Overall evaluated decisions** | **37/37 (100.0%)** |
| Median evaluated case latency | **594 ms** |

Results are from labelled synthetic scenarios and score observable decisions and validated tool actions, not hidden model reasoning or field performance. [Live results](backend/evals/results/live_groq_quality.json) · [Scripted results](backend/evals/results/multiagent_metrics.json).
<!-- LIVE_GROQ_QUALITY_END -->

## Repository structure

```text
cedarline-ops/
├── backend/                FastAPI, LangGraph, tools, tests, evaluations
├── frontend/               Next.js broker workspace
├── docs/
│   ├── diagrams/           System architecture
│   └── screenshots/        Product screenshots
├── infra/aws/              AWS infrastructure configuration
├── .github/workflows/      CI checks
├── docker-compose.yml
└── README.md
```
