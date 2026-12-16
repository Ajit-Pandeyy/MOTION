<div align="center">

# M O T I O N

### Stay in the motion.

**Your campus. Your opportunities. Your next move.**

An institutional intelligence platform that turns campus communications into meaningful, personalized opportunities.

![Status](https://img.shields.io/badge/status-MVP%20%7C%20pilot%20preparation-111111?style=flat-square)
![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-111111?style=flat-square&logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-111111?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL-111111?style=flat-square&logo=postgresql&logoColor=white)

[The product](#the-product) · [Features](#features) · [Architecture](#architecture) · [Run locally](#run-locally) · [Roadmap](#roadmap)

</div>

<!-- Optional: add a real MOTION dashboard screenshot using synthetic or explicitly authorized content.
     Example: ![MOTION dashboard](docs/images/dashboard.png) -->

---

## The product

College inboxes are full of opportunities. Finding the right ones shouldn't be another task on a student's to-do list.

MOTION transforms scattered institutional announcements into a single, searchable, personalized campus workspace. From hackathons and internships to academic notices, workshops and student achievements, it helps students discover what matters, understand why it's relevant, and take their next step.

Rather than asking every student to connect their personal inbox, MOTION processes authorized institutional communications centrally and delivers approved announcements to the right audience.

## Features

### Built around students

| Discover | Personalize | Take action |
| :--- | :--- | :--- |
| Explore a unified campus feed, search announcements and browse categories. | Find opportunities matched to interests, skills, academic context and career goals. | Bookmark opportunities and prioritize deadlines with **Your Next Moves**. |
| Switch between **For Me**, **All Campus** and **Upcoming Only**. | Understand why an opportunity is recommended through explainable relevance signals. | Open structured details and view original event posters without navigating the email inbox. |

### Built for institutions

- **Independent student accounts:** Institutional email registration, administrator approval, academic cohort verification and secure account recovery.
- **Administrative workspace:** Student lifecycle management, role-based access, source management, moderation queues and audit history.
- **Multi-source ingestion:** Batch import authorized Outlook `.msg` and `.eml` files through a shared processing pipeline.
- **Human-controlled publication:** Review structured candidates, correct extracted information and approve announcements and media before publication.
- **Original visual content:** Extract, validate and preserve event posters and embedded images, with explicit media approval and protected delivery.

## How it works

1. **Collect** — Administrators import authorized institutional email files.
2. **Understand** — MOTION normalizes, filters, deduplicates and extracts one or more structured announcement candidates.
3. **Validate** — The backend applies privacy rules; moderators verify categories, dates, eligibility, visibility and original posters.
4. **Discover** — Approved announcements become searchable campus information, ranked for each student's context.

Microsoft Graph is designed as an additional, administrator-authorized ingestion source. The live connector remains pending institutional Microsoft Entra approval; manual ingestion already works independently.

## Architecture

A modular monolith with asynchronous processing, canonical announcements and explicit access boundaries.

```mermaid
flowchart TD
    A["Authorized .msg / .eml files"] --> B["Admin ingestion"]
    AG["Microsoft Graph - live approval pending"] -.-> B
    B --> C[("Private source messages")]
    B --> M["Validate embedded images"]
    M --> MS[("Protected media storage")]
    B --> Q[("PostgreSQL job queue")]
    Q --> W["Background worker"]
    C --> W
    W --> E["Normalize, filter, deduplicate & extract"]
    E --> F["Candidate validation & privacy checks"]
    F --> R["Admin moderation & media approval"]
    MS --> R
    R --> P[("Canonical announcements")]
    P --> API["FastAPI - authorized announcement API"]
    U[("Student profiles, preferences & bookmarks")] --> S["Deterministic relevance ranking"]
    P --> S
    S --> API
    MS --> API
    API --> UI["React - personalized campus workspace"]
```

### Intelligence layer

The intelligence engine is deliberately cost-aware and explainable, not dependent on a paid model API.

- Rule-based relevance filtering and structured classification across campus announcement categories.
- Multi-announcement extraction, content fingerprints and cross-source canonical deduplication.
- Separate event dates, registration deadlines, participation eligibility and event mode.
- Deterministic 0–100 recommendation scoring with evidence-based explanations.
- Optional LLM adapter architecture for future validated enhancements.

The current local MVP runs with `LLM_PROVIDER=none`: no external LLM calls are required.

### Privacy and access

| Access scope | Behaviour |
| :--- | :--- |
| **PUBLIC** | Available to approved members of the originating institution, not the anonymous internet. |
| **COHORT** | Restricted to the explicitly authorized and verified academic audience. |
| **PERSONAL** | Restricted to the intended owner; excluded from shared feeds. |

Raw source messages are separate from canonical announcements. The application uses backend authorization, institution isolation, password hashing, CSRF protection, revocable sessions and explicit moderator-controlled publication. Images are validated, re-encoded and served through protected endpoints rather than public static storage.

## Technology

| Layer | Stack |
| :--- | :--- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL 16, SQLAlchemy, Alembic |
| Processing | PostgreSQL-backed jobs, concurrent job claiming, retries and idempotent processing |
| Intelligence | Deterministic filtering, extraction and ranking; optional model adapters |
| Email and media | extract-msg, MIME parsing, Pillow, protected local media storage |
| Integration | MSAL, Microsoft Graph (mock-tested; live authorization pending) |
| Quality | Pytest, Vitest, Ruff, TypeScript |

## Run locally

### Prerequisites

- Python and a backend virtual environment
- Node.js and npm
- Docker with Docker Compose

From the repository root, configure the backend environment from the repository's example configuration. Set local database credentials, signing and encryption secrets, `LLM_PROVIDER=none`, and the media storage path. Keep all secrets outside version control.

### 1. Database and setup

```bash
docker compose up -d postgres

cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
```

Provision an administrator on first setup:

```bash
python -m app.cli create-admin
```

### 2. Start the application

Open three separate terminals from the repository root.

**Backend API**

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Background worker**

```bash
cd backend
.venv/bin/python -m app.modules.background_jobs.worker
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite. Sign in as the provisioned administrator, import an authorized or synthetic email through **Admin → Sources**, review its extracted candidates, and publish an approved announcement.

> The background worker does not automatically reload after Python code changes. Restart it whenever ingestion, media or intelligence pipeline code changes.

### 3. Health and tests

```bash
curl -sS http://127.0.0.1:8000/api/v1/health
curl -sS http://127.0.0.1:8000/api/v1/health/ready
```

From the repository root:

```bash
cd backend
.venv/bin/ruff check app tests
.venv/bin/pytest -v
```

In a separate terminal:

```bash
cd frontend
npm test
npx tsc -b
npm run build
```

For detailed setup, backup, recovery and troubleshooting procedures, see the [local operational runbook](docs/LOCAL_OPERATIONAL_RUNBOOK.md).

## Quality and current status

The latest completed integrated audit (Phase 4.5.5, 16 December 2026) reported:

| Verification | Result |
| :--- | :--- |
| Backend tests | 58 passed |
| Frontend tests | 17 passed |
| Ruff, TypeScript and production build | Passed |
| Database migrations | Verified through `0007_media_assets` |
| Database and media restoration | Verified in an isolated environment |
| Authenticated desktop and mobile workflows | Verified in light and dark modes |
| Live Microsoft Graph integration | Not yet verified |
| Network-dependent dependency vulnerability audits | Pending completion |

The intelligence pipeline has been evaluated with a limited dataset of 12 real email samples and 16 synthetic cases. Evaluation findings are specific to that dataset and are not a claim of production-level accuracy.

**Release status:** Ready for a local product demonstration. A controlled institutional pilot remains conditional on institutional approval, secure hosting and operational safeguards. MOTION is not yet generally deployed.

## Roadmap

- [x] Modular foundation and intelligence pipeline
- [x] Searchable student dashboard and persistent preferences
- [x] Explainable personalized recommendations
- [x] Institutional authentication and administrative approval
- [x] Manual ingestion, moderation and campus-wide discovery
- [x] Protected original email media and poster backfill
- [x] Integrated system audit and local demonstration readiness
- [ ] MVP release and deployment preparation
- [ ] Institutional proposal and authorization
- [ ] Controlled student pilot and feedback
- [ ] Live Microsoft Graph integration
- [ ] Engagement improvements and production rollout

See the [implementation plan](docs/IMPLEMENTATION_PLAN.md) and [integrated audit report](docs/PHASE_4_5_5_INTEGRATED_AUDIT_AND_PILOT_READINESS_REPORT.md) for detailed progress and known limitations.

---

<div align="center">

**More clarity. More opportunities. Less noise.**

*Stay in the motion.*

Built by **Ajit Pandey**

</div>
